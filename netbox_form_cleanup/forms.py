from django import forms
from django.utils.translation import gettext_lazy as _

from core.models import ObjectType
from netbox.forms import NetBoxModelBulkEditForm, NetBoxModelFilterSetForm, NetBoxModelForm, NetBoxModelImportForm
from users.models import Group
from utilities.forms import BOOLEAN_WITH_BLANK_CHOICES
from utilities.forms.fields import (
    CommentField,
    ContentTypeChoiceField,
    CSVChoiceField,
    CSVContentTypeField,
    CSVModelMultipleChoiceField,
    DynamicModelMultipleChoiceField,
    TagFilterField,
)
from utilities.forms.rendering import FieldSet, InlineFields
from utilities.forms.utils import get_field_value
from utilities.forms.widgets import BulkEditNullBooleanSelect, HTMXSelect

from .fields import field_choices, global_field_choices, rule_object_types
from .models import ConditionChoices, FieldRule

__all__ = (
    'FieldRuleBulkEditForm', 'FieldRuleFilterForm', 'FieldRuleForm', 'FieldRuleImportForm', 'FieldUsageForm',
)


def _object_types():
    return rule_object_types()


def _choices_for(object_type):
    model = object_type.model_class() if object_type else None
    if model is not None:
        return [(name, f'{label} ({name})') for name, label in field_choices(model)]
    return [(name, f'{label} ({name})') for name, label in global_field_choices()]


class FieldRuleForm(NetBoxModelForm):
    """
    The rule form. Changing the object type draws the form again (HTMXSelect)
    so the field lists offer that type's fields, or every type's when blank.
    """
    object_type = ContentTypeChoiceField(
        label=_('Object type'),
        queryset=_object_types(),
        required=False,
        widget=HTMXSelect(),
        help_text=FieldRule._meta.get_field('object_type').help_text,
    )
    fields = forms.MultipleChoiceField(
        label=_('Fields'),
        help_text=_('The fields to hide.'),
    )
    condition_field = forms.ChoiceField(
        label=_('Field to check'),
        required=False,
        help_text=FieldRule._meta.get_field('condition_field').help_text,
    )
    groups = DynamicModelMultipleChoiceField(
        label=_('User groups'),
        queryset=Group.objects.all(),
        required=False,
        help_text=FieldRule._meta.get_field('groups').help_text,
    )
    except_groups = DynamicModelMultipleChoiceField(
        label=_('Excluded user groups'),
        queryset=Group.objects.all(),
        required=False,
        help_text=FieldRule._meta.get_field('except_groups').help_text,
    )
    comments = CommentField()

    fieldsets = (
        FieldSet('name', 'description', 'enabled', 'tags', name=_('Field Rule')),
        FieldSet('object_type', 'fields', name=_('Fields')),
        FieldSet(
            'condition', 'condition_field', 'condition_values', 'condition_pattern', name=_('Condition'),
        ),
        FieldSet(
            InlineFields('in_forms', 'in_detail', 'in_tables', label=_('Hide On')),
            name=_('Scope'),
        ),
        FieldSet('groups', 'except_groups', name=_('User Groups')),
    )

    class Meta:
        model = FieldRule
        fields = (
            'name', 'description', 'enabled', 'object_type', 'fields', 'condition', 'condition_field',
            'condition_values', 'condition_pattern', 'in_forms', 'in_detail', 'in_tables', 'groups',
            'except_groups', 'tags', 'comments',
        )

    #: Per condition: (label, help text) of the other field, values and pattern; None leaves the input out.
    OTHER_FIELD_OPTIONAL = (
        _('Check another field'),
        _('Optional. Leave blank to check the value of each hidden field.'),
    )
    VALUES = (
        _('Values'),
        _('Separate values with commas. Enter names, slugs or IDs of objects, choice values such as active, '
          'numbers, or true and false. Uppercase and lowercase letters are treated the same.'),
    )
    CONDITION_INPUTS = {
        ConditionChoices.ALWAYS: (None, None, None),
        ConditionChoices.EMPTY: (OTHER_FIELD_OPTIONAL, None, None),
        ConditionChoices.IS: (OTHER_FIELD_OPTIONAL, VALUES, None),
        ConditionChoices.IS_NOT: (OTHER_FIELD_OPTIONAL, VALUES, None),
        ConditionChoices.REGEX: (OTHER_FIELD_OPTIONAL, None, (
            _('Pattern'),
            _('A regular expression that can match any part of the value. Uppercase and lowercase letters '
              'are treated the same. For example, ^0(\\.0+)?$ matches zero, and ^lab- matches names that '
              'start with lab-.'),
        )),
        ConditionChoices.SAME: (
            (_('Field to compare with'), _('Each field is shown only when its value is different from the value of '
                                 'this field. For example, show the out-of-band IP only when it is not the '
                                 'same as the primary IPv4 address.')),
            None, None,
        ),
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        object_type = None
        value = get_field_value(self, 'object_type')
        if isinstance(value, ObjectType):
            object_type = value
        elif str(value or '').isdecimal():
            # Anything else in the URL is ignored: the form then offers every type's fields.
            object_type = ObjectType.objects.filter(pk=value).first()
        choices = _choices_for(object_type)
        # Keep saved names a model no longer has, so editing does not drop them silently.
        known = {name for name, _label in choices}
        saved = (self.initial.get('fields') or []) if not self.is_bound else []
        if isinstance(saved, str):
            saved = [saved]  # One field given in the URL (a cloned rule).
        choices += [(name, name) for name in saved if name not in known]
        self.fields['fields'].choices = choices
        self.fields['condition_field'].choices = [('', '---------'), *choices]

        # Changing the condition draws the form again with only the inputs it needs.
        self.fields['condition'].widget = HTMXSelect(choices=ConditionChoices)
        self.fields['condition'].help_text = _('When the fields are hidden.')
        condition = get_field_value(self, 'condition') or ConditionChoices.ALWAYS
        self.condition = condition if condition in self.CONDITION_INPUTS else ConditionChoices.ALWAYS
        names = ('condition_field', 'condition_values', 'condition_pattern')
        inputs = zip(names, self.CONDITION_INPUTS[self.condition])
        for name, spec in inputs:
            if spec is None:
                del self.fields[name]
            else:
                self.fields[name].label, self.fields[name].help_text = spec
        if self.condition in ConditionChoices.NEEDS_FIELD:
            self.fields['condition_field'].required = True
        if self.condition in ConditionChoices.NEEDS_VALUES:
            self.fields['condition_values'].required = True
        if self.condition in ConditionChoices.NEEDS_PATTERN:
            self.fields['condition_pattern'].required = True

    def clean(self):
        super().clean()
        # Inputs the chosen condition does not use are not on the form: clear their saved values.
        if 'condition_field' not in self.fields:
            self.instance.condition_field = ''
        if 'condition_values' not in self.fields:
            self.instance.condition_values = []
        if 'condition_pattern' not in self.fields:
            self.instance.condition_pattern = ''
        return self.cleaned_data


class FieldRuleImportForm(NetBoxModelImportForm):
    object_type = CSVContentTypeField(
        label=_('Object type'),
        queryset=_object_types(),
        required=False,
        help_text=_('Object type in the format app_label.model, for example dcim.site. Leave blank for all '
                    'object types.'),
    )
    condition = CSVChoiceField(label=_('Condition'), choices=ConditionChoices, required=False)
    groups = CSVModelMultipleChoiceField(
        label=_('User groups'),
        queryset=Group.objects.all(),
        required=False,
        to_field_name='name',
        help_text=_('Group names separated by commas, in double quotes.'),
    )
    except_groups = CSVModelMultipleChoiceField(
        label=_('Excluded user groups'),
        queryset=Group.objects.all(),
        required=False,
        to_field_name='name',
        help_text=_('Group names separated by commas, in double quotes.'),
    )

    # Left out of the CSV: the model's default (on, on, off, on), not off.
    enabled = forms.NullBooleanField(label=_('Enabled'), required=False)
    in_forms = forms.NullBooleanField(label=_('Forms'), required=False)
    in_detail = forms.NullBooleanField(label=_('Object pages'), required=False)
    in_tables = forms.NullBooleanField(label=_('Object lists'), required=False)

    class Meta:
        model = FieldRule
        fields = (
            'name', 'description', 'enabled', 'object_type', 'fields', 'condition', 'condition_field',
            'condition_values', 'condition_pattern', 'in_forms', 'in_detail', 'in_tables', 'groups',
            'except_groups', 'tags', 'comments',
        )

    def clean(self):
        super().clean()
        for name in ('enabled', 'in_forms', 'in_detail', 'in_tables'):
            if self.cleaned_data.get(name) is None:
                self.cleaned_data[name] = FieldRule._meta.get_field(name).default
        return self.cleaned_data

    def clean_condition(self):
        return self.cleaned_data.get('condition') or ConditionChoices.ALWAYS


class FieldRuleBulkEditForm(NetBoxModelBulkEditForm):
    model = FieldRule
    enabled = forms.NullBooleanField(label=_('Enabled'), required=False, widget=BulkEditNullBooleanSelect())
    in_forms = forms.NullBooleanField(label=_('Forms'), required=False, widget=BulkEditNullBooleanSelect())
    in_detail = forms.NullBooleanField(label=_('Object pages'), required=False, widget=BulkEditNullBooleanSelect())
    in_tables = forms.NullBooleanField(label=_('Object lists'), required=False, widget=BulkEditNullBooleanSelect())
    groups = DynamicModelMultipleChoiceField(label=_('User groups'), queryset=Group.objects.all(), required=False)
    except_groups = DynamicModelMultipleChoiceField(
        label=_('Excluded user groups'), queryset=Group.objects.all(), required=False,
    )
    description = forms.CharField(label=_('Description'), max_length=200, required=False)
    comments = CommentField()

    fieldsets = (
        FieldSet('enabled', 'description', name=_('Field Rule')),
        FieldSet('in_forms', 'in_detail', 'in_tables', name=_('Scope')),
        FieldSet('groups', 'except_groups', name=_('User Groups')),
    )
    nullable_fields = ('description', 'groups', 'except_groups', 'comments')


class FieldRuleFilterForm(NetBoxModelFilterSetForm):
    model = FieldRule
    fieldsets = (
        FieldSet('q', 'filter_id', 'tag'),
        FieldSet('enabled', 'object_type_id', 'field', 'condition', name=_('Rule')),
        FieldSet('in_forms', 'in_detail', 'in_tables', name=_('Scope')),
        FieldSet('group_id', 'except_group_id', name=_('User Groups')),
    )
    enabled = forms.NullBooleanField(
        label=_('Enabled'), required=False, widget=forms.Select(choices=BOOLEAN_WITH_BLANK_CHOICES),
    )
    object_type_id = forms.ModelMultipleChoiceField(
        label=_('Object type'), queryset=_object_types(), required=False,
    )
    field = forms.CharField(label=_('Field'), required=False)
    condition = forms.MultipleChoiceField(label=_('Condition'), choices=ConditionChoices, required=False)
    in_forms = forms.NullBooleanField(
        label=_('Forms'), required=False, widget=forms.Select(choices=BOOLEAN_WITH_BLANK_CHOICES),
    )
    in_detail = forms.NullBooleanField(
        label=_('Object pages'), required=False, widget=forms.Select(choices=BOOLEAN_WITH_BLANK_CHOICES),
    )
    in_tables = forms.NullBooleanField(
        label=_('Object lists'), required=False, widget=forms.Select(choices=BOOLEAN_WITH_BLANK_CHOICES),
    )
    group_id = DynamicModelMultipleChoiceField(label=_('User group'), queryset=Group.objects.all(), required=False)
    except_group_id = DynamicModelMultipleChoiceField(
        label=_('Except user group'), queryset=Group.objects.all(), required=False,
    )
    tag = TagFilterField(model)


class FieldUsageForm(forms.Form):
    """The object type picker of the Field Usage page."""
    object_type = ContentTypeChoiceField(
        label=_('Object type'),
        queryset=_object_types(),
        required=False,
    )
