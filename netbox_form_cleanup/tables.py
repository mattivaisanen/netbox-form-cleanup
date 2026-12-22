import django_tables2 as tables
from django.utils.translation import gettext_lazy as _

from netbox.tables import NetBoxTable, columns

from .models import FieldRule

__all__ = ('FieldRuleTable',)


class FieldRuleTable(NetBoxTable):
    name = tables.Column(verbose_name=_('Name'), linkify=True)
    enabled = columns.BooleanColumn(verbose_name=_('Enabled'))
    object_type = columns.ContentTypeColumn(verbose_name=_('Object Type'), default=_('All Object Types'))
    fields = columns.ArrayColumn(verbose_name=_('Fields'))
    condition = columns.ChoiceFieldColumn(verbose_name=_('Condition'))
    condition_field = tables.Column(verbose_name=_('Field to Check'))
    condition_values = columns.ArrayColumn(verbose_name=_('Values'))
    condition_pattern = tables.Column(verbose_name=_('Pattern'))
    in_forms = columns.BooleanColumn(verbose_name=_('Forms'))
    in_detail = columns.BooleanColumn(verbose_name=_('Object Pages'))
    in_tables = columns.BooleanColumn(verbose_name=_('Object Lists'))
    groups = columns.ManyToManyColumn(verbose_name=_('User Groups'), linkify_item=True)
    except_groups = columns.ManyToManyColumn(verbose_name=_('Excluded User Groups'), linkify_item=True)
    comments = columns.MarkdownColumn(verbose_name=_('Comments'))
    tags = columns.TagColumn(url_name='plugins:netbox_form_cleanup:fieldrule_list')

    class Meta(NetBoxTable.Meta):
        model = FieldRule
        empty_text = _('No field rules found. A field rule hides fields that you do not use.')
        fields = (
            'pk', 'id', 'name', 'enabled', 'object_type', 'fields', 'condition', 'condition_field',
            'condition_values', 'condition_pattern', 'in_forms', 'in_detail', 'in_tables', 'groups', 'except_groups',
            'description',
            'comments', 'tags', 'created', 'last_updated',
        )
        default_columns = (
            'pk', 'name', 'enabled', 'object_type', 'fields', 'condition', 'in_forms', 'in_detail', 'in_tables',
            'groups',
        )
