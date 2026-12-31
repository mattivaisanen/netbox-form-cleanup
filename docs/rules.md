# Field rules

*Plugins → Field Rules* lists the rules. A rule names one or more fields and
either one object type or every type that has those fields. Rules have a change
log, tags, custom fields, CSV import, bulk edit, a REST API and permissions,
like any other NetBox object. Every field of a rule is described in
[configuration.md](configuration.md#field-rules).

## Conditions

| Condition | Hides a field | Example |
| --- | --- | --- |
| *Always* | for good | Asset tags, if you don't use them |
| *When empty* | while it has no value | Latitude and longitude while *Physical address* is empty |
| *When the value is one of* | while it has one of the values | Airflow while it is `passive` |
| *Unless the value is one of* | while it has any other value, or none | Part number, unless the manufacturer is `Example Networks` |
| *When the value matches a pattern* | while a regular expression matches | Descriptions that start with `Imported` |
| *When empty or the same as another field* | while it adds nothing new | Shipping address when it equals the physical address |

A condition looks at each field's own value, or at one other field that then
decides for all of them.

## Forms

- Hidden fields move into **More Fields** at the end of the form. Their values
  are saved as usual, and the section opens by itself when one has an error.
- A required field without a value stays in sight.
- Bulk edit and filter forms follow *Always* rules only, as they describe no
  single object. Related objects and tags are hidden there too: *Tenant* also
  hides the tenant filter, and *Tags* hides *Add tags* and *Remove tags*.

These always stay where they are:

- the comments box and the changelog message
- fields that share one line, such as a rack's outer dimensions
- fields that belong to several others at once. An IP or MAC address, for
  example, is assigned with separate *Interface* fields, which a rule for
  *Assigned object* does not hide on the form
- forms that are not an object's own add, edit, bulk edit or filter form, such
  as scripts, preferences and *Add member* on a virtual chassis

Object types without an add or edit page have no form for a rule to change.

## Object pages

- Hidden fields are left out, and a panel with nothing left to show is not
  drawn.
- Rows that only exist on the page, such as a device's *GPS coordinates*, and
  whole panels can be hidden too.
- Pages that a plugin draws with its own templates follow rules only for tags,
  comments and custom fields.
- Content that another plugin adds to an object page, such as cards on a
  device page, is listed under the plugin's name, for example *Device content
  (Example plugin)*. A rule hides all of that plugin's content on the page at
  once, with the condition *Always*. The rows of such a card belong to the
  object the card shows, so hide single rows with a rule for that object type.
  When the card has no object to show, for example a device whose type has no
  record in that plugin, every row is empty: *When empty* rules for object
  pages hide those rows whatever object type they are for, and a card left
  with no rows is not drawn.

## Object lists

With *Object lists* on, an *Always* rule removes its columns from the list and
from *Configure table*. CSV exports keep them.

## Empty fields

A setting, which each user can override in their preferences, leaves out every
field without a value on object pages, and every column without a value on the
current page of a list. *Configure table* still shows those columns as selected.

## Who rules apply to

- Everyone, or only members of the rule's user groups.
- Never members of its *Excluded user groups*, even if they are in both.
- Superusers only when they switch on *Apply field rules to me* in their
  preferences, or when the `exempt_superusers` setting is off.

When a rule's last user group is deleted, the rule is disabled instead of
applying to everyone. Its change log says why.

## Field Usage

*Plugins → Field Usage* counts, for one object type, how many of the objects
you may view have a value in each field, and names the rules that hide it.
A button opens a new rule for a field, and *Hide Unused Fields* opens one rule
with every field that no object uses and no rule hides.
