"""
Forms: hidden fields are marked when drawn and moved into a collapsed
"More Fields" section at the end of the form (inc/head.html).

NetBox draws every form field, whether the form uses fieldsets or a
hand-written template (the device form does), through the `render_field`
template tag. That tag is swapped for one that draws the same thing and,
for a field the rules hide, wraps it in <div data-form-cleanup-hidden>. The
field stays inside the <form>, so its value is still submitted and nothing
a form saves changes; only where it sits on the page changes.

Which fields a form hides is worked out the first time one of its fields
is drawn, after the form's __init__ (and its subclasses') has finished, and
remembered on the form. Add and edit forms (NetBoxModelForm) use every
rule, and so does any other form an object type's own add or edit page uses
(component templates, tags, users, ...). Bulk edit and filter forms describe
no single object, so only "Always" rules count there. Other forms (login,
preferences, scripts, ...) are never touched.
"""
import logging

from django.core.exceptions import FieldDoesNotExist
from django.forms import ModelForm

from netbox.forms import NetBoxModelBulkEditForm, NetBoxModelFilterSetForm, NetBoxModelForm
from netbox.models.features import model_is_public
from netbox.registry import registry
from utilities.templatetags import form_helpers

from ..fields import is_empty, object_value
from ..rules import FORMS, hidden_fields, rules_for

logger = logging.getLogger('netbox_form_cleanup')

#: Cache of a form's hidden field names.
HIDDEN_ATTR = '_form_cleanup_hidden'

#: Never moved: NetBox draws these in fixed places of its own.
NEVER_MOVED = {'changelog_message'}


def _model_of(form):
    meta = getattr(form, '_meta', None)
    return getattr(meta, 'model', None) or getattr(form, 'model', None)


def _is_page_form(form):
    """Whether `form` is the one its model's registered add or edit page uses."""
    model = _model_of(form)
    if model is None or not model_is_public(model):
        return False
    for entry in registry['views'].get(model._meta.app_label, {}).get(model._meta.model_name, []):
        if entry['name'] not in ('add', 'edit'):
            continue
        # Component pages add with `form` and edit with `model_form`.
        for attr in ('form', 'model_form'):
            form_class = getattr(entry['view'], attr, None)
            if isinstance(form_class, type) and isinstance(form, form_class):
                return True
    return False


def _kind(form):
    """'object' for add/edit forms, 'bulk' and 'filter' for those forms, None for other forms."""
    if isinstance(form, NetBoxModelForm):
        return 'object'
    if isinstance(form, NetBoxModelBulkEditForm):
        return 'bulk'
    if isinstance(form, NetBoxModelFilterSetForm):
        return 'filter'
    if isinstance(form, ModelForm) and _is_page_form(form):
        return 'object'
    return None


def _is_model_field(model, name):
    try:
        model._meta.get_field(name)
    except FieldDoesNotExist:
        return False
    return True


def _form_names(form, kind, name):
    """
    The form's fields that stand for the field `name` of a rule. Filter forms
    name a related object <name>_id and tags `tag`; forms that add and remove
    related objects separately have add_<name> and remove_<name>.
    """
    names = [name]
    # Rows that only exist on object pages stay out of forms, whatever a filter is called.
    if _is_model_field(_model_of(form), name):
        if kind == 'filter':
            names += [f'{name}_id', *(['tag'] if name == 'tags' else [])]
        else:
            names += [f'add_{name}', f'remove_{name}']
    return [form_name for form_name in names if form_name in form.fields]


def _value(form, name):
    """
    The field's value as the form draws it (submitted data, else initial).
    A field the form does not have (a condition field) is read from the
    object being edited.
    """
    if name in form.fields:
        return form[name].value()
    instance = getattr(form, 'instance', None)
    return object_value(instance, name) if instance is not None else None


def compute_hidden(form):
    """The names of the form's fields the current user's rules hide."""
    kind = _kind(form)
    if kind is None:
        return frozenset()
    rules = rules_for(_model_of(form), FORMS)
    if not rules:
        return frozenset()
    always_only = kind != 'object'
    # Rule field name -> the form's own names for it, for the fields this form has.
    form_names = {
        name: names for rule in rules for name in rule.fields if (names := _form_names(form, kind, name))
    }
    hidden = hidden_fields(
        rules, form_names, value_of=lambda name: _value(form, name), always_only=always_only, model=_model_of(form),
    )
    out = set()
    for name in (form_name for rule_name in hidden for form_name in form_names[rule_name]):
        if name in NEVER_MOVED:
            continue
        if not always_only and form.fields[name].required:
            # A required field without a value must stay in sight.
            try:
                if is_empty(_value(form, name)):
                    continue
            except Exception:
                continue
        out.add(name)
    return frozenset(out)


def hidden_for(form):
    """compute_hidden(), once per form."""
    cached = getattr(form, HIDDEN_ATTR, None)
    if cached is None:
        try:
            cached = compute_hidden(form)
        except Exception:  # Never break a form over cosmetics.
            logger.exception('Could not determine the hidden fields of %s', type(form).__name__)
            cached = frozenset()
        try:
            setattr(form, HIDDEN_ATTR, cached)
        except AttributeError:
            pass
    return cached


def is_hidden(bound_field):
    form = getattr(bound_field, 'form', None)
    if form is None:
        return False
    return bound_field.name in hidden_for(form)


def apply():
    original = form_helpers.render_field
    if getattr(original, '_form_cleanup', False):
        return

    def render_field(field, bulk_nullable=False, label=None):
        context = original(field, bulk_nullable=bulk_nullable, label=label)
        context['form_cleanup_hidden'] = is_hidden(field)
        return context

    render_field._form_cleanup = True
    render_field.__doc__ = original.__doc__
    # Registering under the same name replaces the tag in NetBox's form_helpers
    # library; templates are compiled after ready(), so they all get this one.
    form_helpers.register.inclusion_tag('netbox_form_cleanup/render_field.html', name='render_field')(render_field)
    form_helpers.render_field = render_field
