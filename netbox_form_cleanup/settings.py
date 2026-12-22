"""Reads PLUGINS_CONFIG['netbox_form_cleanup'] and warns about wrong values."""
from django.core.checks import Warning, register

from netbox.plugins.utils import get_plugin_config

PLUGIN = 'netbox_form_cleanup'

#: Every setting is on or off. The defaults are in FormCleanupConfig.default_settings.
SETTINGS = ('exempt_superusers', 'hide_empty_detail', 'hide_empty_tables')


def get_setting(name):
    """The setting's value, or its default when the configured one is not True or False."""
    value = get_plugin_config(PLUGIN, name)
    if isinstance(value, bool):
        return value
    from . import FormCleanupConfig

    return FormCleanupConfig.default_settings[name]


@register()
def check_settings(app_configs, **kwargs):
    """Runs with manage.py commands such as migrate. No database queries."""
    return [
        Warning(f'{PLUGIN}: {name} must be True or False. The default value is used.', id=f'{PLUGIN}.W001')
        for name in SETTINGS
        if not isinstance(get_plugin_config(PLUGIN, name), bool)
    ]
