"""The large-log Repair: download a copy, then raise the threshold or shorten the retention."""
from __future__ import annotations

from datetime import timedelta
import math

import voluptuous as vol

from homeassistant.components.http.auth import async_sign_path
from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.helpers import selector as sel

from .const import (
    CONF_LOG_MAX_SIZE, CONF_LOG_RETENTION, CONF_LOG_RETENTION_UNIT, DEFAULTS, DOMAIN, RETENTION_UNITS,
)

DEFAULT_RAISE_MB = 20


async def async_create_fix_flow(hass: HomeAssistant, issue_id: str, data: dict | None) -> RepairsFlow:
    return LogSizeFlow(data["entry_id"])


class LogSizeFlow(RepairsFlow):
    def __init__(self, entry_id: str) -> None:
        self.entry_id = entry_id

    def _state(self) -> tuple:
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        opts = {**DEFAULTS, **entry.options}
        coord = getattr(entry, "runtime_data", None)  # absent while the entry is not loaded
        size_mb = (coord.log_size_kb or 0) / 1024 if coord else 0
        return entry, opts, size_mb

    def _update(self, change: dict):
        entry, opts, _ = self._state()
        self.hass.config_entries.async_update_entry(entry, options={**opts, **change})  # reload: prune + recheck
        return self.async_create_entry(data={})

    async def async_step_init(self, user_input=None):
        if self.hass.config_entries.async_get_entry(self.entry_id) is None:  # integration removed
            return self.async_abort(reason="entry_removed")
        _, opts, size_mb = self._state()
        # Fresh link for whoever opens the Repair, valid 1 h. HTML here, not in translations (hassfest);
        # target: else the HA frontend opens the link in-app instead of downloading.
        url = async_sign_path(self.hass, f"/api/{DOMAIN}/log/{self.entry_id}", timedelta(hours=1))
        link = f'<a href="{url}" target="_blank">⬇️ CSV</a>'
        return self.async_show_menu(
            step_id="init", menu_options=["raise", "retention"],
            description_placeholders={"size": f"{size_mb:.1f}", "limit": str(opts[CONF_LOG_MAX_SIZE]), "link": link},
        )

    async def async_step_raise(self, user_input=None):
        _, opts, size_mb = self._state()
        errors = {}
        if user_input is not None:
            new = int(user_input[CONF_LOG_MAX_SIZE])
            if new <= size_mb:  # would alert again at once
                errors[CONF_LOG_MAX_SIZE] = "too_small"
            else:
                return self._update({CONF_LOG_MAX_SIZE: new})
        # 20 MB, or double the current size once the log is past that.
        suggested = max(DEFAULT_RAISE_MB, opts[CONF_LOG_MAX_SIZE] + 1, math.ceil(size_mb * 2))
        schema = vol.Schema({vol.Required(CONF_LOG_MAX_SIZE, default=suggested): sel.NumberSelector(
            sel.NumberSelectorConfig(min=1, max=100000, step=1, unit_of_measurement="MB",
                                     mode=sel.NumberSelectorMode.BOX))})
        return self.async_show_form(
            step_id="raise", data_schema=schema, errors=errors,
            description_placeholders={"size": f"{size_mb:.1f}"},
        )

    async def async_step_retention(self, user_input=None):
        _, opts, _ = self._state()
        if user_input is not None:
            return self._update({CONF_LOG_RETENTION: int(user_input[CONF_LOG_RETENTION]),
                                 CONF_LOG_RETENTION_UNIT: user_input[CONF_LOG_RETENTION_UNIT]})
        # Kept forever so far: suggest 1 year, never a short default that would delete a lot at once.
        keep, unit = (opts[CONF_LOG_RETENTION], opts[CONF_LOG_RETENTION_UNIT]) if opts[CONF_LOG_RETENTION] else (1, "years")
        schema = vol.Schema({
            vol.Required(CONF_LOG_RETENTION, default=keep): sel.NumberSelector(
                sel.NumberSelectorConfig(min=1, max=1000, step=1, mode=sel.NumberSelectorMode.BOX)),
            vol.Required(CONF_LOG_RETENTION_UNIT, default=unit): sel.SelectSelector(
                sel.SelectSelectorConfig(options=list(RETENTION_UNITS), translation_key="retention_unit")),
        })
        return self.async_show_form(step_id="retention", data_schema=schema)
