# netbox-form-cleanup

NetBox shows every field it has on every form and page, whether you use it or
not. This plugin hides the ones you don't use, so people filling in and
reading NetBox see only what matters to them. It is for NetBox admins who
want shorter forms and cleaner pages without changing any data.

![A device form with its unused fields under More Fields](docs/images/more-fields.png)

## What it does

- **Field rules.** Hide fields for one object type or for all of them, custom
  fields included.
- **Conditions.** Hide a field always, or only while it is empty, has a
  certain value, matches a pattern or repeats another field.
- **Forms.** Hidden fields move into a collapsed *More Fields* section and are
  still saved.
- **Object pages.** Hidden fields, and whole panels if you like, are left out.
- **Object lists.** A rule can also remove its fields' columns.
- **Empty fields.** Optionally leave out everything without a value. Each user
  can choose for themselves.
- **User groups.** Limit a rule to some groups, or leave some out.
- **Field Usage.** See which fields nobody fills in, and hide them in one
  click.

Superusers see every field unless they choose otherwise. How each of these
works: [docs/rules.md](docs/rules.md).

**Hiding is not access control.** A hidden field can still be read and changed
under *More Fields*, in the REST API, GraphQL and exports. Use NetBox's
permissions to protect data.

## Requirements

- NetBox 4.7 (tested on 4.7.0 and 4.7.7). On another version the plugin is
  skipped with a warning and NetBox starts without it.
- Python 3.12 or later, as NetBox itself.

## Installation

```bash
pip install git+https://github.com/mattivaisanen/netbox-form-cleanup.git@v0.3.0
```

Add the plugin to `configuration.py`:

```python
PLUGINS = ['netbox_form_cleanup']
```

Create its table, then restart NetBox and its worker:

```bash
python manage.py migrate
```

Add your first rule under *Plugins → Field Rules*.

## Upgrading

Install the new version's tag the same way, run `python manage.py migrate` and
restart NetBox and its worker. The [changelog](CHANGELOG.md) says what changed.

## Uninstalling

Clean up while the plugin is still installed:

```bash
python manage.py prepare_form_cleanup_uninstall --dry-run   # only shows what would go
python manage.py prepare_form_cleanup_uninstall
python manage.py migrate netbox_form_cleanup zero
```

The first command removes what NetBox itself stores about field rules, such as
change log entries, bookmarks and user preferences. The last one drops the
rules. Then take `netbox_form_cleanup` out of `PLUGINS`, restart NetBox and its
worker, and run `pip uninstall netbox-form-cleanup`.

## Documentation

- [Field rules](docs/rules.md): what rules do on forms, pages and lists
- [Configuration](docs/configuration.md): settings, preferences, rule fields
  and permissions
- [Developer guide](DEVELOPER.md)
- [Changelog](CHANGELOG.md)

## License

Apache-2.0, see [LICENSE](LICENSE).
