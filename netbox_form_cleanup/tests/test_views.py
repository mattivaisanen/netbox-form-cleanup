"""The plugin's own pages and REST API."""
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import ObjectType
from dcim.models import Device, Site
from extras.models import CustomField
from users.models import Group, ObjectPermission
from utilities.querydict import prepare_cloned_fields

from ..fields import global_field_choices
from ..models import FieldRule
from .utils import NetBoxData

URL = 'plugins:netbox_form_cleanup:'
API = '/api/plugins/form-cleanup/rules/'


@override_settings(LOGIN_REQUIRED=True, EXEMPT_VIEW_PERMISSIONS=['*'])
class RulePageTests(NetBoxData, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.make_netbox()
        cls.vc_rule = cls.rule(['vc_position'], model=Device, name='VC position')

    def setUp(self):
        self.client.force_login(self.admin)

    def test_pages(self):
        for url in (
            reverse(URL + 'fieldrule_list'), self.vc_rule.get_absolute_url(), reverse(URL + 'fieldrule_add'),
            reverse(URL + 'fieldrule_edit', args=[self.vc_rule.pk]), reverse(URL + 'fieldrule_bulk_import'),
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_rules_never_hide_the_rule_form(self):
        self.set_pref(self.admin, 'apply_to_me', 'on')
        self.rule(['description'])
        page = self.client.get(reverse(URL + 'fieldrule_edit', args=[self.vc_rule.pk]))
        self.assertNotContains(page, 'data-form-cleanup-hidden=')
        page = self.client.get(reverse(URL + 'fieldrule_add'))  # every type's fields, but not a rule's own
        self.assertContains(page, 'value="asset_tag"')
        self.assertNotContains(page, 'value="condition_pattern"')

    def test_clone_keeps_fields(self):
        page = self.client.get(reverse(URL + 'fieldrule_add') + '?' + prepare_cloned_fields(self.vc_rule).urlencode())
        self.assertRegex(page.content.decode(), r'value="vc_position"\s+selected')

    def test_clone_keeps_except_groups(self):
        group = Group.objects.create(name='Clone exception')
        self.vc_rule.except_groups.set([group])
        cloned = prepare_cloned_fields(self.vc_rule)
        self.assertEqual(cloned.getlist('except_groups'), [str(group.pk)])

    def test_form_offers_the_types_fields(self):
        object_type = ObjectType.objects.get_for_model(Device)
        page = self.client.get(reverse(URL + 'fieldrule_add') + f'?object_type={object_type.pk}')
        self.assertContains(page, 'value="virtual_chassis"')

    def test_add_through_form(self):
        object_type = ObjectType.objects.get_for_model(Device)
        response = self.client.post(reverse(URL + 'fieldrule_add'), {
            'name': 'Asset tags', 'object_type': object_type.pk, 'fields': ['asset_tag'],
            'condition': 'always', 'in_forms': 'on', 'in_detail': 'on', 'enabled': 'on',
        })
        self.assertEqual(response.status_code, 302, response.content[:3000])
        self.assertEqual(FieldRule.objects.get(name='Asset tags').fields, ['asset_tag'])

    def test_form_shows_only_what_the_condition_needs(self):
        url = reverse(URL + 'fieldrule_add')
        page = self.client.get(url)
        self.assertNotContains(page, 'name="condition_field"')
        self.assertNotContains(page, 'name="condition_values"')
        page = self.client.get(url + '?condition=same')
        self.assertContains(page, 'name="condition_field"')
        self.assertNotContains(page, 'name="condition_values"')
        page = self.client.get(url + '?condition=is_not')
        self.assertContains(page, 'name="condition_field"')
        self.assertContains(page, 'name="condition_values"')
        self.assertNotContains(page, 'name="condition_pattern"')
        page = self.client.get(url + '?condition=regex')
        self.assertContains(page, 'name="condition_pattern"')
        self.assertNotContains(page, 'name="condition_values"')

    def test_switching_condition_clears_unused_inputs(self):
        rule = self.rule(['cluster'], model=Device, condition='is', condition_field='device_type',
                         condition_values=['vm-host'])
        object_type = ObjectType.objects.get_for_model(Device)
        response = self.client.post(reverse(URL + 'fieldrule_edit', args=[rule.pk]), {
            'name': rule.name, 'object_type': object_type.pk, 'fields': ['cluster'],
            'condition': 'always', 'in_forms': 'on', 'in_detail': 'on', 'enabled': 'on',
        })
        self.assertEqual(response.status_code, 302)
        rule.refresh_from_db()
        self.assertEqual((rule.condition, rule.condition_field, rule.condition_values), ('always', '', []))

    def test_csv_import(self):
        response = self.client.post(reverse(URL + 'fieldrule_bulk_import'), {
            'data': 'name,object_type,fields,condition,in_tables\n'
                    'Imported,dcim.device,"serial,asset_tag",always,true\n'
                    'Everywhere,,description,,false\n',
            'format': 'csv', 'csv_delimiter': ',',
        })
        self.assertEqual(response.status_code, 302)
        imported = FieldRule.objects.get(name='Imported')
        self.assertEqual(imported.fields, ['serial', 'asset_tag'])
        self.assertTrue(imported.in_tables)
        self.assertIsNone(FieldRule.objects.get(name='Everywhere').object_type)

    def test_field_usage(self):
        object_type = ObjectType.objects.get_for_model(Device)
        url = reverse(URL + 'field_usage')
        self.assertEqual(self.client.get(url).status_code, 200)
        page = self.client.get(url, {'object_type': object_type.pk})
        rows = {row['name']: row for row in page.context['usage']}
        self.assertEqual(page.context['total'], 2)
        self.assertEqual(rows['serial']['filled'], 1)  # One device of two has a serial.
        self.assertEqual(rows['asset_tag']['filled'], 0)
        self.assertEqual(rows['virtual_chassis']['filled'], 1)
        self.assertIsNone(rows['total_weight']['filled'])  # A page-only row: nothing stored to count.
        self.assertEqual(rows['vc_position']['rules'], [self.vc_rule])
        # "Hide Unused Fields" opens the rule form with the unused fields picked.
        self.assertIn('fields=asset_tag', page.context['unused_query'])
        self.assertNotIn('fields=serial', page.context['unused_query'])
        form = self.client.get(reverse(URL + 'fieldrule_add') + '?' + rows['serial']['add_query'])
        self.assertRegex(form.content.decode(), r'value="serial"\s+selected')


    def test_unknown_object_type_in_url(self):
        self.assertEqual(self.client.get(reverse(URL + 'fieldrule_add') + '?object_type=x').status_code, 200)

    def test_every_type_reads_custom_fields_once(self):
        for name in ('contract', 'room'):
            field = CustomField.objects.create(name=name, type='text')
            field.object_types.set([ObjectType.objects.get_for_model(model) for model in (Device, Site)])
        with self.assertNumQueries(3):  # Object types, custom fields, and the types of those.
            names = {name for name, _label in global_field_choices()}
        self.assertLessEqual({'cf_contract', 'cf_room'}, names)


@override_settings(LOGIN_REQUIRED=True)
class FieldUsagePermissionTests(NetBoxData, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.make_netbox()

    def test_only_viewable_rules_are_named(self):
        shown = self.rule(['asset_tag'], model=Device, name='Shown rule')
        self.rule(['asset_tag', 'airflow'], model=Device, name='Other rule')
        object_type = ObjectType.objects.get_for_model(Device)
        rules = ObjectPermission.objects.create(name='One rule', actions=['view'], constraints={'pk': shown.pk})
        rules.object_types.set([ObjectType.objects.get_for_model(FieldRule)])
        devices = ObjectPermission.objects.create(name='Devices', actions=['view'])
        devices.object_types.set([object_type])
        for permission in (rules, devices):
            permission.users.add(self.user)
        self.client.force_login(self.user)
        page = self.client.get(reverse(URL + 'field_usage'), {'object_type': object_type.pk})
        self.assertContains(page, 'Shown rule')
        self.assertNotContains(page, 'Other rule')
        # Fields another rule hides already are still left out of "Hide Unused Fields".
        self.assertNotIn('fields=airflow', page.context['unused_query'])


@override_settings(LOGIN_REQUIRED=True)
class ApiTests(NetBoxData, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.make_netbox()

    def setUp(self):
        self.client.force_login(self.admin)

    def test_create_and_validate(self):
        response = self.client.post(API, {
            'name': 'VC', 'object_type': 'dcim.device', 'fields': ['virtual_chassis', 'vc_position'],
            'condition': 'empty', 'condition_field': 'virtual_chassis',
        }, content_type='application/json')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['object_type'], 'dcim.device')
        response = self.client.post(API, {'name': 'Bad', 'object_type': 'dcim.device', 'fields': ['nope']},
                                    content_type='application/json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('fields', response.json())

    def test_rules_never_change_the_api(self):
        self.rule(['serial'], model=Device, in_tables=True)
        self.set_pref(self.admin, 'apply_to_me', 'on')
        response = self.client.get(f'/api/dcim/devices/{self.plain.pk}/')
        self.assertEqual(response.json()['serial'], 'SER-1')
