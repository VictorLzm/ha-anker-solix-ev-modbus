"""Polling, writes and charge-session tracking over one persistent Modbus TCP link."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta
import logging

from pymodbus.client import AsyncModbusTcpClient

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.translation import async_get_translations
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_MAX_CURRENT, CONF_SCAN_INTERVAL, DEFAULT_PORT, DEFAULTS, DEVICE_ID, DOMAIN,
    HOLD_COUNT, HOLD_START, INPUT_COUNT, INPUT_START, REG_MAX_CURRENT, SESSION_CODES,
    max_power, parse,
)
from .push import push

_LOGGER = logging.getLogger(__name__)


class ChargerError(HomeAssistantError):
    """Modbus communication failed."""


async def read_all(client: AsyncModbusTcpClient) -> dict:
    """Read both register blocks and decode them."""
    if not client.connected and not await client.connect():
        raise ChargerError("cannot connect")
    inp = await client.read_input_registers(INPUT_START, count=INPUT_COUNT, device_id=DEVICE_ID)
    hold = await client.read_holding_registers(HOLD_START, count=HOLD_COUNT, device_id=DEVICE_ID)
    if inp.isError() or hold.isError():
        raise ChargerError(f"modbus error: {inp} / {hold}")
    return parse(inp.registers, hold.registers)


async def notify_once(hass: HomeAssistant, entry: ConfigEntry, problem: str, active: bool, **placeholders: str) -> bool:
    """Notify once when a problem starts, take it away when it is over. True only when it starts."""
    notified = hass.data.setdefault(f"{DOMAIN}_notified", set())  # outlives the coordinator: each setup retry makes a new one
    key = f"{DOMAIN}_{entry.entry_id}_{problem}"
    if active == (key in notified):
        return False
    if active:
        notified.add(key)
        texts = await async_get_translations(hass, hass.config.language, "exceptions", {DOMAIN})
        persistent_notification.async_create(
            hass, texts[f"component.{DOMAIN}.exceptions.{problem}.message"].format(**placeholders),
            title=f"{entry.title} ({entry.data[CONF_HOST]})", notification_id=key)
    else:
        notified.discard(key)
        persistent_notification.async_dismiss(hass, key)
    return active


class AnkerCoordinator(DataUpdateCoordinator[dict]):
    """Owns the only Modbus connection: the charger accepts just two clients."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.opts = {**DEFAULTS, **entry.options}
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN,
            update_interval=timedelta(seconds=self.opts[CONF_SCAN_INTERVAL]),
        )
        self.client = AsyncModbusTcpClient(
            entry.data[CONF_HOST], port=entry.data.get(CONF_PORT, DEFAULT_PORT), timeout=5
        )
        self._lock = asyncio.Lock()
        self.in_session: bool | None = None  # None until the first read
        self.peak_power = 0
        self._session = {}  # the counters last read during the charge
        self._writeback_failed = False
        self.log_size_kb: float | None = None
        self.log_path = None  # set by DataLogger
        self.session_listeners: list[Callable[[str], None]] = []

    async def _async_update_data(self) -> dict:
        try:
            async with self._lock:
                data = await read_all(self.client)
            if not data["serial"]:  # e.g. the charger is still starting: a bad reading, not another charger
                raise ChargerError("no serial number in the answer")
        except Exception as err:  # pymodbus raises many types; any of them means "offline"
            self.client.close()
            raise UpdateFailed(f"Anker charger unreachable: {err}") from err
        # Before any write: with two chargers, the router may give this IP to the other one, which has its own limit.
        wrong = data["serial"] != self.config_entry.unique_id
        if wrong:
            self.client.close()
        if await notify_once(self.hass, self.config_entry, "wrong_charger", wrong):
            await push(self.hass, self.config_entry, "wrong_charger")
        if wrong:
            raise UpdateFailed(translation_domain=DOMAIN, translation_key="wrong_charger")
        cap = self.opts[CONF_MAX_CURRENT]
        # The charger falls back to 32 A after a Modbus timeout: put the user's limit back.
        if data["current_setpoint"] > cap:
            # Once per failure streak, not every poll (same for the error below).
            (_LOGGER.debug if self._writeback_failed else _LOGGER.warning)("Charger setpoint %s A was above the %s A limit chosen by the user; writing the limit back", data["current_setpoint"], cap)
            try:
                await self.async_write(REG_MAX_CURRENT, round(cap * 10))
                data["current_setpoint"] = cap
                data["max_power_configured"] = max_power(cap, data["phases"])
                self._writeback_failed = False
            except ChargerError as err:  # keep the fresh readings; the next poll retries
                (_LOGGER.debug if self._writeback_failed else _LOGGER.error)("Could not write the %s A limit back: %s", cap, err)
                self._writeback_failed = True
        else:
            self._writeback_failed = False  # back under the limit: the next failure is news again
        self._track_session(data)
        data["log_size_kb"] = self.log_size_kb
        return data

    def _track_session(self, data: dict) -> None:
        # shortcut: the peak restarts at 0 if HA restarts mid-session; persist it if that matters.
        active = data["status_code"] in SESSION_CODES
        event = None
        if active and self.in_session is False:
            self.peak_power, event = 0, "session_start"
        elif not active and self.in_session:
            event = "session_end"
            # The charger may already be back to 0: the log, the event and the alert need the real values.
            data |= {k: max(v, data[k]) for k, v in self._session.items()}
        if active:
            self.peak_power = max(self.peak_power, data["power"])
            self._session = {k: data[k] for k in ("session_energy", "session_duration")}
        data["peak_power"] = self.peak_power
        self.in_session = active
        if event:
            self.data = data  # listeners read the fresh values
            self.hass.bus.async_fire(f"{DOMAIN}_session", {"type": event, **data})
            for listener in self.session_listeners:
                listener(event)

    async def async_write(self, address: int, value: int) -> None:
        async with self._lock:
            try:
                if not self.client.connected and not await self.client.connect():
                    raise ChargerError("cannot connect")
                res = await self.client.write_register(address, value, device_id=DEVICE_ID)
            except Exception as err:
                self.client.close()
                raise ChargerError(translation_domain=DOMAIN, translation_key="write_failed",
                                   translation_placeholders={"error": str(err)}) from err
        if res.isError():
            raise ChargerError(translation_domain=DOMAIN, translation_key="write_refused",
                               translation_placeholders={"error": f"{address}={value}: {res}"})

    async def async_close(self) -> None:
        self.client.close()
