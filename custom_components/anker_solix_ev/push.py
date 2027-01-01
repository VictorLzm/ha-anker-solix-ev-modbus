"""Alerts sent to the phones chosen in the settings, through Home Assistant's own notify entities."""
from __future__ import annotations

from collections.abc import Callable
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.helpers.translation import async_get_translations

from .const import CONF_NOTIFY_DETAILS, CONF_NOTIFY_DEVICES, CONF_NOTIFY_EVENTS, DEFAULTS, DOMAIN, SESSION_CODES

_LOGGER = logging.getLogger(__name__)


def _identity(hass: HomeAssistant, entry: ConfigEntry) -> str:
    """Name, area and IP of the charger: only for users who allowed them in the notifications."""
    device = next(iter(dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)), None)
    area = ar.async_get(hass).async_get_area(device.area_id) if device and device.area_id else None
    name = (device and (device.name_by_user or device.name)) or entry.title
    return " · ".join(filter(None, (name, area and area.name, entry.data[CONF_HOST])))


async def push(hass: HomeAssistant, entry: ConfigEntry, event: str, energy: float = 0) -> None:
    opts = {**DEFAULTS, **entry.options}
    if not opts[CONF_NOTIFY_DEVICES] or event not in opts[CONF_NOTIFY_EVENTS]:
        return
    lang = hass.config.language
    texts = await async_get_translations(hass, lang, "exceptions", {DOMAIN})  # the only free texts hassfest allows
    text = lambda key: texts[f"component.{DOMAIN}.exceptions.push_{key}.message"]
    kwh = f"{energy:.1f}".replace(".", "," if lang.startswith("fr") else ".")
    try:
        await hass.services.async_call("notify", "send_message", {
            "title": _identity(hass, entry) if opts[CONF_NOTIFY_DETAILS] else text("title"),
            "message": text(event).format(energy=kwh),
        }, target={"entity_id": opts[CONF_NOTIFY_DEVICES]})
    except HomeAssistantError as err:  # an alert that cannot leave must never stop the readings
        _LOGGER.error("Could not send the '%s' notification: %s", event, err)


def watch(hass: HomeAssistant, entry: ConfigEntry, coord) -> Callable[[], None]:
    """Push when a charge ends or the charger reports an error. Returns the function that stops it."""
    last = dict(coord.data)

    @callback
    def changed() -> None:
        nonlocal last
        old, last = last, dict(coord.data)
        if last["status"] == "error":
            if old["status"] != "error":
                hass.async_create_task(push(hass, entry, "error"))
        elif old["status_code"] in SESSION_CODES and last["status_code"] not in SESSION_CODES:
            hass.async_create_task(push(hass, entry, "session_end", last["session_energy"]))

    return coord.async_add_listener(changed)
