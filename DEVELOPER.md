# Developer guide

How the plugin works and why, for anyone changing it.

## Rules

`models.FieldRule` is a NetBoxModel (change log, tags, custom fields, REST
API). `fields.py` says which field names a rule may use (`field_choices()`:
a model's forward fields and many-to-many fields, plus `cf_<name>` for
custom fields; `global_field_choices()`: the union over every public model,
which reads all custom fields in one go rather than once per model)
and what counts as empty (`is_empty()`: `None`, blank strings, empty
lists, related managers without objects; `False` and `0` are values).
`field_choices()` also offers `page_attributes()`: the row names of the
`ObjectAttributesPanel`s in the model's registered detail view layout
(`registry['views']`), for rows that are no field (`total_weight`), and
every panel of that layout as `panel:<key>` (`fields.panel_key()`: the
model label for `ObjectsTablePanel`, else the slugified title).
`FieldRule.clean()` checks names against those lists.

`rules.py` decides what applies to the current request:

- `active_rules(request)`: enabled rules whose user groups (if any) include
  the user and whose except user groups do not (`applies_to()`), read once
  per request and kept on the request.
  Superusers get none unless `exempt_superusers` is off or their
  `apply_to_me` preference is on. The request comes from
  `netbox.context.current_request`, which NetBox's middleware sets.
- `rules_for(model, where)`: those that are on for forms, object pages or
  lists, and are global or for the model. The plugin's own model gets
  none (`fields.OWN_APP`), and `fields.rule_object_types()` leaves it out
  of the object types and global field names a rule can use.
- `hidden_fields(rules, names, value_of, model=...)`: the names the rules
  hide. `value_of(name)` gives the current value for conditional rules (each
  target's own, or the rule's `condition_field` for all; `rules._tests`
  holds one test per condition);
  without it, or with `always_only`, only *Always* rules count. Values
  come from a saved object (`fields.object_value()`: related objects by ID)
  or a form (`BoundField.value()`: IDs, often as text; a condition field the
  form lacks is read from `form.instance`). So comparisons go through
  `fields.value_labels()` (*value is one of*, *matches a pattern*: an ID is looked up on the
  field's related model to add its name, slug and display; all lower case)
  and `fields.comparable()` (*same as*: related objects reduced to their
  ID as text, lists sorted; an empty field counts as same, it adds
  nothing). A value that cannot be read hides nothing. The rule form
  (`forms.FieldRuleForm.CONDITION_INPUTS`) redraws on condition change
  (HTMXSelect) and leaves out inputs the condition does not use; saving
  clears their stored values.
- `hide_empty(request, 'detail' | 'tables')`: the user's preference, else
  the setting.

`signals.py` keeps a rule from widening by itself: an empty user group list
means everyone, so when the last user group of an enabled rule is deleted
the rule is disabled, with a change log message. With a request NetBox's
`handle_deleted_object` removes the group from the rule first (an m2m
`post_remove`, caught by `rule_groups_changed()`, which checks
`core.signals._signals_received` to tell a deletion from an edit); without
one (scripts, shell) `group_deleting()` / `group_deleted()` note and check
the rules around the delete. Except user groups need nothing. Receivers are
connected from `ready()` with `dispatch_uid`s.

## Wrapped NetBox internals

Everything is wired in `hooks/` from `ready()`. Each wrapper calls
NetBox's own code first, only changes what is drawn, and falls back to
NetBox's result when something unexpected happens (a page never breaks
over cosmetics). When NetBox no longer has something a wrapper needs, that
wrapper is left out with a warning in the log. Check these on every NetBox upgrade; each has tests.

| NetBox internal | Wrapper | Why |
| --- | --- | --- |
| `utilities.templatetags.form_helpers.render_field` (template tag) | `hooks/forms.py` | Every form field NetBox draws goes through it, in fieldset-based forms and hand-written form templates (the device form is one) alike. The replacement draws the same template and wraps a hidden field in `<div data-form-cleanup-hidden="name">`. It is registered under the same name in NetBox's tag library during `ready()`, before any template is compiled. |
| `netbox.ui.panels.ObjectAttributesPanel.get_context` / `should_render` | `hooks/panels.py` | Object pages: drops attribute rows. Row names come from `panel._attrs` in the order NetBox lists them (respecting `only`/`exclude`); if the counts differ the panel is left alone. A row stands for its own name and, when its accessor is a plain field name, that field too (the device panel's *Parent device* reads `parent_bay`). A panel left without rows is not rendered. |
| `netbox.models.features.CustomFieldsMixin.get_custom_fields_by_group` | `hooks/panels.py` | Drops `cf_<name>` fields and empty ones. NetBox calls it only to draw custom fields: from `CustomFieldsPanel` and from `inc/panels/custom_fields.html`, which hand-written (mostly plugin) object pages include. Outside a request it returns NetBox's result unchanged. |
| `django.template.loader_tags.IncludeNode.render` | `hooks/panels.py` | Hand-written object pages include `inc/panels/tags.html` and `inc/panels/comments.html` rather than using `TagsPanel` / `CommentsPanel`. For exactly those two fixed template names it draws nothing when `tags` / `comments` is hidden, or empty and empty fields are hidden. Every other include goes straight to Django. |
| `netbox.ui.panels.Panel.render` | `hooks/panels.py` | Returns nothing for a panel a rule names as `panel:<key>`. |
| Page methods of registered `PluginTemplateExtension` classes (`alerts`, `left_page`, `right_page`, `full_width_page`) | `hooks/panels.py` | Other plugins add page content through these, outside the page's layout. They return nothing when a rule names `panel:extension:<plugin>.<class>` (`fields.extension_key()`). Plugins register extensions in their own `ready()`, possibly after this one, so `wrap_extensions()` runs on `request_started` and skips methods it already wrapped. `fields.extension_choices()` offers the extensions in `registry['plugins']['template_extensions']` for the model. |
| `CommentsPanel.should_render`, `TagsPanel.should_render` | `hooks/panels.py` | Skips the panel when `comments` / `tags` is hidden, or empty and empty fields are hidden. |
| `netbox.tables.NetBoxTable.configure` | `hooks/tables.py` | Adds rule columns to the table's `exclude` before NetBox applies the user's columns (as NetBox does for custom link columns), and hides columns empty on the current page after pagination. Skipped for CSV exports (`?export`), which NetBox draws from the same table. |
| `netbox.tables.BaseTable._get_columns` | `hooks/tables.py` | Columns hidden for being empty still count as selected, so *Configure table* keeps them. |

The "More Fields" section itself is built in the browser by
`templates/netbox_form_cleanup/inc/head.html`, added to every page's
`<head>` by a template extension (`template_content.py`). Its CSS hides
marked fields until the script has moved them, so nothing jumps. The
script moves each marked field into one section per form, placed after the
form's last field group (above the buttons), hides groups left with only
their heading, counts the fields, collapses the section unless a field in
it has an error, and runs again after HTMX redraws part of a form. Moving
keeps the field inside its `<form>`, so it is still submitted.

Which fields a form hides is worked out on the first `render_field` of that
form (`hooks.forms.hidden_for()`), after every `__init__` in the form's
class chain has run, and cached on the form. `_kind()` decides which rules
count:

- Add and edit forms use every rule and judge conditions by the field's
  current value (submitted data, else initial). These are `NetBoxModelForm`s,
  and other `ModelForm`s that the model's registered `add` or `edit` view uses
  (component templates, tags, users...). Checking the registered view leaves
  out forms for one special task, such as adding a device to a virtual chassis.
- Bulk edit and filter forms (`NetBoxModelBulkEditForm`,
  `NetBoxModelFilterSetForm`) describe no single object, so only *Always*
  rules count.
- Other forms are never touched.

A form can have its own name for a model field: `tenant_id` and `tag` on
filter forms, `add_tags` and `remove_tags` on bulk edit. `_form_names()` maps a
rule's name to those, for real model fields only.

## Field Usage page

`views.FieldUsageView` (needs `view_fieldrule`) counts, per field of the
picked type (`usage.field_usage()`), the objects the user may view that
have a value, in one aggregate query plus one per many-to-many field (and one
per field if the aggregate fails). "Empty" matches
`fields.is_empty()` (NULL, blank text, empty arrays or JSON, no related
objects; custom fields by their `custom_field_data` key). Page-only rows
and panels have no stored value and show no count. The *Rule* buttons link
to the add form with `object_type`, `fields` and `name` in the query
string, which NetBox's edit view uses as initial data. Only rules the user may
view are named, but *Hide Unused Fields* skips fields any enabled rule hides.

## Uninstalling

`management/commands/prepare_form_cleanup_uninstall.py` deletes NetBox's own
rows about field rules (change log, journal, bookmarks, notifications, tag
assignments, search cache, jobs...), takes the field rule object type off
custom fields, tags, event rules, permissions and the like, and removes
`plugins.netbox_form_cleanup` from every user's preferences.

## Design decisions

- Display only: hidden fields move into *More Fields* (still submitted),
  never removed; the REST API, GraphQL, exports and data are untouched.
- Rules are NetBoxModel objects managed in the UI, so change log, permissions
  and the REST API come from NetBox.
- A required field without a value is never hidden; the section opens on
  errors.
- Superusers see everything unless they opt in (`apply_to_me`).
- Hiding empty fields is a global setting plus a per-user preference.
- Patterns use Python's `re`, which has no time limit, on at most 1000
  characters of a value (`rules.PATTERN_TEXT_LENGTH`).
- No runtime dependencies and no required plugins; `min_version` and
  `max_version` follow the CI matrix and the wrapped internals above.

## Not covered (and why)

- Form fields drawn without `render_field`: the comments box and the
  changelog message (fixed places in NetBox's form template), inline field
  rows. Fields in tabbed groups do go through it and are moved.
- Attribute rows on object pages drawn from hand-written templates. Their
  Tags, Comments and Custom Fields panels are covered (see the table).
- The REST API, GraphQL and exports: hiding is a display choice.

## Tests

`netbox_form_cleanup/tests/`, run from a NetBox checkout:

```bash
python manage.py test netbox_form_cleanup
```

`test_rules.py` (validation, matching, groups, superusers, preferences),
`test_ui.py` (forms, object pages, lists) and `test_views.py` (rule pages,
Field Usage, CSV import, REST API). With netbox-change-approval installed the tests
write as an approved change would.

CI (`.github/workflows/test.yml`) tests pull requests on the newest supported
NetBox, next to netbox-change-approval. Run it by hand before a release to also
test the oldest supported NetBox with this plugin alone.
