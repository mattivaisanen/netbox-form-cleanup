"""User preferences (shown under the user's Preferences page). Read with rules.preference()."""
from django.utils.translation import gettext_lazy as _

from users.preferences import UserPreference

_DEFAULT_ON_OFF = (
    ('', _('Default')),
    ('on', _('On')),
    ('off', _('Off')),
)

preferences = {
    'hide_empty_detail': UserPreference(
        label=_('Hide empty fields on object pages'),
        choices=_DEFAULT_ON_OFF,
        default='',
        description=_('Hide fields that have no value. "Default" uses the setting of your administrator.'),
    ),
    'hide_empty_tables': UserPreference(
        label=_('Hide empty columns in object lists'),
        choices=_DEFAULT_ON_OFF,
        default='',
        description=_('Hide columns that have no value on the current page. "Default" uses the setting of '
                      'your administrator.'),
    ),
    'apply_to_me': UserPreference(
        label=_('Apply field rules to me (superusers only)'),
        choices=(
            ('off', _('Off: show all fields')),
            ('on', _('On: show what other users see')),
        ),
        default='off',
        description=_('Superusers see all fields unless this is on. This has no effect for other users.'),
    ),
}
