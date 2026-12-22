"""
FieldRule: which fields to hide, where, and when.

A NetBoxModel like any NetBox object (tags, change log, custom fields, REST
API, permissions). With an approval plugin installed, changes to rules need
approval like changes to any other object.
"""
import re

from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from netbox.models import NetBoxModel
from utilities.choices import ChoiceSet

from .fields import PANEL_PREFIX, field_choices, global_field_choices

__all__ = ('ConditionChoices', 'FieldRule')


class ConditionChoices(ChoiceSet):
    ALWAYS = 'always'
    EMPTY = 'empty'
    IS = 'is'
    IS_NOT = 'is_not'
    REGEX = 'regex'
    SAME = 'same'

    CHOICES = (
        (ALWAYS, _('Always'), 'blue'),
        (EMPTY, _('When empty'), 'cyan'),
        (IS, _('When the value is one of'), 'purple'),
        (IS_NOT, _('Unless the value is one of'), 'purple'),
        (REGEX, _('When the value matches a pattern'), 'indigo'),
        (SAME, _('When empty or the same as another field'), 'orange'),
    )

    #: Conditions that need a condition field (the others look at each field's own value without one).
    NEEDS_FIELD = (SAME,)
    #: Conditions that compare with values.
    NEEDS_VALUES = (IS, IS_NOT)
    #: Conditions that use a pattern.
    NEEDS_PATTERN = (REGEX,)


class FieldRule(NetBoxModel):
    name = models.CharField(verbose_name=_('name'), max_length=100, unique=True)
    description = models.CharField(verbose_name=_('description'), max_length=200, blank=True)
    enabled = models.BooleanField(verbose_name=_('enabled'), default=True)
    object_type = models.ForeignKey(
        to='core.ObjectType',
        on_delete=models.CASCADE,
        related_name='+',
        blank=True,
        null=True,
        verbose_name=_('object type'),
        help_text=_('Leave blank to apply the rule to every object type that has these fields.'),
    )
    fields = ArrayField(
        base_field=models.CharField(max_length=100),
        verbose_name=_('fields'),
        help_text=_('Custom fields are named cf_<name>.'),
    )
    condition = models.CharField(
        verbose_name=_('condition'),
        max_length=20,
        choices=ConditionChoices,
        default=ConditionChoices.ALWAYS,
    )
    condition_field = models.CharField(
        verbose_name=_('field to check'),
        max_length=100,
        blank=True,
        help_text=_(
            'The rule checks this field instead of each hidden field. Required for the condition "When empty '
            'or the same as another field", which hides each field that is empty or has the same value as '
            'this field.'
        ),
    )
    condition_values = ArrayField(
        base_field=models.CharField(max_length=200),
        blank=True,
        default=list,
        verbose_name=_('condition values'),
        help_text=_(
            'Used by the conditions "When the value is one of" and "Unless the value is one of". Objects '
            'match by name, slug or ID, choices by value (for example, active), checkboxes by true or false, '
            'and numbers by value. Uppercase and lowercase letters are treated the same.'
        ),
    )
    in_forms = models.BooleanField(
        verbose_name=_('forms'),
        default=True,
        help_text=_('Move the fields to the "More Fields" section of add and edit forms. In bulk edit and '
                    'filter forms, only "Always" rules apply.'),
    )
    in_detail = models.BooleanField(
        verbose_name=_('object pages'),
        default=True,
        help_text=_('Hide the fields on object pages.'),
    )
    in_tables = models.BooleanField(
        verbose_name=_('object lists'),
        default=False,
        help_text=_('Hide the fields in object lists. Only "Always" rules apply.'),
    )
    groups = models.ManyToManyField(
        to='users.Group',
        related_name='+',
        blank=True,
        verbose_name=_('user groups'),
        help_text=_('Apply the rule only to members of these groups. Leave blank to apply it to all users.'),
    )
    except_groups = models.ManyToManyField(
        to='users.Group',
        related_name='+',
        blank=True,
        verbose_name=_('excluded user groups'),
        help_text=_('Never apply the rule to members of these groups, for example administrators who need '
                    'every field.'),
    )
    condition_pattern = models.CharField(
        verbose_name=_('condition pattern'),
        max_length=500,
        blank=True,
        help_text=_('Used by the condition "When the value matches a pattern". A regular expression that can '
                    'match any part of the value. Uppercase and lowercase letters are treated the same. '
                    'Objects match by name, slug or ID.'),
    )
    comments = models.TextField(verbose_name=_('comments'), blank=True)

    # Cloning keeps what the rule hides and when, so a similar rule needs only a new name.
    clone_fields = (
        'object_type', 'fields', 'condition', 'condition_field', 'condition_values', 'condition_pattern',
        'in_forms', 'in_detail', 'in_tables', 'groups', 'except_groups', 'enabled',
    )

    class Meta:
        ordering = ('name',)
        verbose_name = _('field rule')
        verbose_name_plural = _('field rules')

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('plugins:netbox_form_cleanup:fieldrule', args=[self.pk])

    def get_condition_color(self):
        return ConditionChoices.colors.get(self.condition)

    @property
    def model(self):
        """The model the rule is limited to, or None for every model."""
        return self.object_type.model_class() if self.object_type_id else None

    def known_fields(self):
        """Field names this rule may name: the object type's, or any model's for a global rule."""
        model = self.model
        if self.object_type_id and model is None:
            return None  # The model's app is gone: accept what was saved.
        return {name for name, _label in (field_choices(model) if model else global_field_choices())}

    def clean(self):
        super().clean()
        errors = {}
        fields = [f.strip() for f in (self.fields or []) if f and f.strip()]
        self.fields = list(dict.fromkeys(fields))
        if not self.fields:
            errors['fields'] = _('Select at least one field.')
        known = self.known_fields()
        if known is not None:
            unknown = [f for f in self.fields if f not in known]
            if unknown:
                errors['fields'] = _('Unknown fields: {names}.').format(names=', '.join(unknown))
        self.condition_values = [v.strip() for v in (self.condition_values or []) if v and v.strip()]
        self.condition_pattern = (self.condition_pattern or '').strip()
        if self.condition_field:
            if self.condition == ConditionChoices.ALWAYS:
                errors['condition_field'] = _('The condition "Always" does not use another field.')
            elif known is not None and self.condition_field not in known:
                errors['condition_field'] = _('Unknown field: {name}.').format(name=self.condition_field)
            elif self.condition == ConditionChoices.SAME and self.condition_field in self.fields:
                errors['condition_field'] = _('Select a field that the rule does not hide.')
        elif self.condition in ConditionChoices.NEEDS_FIELD:
            errors['condition_field'] = _('Select the field to compare with.')
        if self.condition in ConditionChoices.NEEDS_VALUES:
            if not self.condition_values:
                errors['condition_values'] = _('Enter at least one value.')
        elif self.condition_values:
            errors['condition_values'] = _('Values can only be used with the conditions "When the value is '
                                           'one of" and "Unless the value is one of".')
        if self.condition in ConditionChoices.NEEDS_PATTERN:
            if not self.condition_pattern:
                errors['condition_pattern'] = _('Enter a pattern.')
            else:
                try:
                    re.compile(self.condition_pattern)
                except re.error as e:
                    errors['condition_pattern'] = _('The pattern is not valid: {error}.').format(error=e)
        elif self.condition_pattern:
            errors['condition_pattern'] = _('A pattern can only be used with the condition "When the value '
                                            'matches a pattern".')
        panels = [name for name in self.fields if name.startswith(PANEL_PREFIX)]
        if panels and self.condition != ConditionChoices.ALWAYS:
            errors['condition'] = _('A whole panel can only be hidden with the condition "Always".')
        if self.in_tables and self.condition != ConditionChoices.ALWAYS:
            errors['in_tables'] = _('Object lists only support the condition "Always".')
        if not (self.in_forms or self.in_detail or self.in_tables):
            errors['in_forms'] = _('Select at least one place where the fields are hidden.')
        if errors:
            raise ValidationError(errors)
