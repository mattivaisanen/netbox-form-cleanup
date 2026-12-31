# Changelog

## Unreleased

New:

- Rules can hide content that other plugins add to object pages, such as
  cards on a device page. It is listed with the plugin's name in the field list
  and is hidden as a whole.

Fixed:

- Object pages no longer show "An error occurred when loading content from
  plugin" for plugins that add content to only some parts of a page.
- *When empty* rules hide the rows of a card that another plugin draws without
  an object, such as a lifecycle card on a device whose type has no lifecycle
  record. A card left with no rows is not drawn.
- A row that a card reads through another object, such as *Manufacturer*, is
  judged by the value it shows, so *When empty* no longer hides it when it has
  a value.
- Image and file fields without a file, such as a device type's front and rear
  image, count as empty, so *When empty* rules and leaving out empty fields
  hide them on forms and object pages.

## 0.3.0 (2026-12-22)

New:

- Rules also work on the add and edit forms of component templates, tags,
  custom fields, config contexts, users, groups and the other object types
  they were offered for but had no effect on.
- REST API: rules can be filtered by `except_group` (name).
- A warning when a setting is not `True` or `False`.

Changed:

- *Always* rules now also hide related objects and tags on filter and bulk
  edit forms. Existing rules may hide more there than before.
- Patterns look at the first 1000 characters of a value.
- Field Usage has a filter bar with *Filter* and *Clear*, and shows the number of
  objects as a badge.
- Python 3.12 is required, as for NetBox 4.7.
- **Hide Unused Fields** suggests a name for the rule.
- An empty list of field rules says what a rule is for.
- All texts are reviewed and use clear, standard English. *Condition field* is
  now *Field to check* and *Except user groups* is *Excluded user groups*.
  Stored values, settings and API fields keep their names; column headings in
  exports and label texts in the API follow the new texts.

Fixed:

- Field Usage names only the rules you may view.
- Rules for every object type open and save faster, and Field Usage reads its
  counts in far fewer queries.
- An unknown object type in the address of the rule form no longer causes an
  error.

## 0.2.0 (2026-11-21)

Supports NetBox 4.7 only (`max_version` 4.7.99), as the plugin wraps
NetBox 4.7 internals.

New:

- *Except user groups* on field rules: the rule never applies to members
  of these groups, even when they are in the rule's own user groups.
- `prepare_form_cleanup_uninstall` command and an *Uninstalling* section in
  the README.
- *Plugins → Field Usage*: pick an object type to see how many objects
  have a value in each field and which rules hide it, then add a rule for
  one field or for every unused field in one click.

Fixed:

- Empty (or hidden) tags, comments and custom fields are now left out on
  object pages drawn from their own templates, as most plugins' pages
  are. Before, only NetBox's core object pages left them out.
- The rule form no longer offers *Tagged items* and other generic reverse
  relations. They are no fields of the form or the page, so a rule for
  them hid nothing; use *Tags*.
- CSV exports of object lists keep columns that a rule removes from the
  list, as exports are never filtered.
- Field rules no longer apply to the field rule pages themselves, so a
  rule for every object type cannot hide parts of the rule form. Rules
  cannot be limited to the field rule type any more.
- *Clone* on a field rule keeps its fields, condition, user groups and
  except user groups.
- Deleting the last user group of a rule disables the rule, with a change
  log message, instead of leaving it to apply to everyone.
- Unexpected errors while hiding fields are logged (`netbox_form_cleanup`
  logger) instead of passing silently; the page still shows NetBox's own
  result.

## 0.1.0 (2026-10-26)

First release.

New:

- Field rules (*Plugins → Field Rules*): hide fields for one object type
  or every type, optionally only for some user groups. Rules have a REST
  API, CSV import, bulk edit, change log, tags and search.
- Conditions: *Always*, *While empty*, *While value is one of*, *Unless
  value is one of*, *While value matches a pattern* (regular expression)
  and *While empty or same as another field* (for example show an
  out-of-band IP only when it differs from the primary IP). Each field is
  judged by its own value unless another field is picked. Values match
  related objects by name, slug or ID and numbers by value (`0` matches
  0.0). The rule form shows only the inputs the chosen condition needs.
- Hidden fields move into a collapsed *More Fields* section on add and edit
  forms (also bulk edit and list filter forms for *Always* rules); their
  values are still saved.
- Hidden fields are left out of object pages, and with *Object lists* on,
  out of object lists and *Configure table*.
- Rules can hide rows that only exist on object pages (a device's total
  weight, GPS coordinates) and whole panels (a device's Virtual Device
  Contexts table).
- Setting and user preference to hide empty fields on object pages and
  empty columns in object lists.
- Superusers see every field unless they switch on *Apply field rules to
  me* in their preferences.
