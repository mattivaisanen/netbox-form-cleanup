"""
The NetBox internals this plugin wraps (see DEVELOPER.md). Each wrapper
calls NetBox's own code first and only changes what is drawn; it never
changes data or what a form saves. `apply()` runs once from ready().
"""
import logging
from importlib import import_module

logger = logging.getLogger('netbox_form_cleanup')

_applied = False


def apply():
    global _applied
    if _applied:
        return
    for name in ('forms', 'panels', 'tables'):
        try:
            import_module(f'.{name}', __name__).apply()
        except (ImportError, AttributeError) as e:
            # This NetBox lacks something the wrapper needs: leave its own pages as they are.
            logger.warning('Fields are not hidden on %s because this version of NetBox works differently (%s)', name, e)
    _applied = True
