"""Anker SOLIX V1 Smart EV Charger over local Modbus TCP."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN
from .coordinator import AnkerCoordinator, notify_once
from .datalog import DataLogger, LogView
from .push import watch

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SENSOR, Platform.NUMBER, Platform.SWITCH]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if hass.http and not hass.data.get(DOMAIN):  # once: authenticated CSV download
        hass.http.register_view(LogView())
        hass.data[DOMAIN] = True
    coord = AnkerCoordinator(hass, entry)
    try:
        await coord.async_config_entry_first_refresh()
        entry.runtime_data = coord
        await DataLogger(hass, entry, coord).async_start()
        entry.async_on_unload(watch(hass, entry, coord))
        entry.async_on_unload(entry.add_update_listener(_options_changed))
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        await coord.async_close()  # the charger takes only two clients: never leave one open on a retry
        raise
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.async_close()
    return ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    ir.async_delete_issue(hass, DOMAIN, f"log_size_{entry.entry_id}")  # no orphan repair left behind
    for problem in ("wrong_charger", "log_failed"):
        await notify_once(hass, entry, problem, False)


async def _options_changed(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
