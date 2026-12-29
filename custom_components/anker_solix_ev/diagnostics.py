"""'Download diagnostics': config, options and the last reading, for bug reports."""
from __future__ import annotations

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST

TO_REDACT = {CONF_HOST, "serial", "unique_id"}  # the unique id is the serial


async def async_get_config_entry_diagnostics(hass, entry) -> dict:
    coord = getattr(entry, "runtime_data", None)  # absent while the charger has never answered: still useful for a bug report
    return async_redact_data({
        "entry": entry.as_dict(),
        "data": coord and coord.data,
        "last_update_success": bool(coord and coord.last_update_success),
    }, TO_REDACT)
