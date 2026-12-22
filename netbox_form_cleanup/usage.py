"""
Field usage: how many objects of a type have a value in each field.

Shown on the Field Usage page so an admin can spot fields nobody fills in
and hide them with one click. Counts cover the objects the user may view and
are read in one database query, plus one per many-to-many field. "Empty" means the same
as fields.is_empty(): NULL, blank text, empty lists or JSON, no related
objects. Rows that only exist on object pages and whole panels have no
stored value and are not counted.
"""
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import FieldDoesNotExist
from django.db import models, transaction
from django.db.models import Count, Q

from .fields import CF_PREFIX, field_choices
from .models import FieldRule
from .rules import rules_for_type

__all__ = ('field_usage',)


def _filled(model, name):
    """A condition (Q) for objects with a value in field `name`, or None when it has no stored value."""
    if name.startswith(CF_PREFIX):
        key = f'custom_field_data__{name[len(CF_PREFIX):]}'
        # The key exists and holds a value.
        return Q(**{f'{key}__isnull': False}) & ~Q(**{key: None}) & ~Q(**{key: ''}) & ~Q(**{key: []})
    try:
        field = model._meta.get_field(name)
    except FieldDoesNotExist:
        return None  # A page-only row or a panel.
    if isinstance(field, GenericForeignKey):
        # Assigned object, scope, ...: set when its ID is.
        return Q(**{f'{field.fk_field}__isnull': False})
    if not field.many_to_many and not getattr(field, 'concrete', False):
        return None
    filled = Q(**{f'{name}__isnull': False})
    if isinstance(field, (models.CharField, models.TextField)):
        filled &= ~Q(**{name: ''})
    elif isinstance(field, ArrayField):
        filled &= ~Q(**{name: []})
    elif isinstance(field, models.JSONField):
        filled &= ~Q(**{name: {}}) & ~Q(**{name: []}) & ~Q(**{name: None})
    return filled


def _is_many_to_many(model, name):
    try:
        return bool(model._meta.get_field(name).many_to_many)
    except FieldDoesNotExist:
        return False


def _count_one(queryset, condition):
    try:
        with transaction.atomic():
            return queryset.filter(condition).distinct().count()
    except Exception:
        return None  # A field the database cannot filter on: show it without a count.


def _counts(model, queryset, names):
    """{name: objects with a value, or None when that cannot be counted}."""
    conditions = {name: _filled(model, name) for name in names}
    # Many-to-many fields join another table, so each needs a query of its own.
    single = [name for name in names if conditions[name] is not None and not _is_many_to_many(model, name)]
    counts = dict.fromkeys(names)
    try:
        with transaction.atomic():
            totals = queryset.order_by().aggregate(
                **{f'count_{i}': Count('pk', filter=conditions[name]) for i, name in enumerate(single)}
            )
        counts.update({name: totals[f'count_{i}'] for i, name in enumerate(single)})
    except Exception:
        # One field the database cannot filter on fails them all: count one by one.
        single = []
    for name in names:
        if conditions[name] is not None and name not in single:
            counts[name] = _count_one(queryset, conditions[name])
    return counts


def field_usage(model, queryset, user):
    """
    One dict per field a rule can name: name, label, filled (objects with a
    value, None when not countable), rules (the enabled rules `user` may view
    that hide it on this type, global ones included) and has_rule (whether
    any enabled rule hides it).
    """
    rules = rules_for_type(model)
    viewable = set(FieldRule.objects.restrict(user, 'view').values_list('pk', flat=True))
    choices = field_choices(model)
    counts = _counts(model, queryset, [name for name, _label in choices])
    usage = []
    for name, label in choices:
        hiding = [rule for rule in rules if name in rule.fields]
        usage.append({
            'name': name,
            'label': label,
            'filled': counts[name],
            'rules': [rule for rule in hiding if rule.pk in viewable],
            'has_rule': bool(hiding),
        })
    return usage
