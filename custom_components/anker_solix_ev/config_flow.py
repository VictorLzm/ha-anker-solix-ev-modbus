"""Setup asks only for the IP; everything else lives in the options."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from pymodbus.client import AsyncModbusTcpClient
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector as sel
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ACCEPT, CONF_LOG_EVERY, CONF_LOG_FIELDS, CONF_LOG_LANG, CONF_LOG_MAX_SIZE,
    CONF_LOG_ON_SESSION, CONF_LOG_RETENTION, CONF_LOG_RETENTION_UNIT, CONF_LOG_TIMES,
    CONF_MAX_CURRENT, CONF_SCAN_INTERVAL, DEFAULT_PORT, DEFAULTS, DOMAIN, LOG_FIELDS,
    LOG_LANGS, MAX_CURRENT, MIN_CURRENT, RETENTION_UNITS,
)
from .coordinator import read_all
from .datalog import estimate, log_language, parse_times


ACCEPTED_AT = "disclaimer_accepted_at"
TERMS = "disclaimer_version"
HISTORY = "disclaimer_history"  # every acceptance, never pruned
TERMS_VERSION = "2026-12-06b"  # keep equal to the version in DISCLAIMER.md


async def _probe(host: str, port: int) -> dict:
    client = AsyncModbusTcpClient(host, port=port, timeout=5)
    try:
        return await read_all(client)
    finally:
        client.close()


class AnkerConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            try:
                info = await _probe(user_input[CONF_HOST], user_input[CONF_PORT])
            except Exception:  # any failure here means "can't talk Modbus to that IP"
                errors["base"] = "cannot_connect"
            else:
                if not info["serial"]:
                    errors["base"] = "not_anker"
                else:
                    await self.async_set_unique_id(info["serial"])
                    self._abort_if_unique_id_configured(updates={CONF_HOST: user_input[CONF_HOST]})
                    self._data, self._info = user_input, info
                    return await self.async_step_limit()
        schema = vol.Schema({
            vol.Required(CONF_HOST): str,
            vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(vol.Coerce(int), vol.Range(1, 65535)),
        })
        return self.async_show_form(
            step_id="user", data_schema=self.add_suggested_values_to_schema(schema, user_input), errors=errors
        )

    async def async_step_limit(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The user picks the max current and must accept responsibility for it."""
        errors = {}
        if user_input is not None:
            self._opts, errors = _check_limit(user_input, old={})
            if not errors:
                return await self.async_step_logging()
        return self.async_show_form(
            step_id="limit", errors=errors,
            data_schema=self.add_suggested_values_to_schema(LIMIT_SCHEMA, user_input or {CONF_MAX_CURRENT: MIN_CURRENT}),
        )

    async def async_step_logging(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """What to log, how often and for how long; defaults are fine to just click through."""
        return _logging_step(
            self, user_input, {**DEFAULTS, CONF_LOG_LANG: log_language(self.hass, {})}, self._info, None,
            lambda log: self.async_create_entry(
                title=f"Anker SOLIX {self._info['model']}", data=self._data,
                options={**DEFAULTS, **self._opts, **log}),
        )

    @staticmethod
    def async_get_options_flow(entry) -> OptionsFlow:
        return AnkerOptionsFlow()


def _num(lo: float, hi: float, unit: str | None = None, step: float = 1) -> sel.NumberSelector:
    cfg = sel.NumberSelectorConfig(min=lo, max=hi, step=step, mode=sel.NumberSelectorMode.BOX)
    if unit:
        cfg["unit_of_measurement"] = unit
    return sel.NumberSelector(cfg)


def _pick(options: list[str], key: str, multiple: bool = False) -> sel.SelectSelector:
    mode = sel.SelectSelectorMode.LIST if multiple else sel.SelectSelectorMode.DROPDOWN  # checkboxes
    return sel.SelectSelector(sel.SelectSelectorConfig(
        options=options, translation_key=key, multiple=multiple, mode=mode))


LIMIT_SCHEMA = vol.Schema({
    vol.Required(CONF_MAX_CURRENT): _num(MIN_CURRENT, MAX_CURRENT, "A"),
    vol.Required(CONF_ACCEPT, default=False): sel.BooleanSelector(),
})

# Each box of the logging form and its fields; a value and its unit share a box.
LOG_SECTIONS = {
    "what": {
        vol.Optional(CONF_LOG_FIELDS): _pick(LOG_FIELDS, "log_fields", multiple=True),
        vol.Required(CONF_LOG_LANG): sel.SelectSelector(sel.SelectSelectorConfig(
            options=[{"value": k, "label": v} for k, v in LOG_LANGS.items()])),
    },
    "when": {
        vol.Optional(CONF_LOG_TIMES): sel.TextSelector(),
        vol.Required(CONF_LOG_ON_SESSION): sel.BooleanSelector(),
        vol.Required(CONF_LOG_EVERY): sel.DurationSelector(sel.DurationSelectorConfig(enable_day=True)),
    },
    "keep": {
        vol.Required(CONF_LOG_RETENTION): _num(0, 1000),
        vol.Required(CONF_LOG_RETENTION_UNIT): _pick(list(RETENTION_UNITS), "retention_unit"),
    },
    "alert": {vol.Required(CONF_LOG_MAX_SIZE): _num(0, 10000, "MB")},
}
LOGGING_SCHEMA = vol.Schema({
    vol.Required(name): section(vol.Schema(fields), {"collapsed": False}) for name, fields in LOG_SECTIONS.items()
})


def _nest(opts: dict) -> dict:
    """Flat options -> {box: {field: value}} for the form."""
    return {name: {str(k): opts[str(k)] for k in fields if str(k) in opts} for name, fields in LOG_SECTIONS.items()}

LOG_KEYS = [str(k) for fields in LOG_SECTIONS.values() for k in fields]


def _same(a: dict, b: dict | None) -> bool:
    """Same log settings? Durations compared as time spans (the UI may add seconds: 0)."""
    def norm(o: dict) -> dict:
        return {k: timedelta(**o[k]) if k == CONF_LOG_EVERY else o.get(k) for k in LOG_KEYS}
    return b is not None and norm(a) == norm(b)


def _logging_step(flow, user_input, saved: dict, data, size_kb, save) -> ConfigFlowResult:
    """One screen. The estimate box at the bottom always describes what Submit will save:
    a form can't recompute while typing, so a changed form is shown again with its new estimate
    and the next Submit saves it."""
    errors, opts = {}, getattr(flow, "_shown", None) or saved
    if user_input is not None:
        log, errors = _check_logging(user_input)
        if not errors:
            if _same(log, getattr(flow, "_shown", None) or saved):
                return save(log)
            opts, errors = {**saved, **log}, {"base": "estimate_updated"}
    flow._shown = opts
    # The box's text depends on the situation (kept or forever, alert soon/never/passed): one key each.
    info = estimate(opts, data, size_kb)
    schema = LOGGING_SCHEMA.extend({vol.Optional(info.pop("key")): section(vol.Schema({}), {"collapsed": False})})
    return flow.async_show_form(
        step_id="logging", errors=errors,
        data_schema=flow.add_suggested_values_to_schema(schema, user_input or _nest(opts)),
        description_placeholders=info,
    )


ADVANCED_SCHEMA = vol.Schema({vol.Required(CONF_SCAN_INTERVAL): _num(2, 60, "s")})


def _check_limit(user_input: dict, old: dict) -> tuple[dict, dict]:
    """Raising the limit needs a fresh acceptance; lowering it is always allowed."""
    limit = int(user_input[CONF_MAX_CURRENT])
    accepted = user_input.get(CONF_ACCEPT, False)
    if limit > old.get(CONF_MAX_CURRENT, 0) and not accepted:
        return {}, {CONF_ACCEPT: "disclaimer_required"}
    out = {CONF_MAX_CURRENT: limit}
    if accepted:  # proof of acceptance, kept in the config entry: the last one, plus every one in HISTORY
        now = dt_util.utcnow().isoformat()
        history = list(old.get(HISTORY, []))
        if not history and old.get(ACCEPTED_AT):  # entries made before the history existed
            history.append({"at": old[ACCEPTED_AT], "version": old.get(TERMS), "max_current": old.get(CONF_MAX_CURRENT)})
        history.append({"at": now, "version": TERMS_VERSION, "max_current": limit})
        out |= {ACCEPTED_AT: now, TERMS: TERMS_VERSION, HISTORY: history}
    return out, {}


def _check_logging(user_input: dict) -> tuple[dict, dict]:
    out = {CONF_LOG_FIELDS: [], CONF_LOG_TIMES: ""}
    for name in LOG_SECTIONS:  # boxes -> flat options
        out.update(user_input.get(name, {}))
    try:
        parse_times(out[CONF_LOG_TIMES])
    except ValueError:
        return {}, {"base": "invalid_times"}
    every = timedelta(**out[CONF_LOG_EVERY])
    if timedelta(0) < every < timedelta(minutes=1):
        return {}, {"base": "interval_too_short"}
    for k in (CONF_LOG_RETENTION, CONF_LOG_MAX_SIZE):
        out[k] = int(out[k])
    return out, {}


class AnkerOptionsFlow(OptionsFlow):
    """A menu, so each group of settings is easy to find."""

    async def async_step_init(self, user_input=None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="init", menu_options=["limit", "logging", "advanced"])

    def _save(self, update: dict) -> ConfigFlowResult:
        return self.async_create_entry(data={**DEFAULTS, **self.config_entry.options, **update})

    def _form(self, step_id: str, schema: vol.Schema, user_input, errors) -> ConfigFlowResult:
        current = {**DEFAULTS, CONF_LOG_LANG: log_language(self.hass, self.config_entry.options),
                   **self.config_entry.options}
        current |= _nest(current) | (user_input or {})  # boxed forms read the nested copy
        current.pop(CONF_ACCEPT, None)  # the box is ticked again on purpose each time
        return self.async_show_form(
            step_id=step_id, errors=errors, data_schema=self.add_suggested_values_to_schema(schema, current))

    async def async_step_limit(self, user_input=None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            update, errors = _check_limit(user_input, old=self.config_entry.options)
            if not errors:
                return self._save(update)
        return self._form("limit", LIMIT_SCHEMA, user_input, errors)

    async def async_step_logging(self, user_input=None) -> ConfigFlowResult:
        coord, opts = self.config_entry.runtime_data, self.config_entry.options
        saved = {**DEFAULTS, CONF_LOG_LANG: log_language(self.hass, opts), **opts}
        return _logging_step(self, user_input, saved, coord.data, coord.log_size_kb, self._save)

    async def async_step_advanced(self, user_input=None) -> ConfigFlowResult:
        if user_input is not None:
            return self._save({CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])})
        return self._form("advanced", ADVANCED_SCHEMA, None, {})
