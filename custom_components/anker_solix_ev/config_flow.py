"""Setup asks only for the IP; everything else lives in the options."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from pymodbus.client import AsyncModbusTcpClient
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant import data_entry_flow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector as sel
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ACCEPT, CONF_APP_LIMIT, CONF_LOG_EVERY, CONF_LOG_FIELDS, CONF_LOG_LANG, CONF_LOG_MAX_SIZE,
    CONF_LOG_ON_SESSION, CONF_LOG_RETENTION, CONF_LOG_RETENTION_UNIT, CONF_LOG_TIMES,
    CONF_MAX_CURRENT, CONF_NOTIFY_DETAILS, CONF_NOTIFY_DEVICES, CONF_NOTIFY_EVENTS, CONF_SCAN_INTERVAL,
    DEFAULT_PORT, DEFAULTS, DOMAIN, LOG_FIELDS,
    APP_FACTORY_CURRENT, LOG_LANGS, MAX_CURRENT, MIN_CURRENT, NOTIFY_EVENTS, RETENTION_UNITS, SUGGESTED_CURRENT,
)
from .coordinator import read_all
from .datalog import estimate, log_language, parse_times


ACCEPTED_AT = "disclaimer_accepted_at"
TERMS = "disclaimer_version"
HISTORY = "disclaimer_history"  # every acceptance, never pruned
APP_HISTORY = "app_limit_history"  # every app limit the user declared, never pruned
TERMS_VERSION = "2026-12-06c"  # keep equal to the version in DISCLAIMER.md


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
            user_input = {**user_input, CONF_HOST: user_input[CONF_HOST].strip()}  # pasted with a space
            try:
                info = await _probe(user_input[CONF_HOST], user_input[CONF_PORT])
            except Exception:  # any failure here means "can't talk Modbus to that IP"
                errors["base"] = "cannot_connect"
            else:
                if not info["serial"]:
                    errors["base"] = "not_anker"
                else:
                    entry = await self.async_set_unique_id(info["serial"])
                    # A loaded entry already reloads through its update listener; one waiting for a retry has none.
                    self._abort_if_unique_id_configured(
                        updates=user_input, reload_on_update=not (entry and entry.update_listeners))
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
            data_schema=self.add_suggested_values_to_schema(LIMIT_SCHEMA, user_input or {CONF_MAX_CURRENT: SUGGESTED_CURRENT, CONF_APP_LIMIT: APP_FACTORY_CURRENT}),
        )

    async def async_step_logging(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """What to log, how often and for how long; defaults are fine to just click through."""
        return _logging_step(
            self, user_input, {**DEFAULTS, CONF_LOG_LANG: log_language(self.hass, {})},
            self._logging_done,
        )

    def _logging_done(self, log: dict) -> ConfigFlowResult:
        self._opts |= log
        return self.async_show_form(
            step_id="notifications", data_schema=self.add_suggested_values_to_schema(NOTIFY_SCHEMA, DEFAULTS))

    async def async_step_notifications(self, user_input: dict[str, Any]) -> ConfigFlowResult:
        """Which phones to alert; none by default, so it can just be clicked through."""
        return self.async_create_entry(
            title=f"Anker SOLIX {self._info['model']}", data=self._data,
            options={**DEFAULTS, **self._opts, **_notify_options(user_input)})

    @staticmethod
    async def async_setup_preview(hass: HomeAssistant) -> None:
        await _setup_preview(hass)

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
    vol.Required(CONF_APP_LIMIT): _num(MIN_CURRENT, MAX_CURRENT, "A"),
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

def _logging_step(flow, user_input, saved: dict, save) -> ConfigFlowResult:
    """One screen; the size estimate below it follows every change live (see _ws_preview)."""
    errors = {}
    if user_input is not None:
        log, errors = _check_logging(user_input)
        if not errors:
            return save(log)
    return flow.async_show_form(
        step_id="logging", errors=errors, preview=DOMAIN,
        data_schema=flow.add_suggested_values_to_schema(LOGGING_SCHEMA, user_input or _nest(saved)),
    )


async def _user_language(hass: HomeAssistant, user_id: str) -> str:
    """The profile language when HA has stored it, else the server's (a browser-chosen language is not sent here)."""
    try:  # internal to HA: if it ever moves, only the preview's language is lost, not the settings forms
        from homeassistant.components.frontend.storage import async_user_store
        return (await async_user_store(hass, user_id)).data["language"]["language"] or hass.config.language
    except (ImportError, AttributeError, KeyError, TypeError):
        return hass.config.language


async def _setup_preview(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, _ws_preview)


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/start_preview",
    vol.Required("flow_id"): str,
    vol.Required("flow_type"): vol.Any("config_flow", "options_flow"),
    vol.Required("user_input"): dict,
})
@websocket_api.require_admin  # same as the settings forms it previews
@websocket_api.async_response
async def _ws_preview(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """The frontend calls this as the log form is edited; the answer is shown as a row under the form."""
    category, saved, data, size_kb = "config", {**DEFAULTS}, None, None
    if msg["flow_type"] == "options_flow":
        category = "options"
        try:
            flow = hass.config_entries.options.async_get(msg["flow_id"])
        except data_entry_flow.UnknownFlow:  # form closed meanwhile
            connection.send_error(msg["id"], "flow_not_found", "Flow not found")
            return
        entry = hass.config_entries.async_get_entry(flow["handler"])
        saved = {**DEFAULTS, **entry.options}
        if coord := getattr(entry, "runtime_data", None):
            data, size_kb = coord.data, coord.log_size_kb
    nested = _nest(saved)  # fields the form has not sent yet keep their saved value
    form = {name: {**nested.get(name, {}), **msg["user_input"].get(name, {})} for name in LOG_SECTIONS}
    lang = await _user_language(hass, connection.user.id)
    t = await async_get_translations(hass, lang, category, {DOMAIN})
    base = f"component.{DOMAIN}.{category}"
    connection.send_result(msg["id"])
    try:
        log, errors = _check_logging(form)
    except (KeyError, TypeError, ValueError):
        log, errors = {}, {"base": "invalid_times"}
    if errors:
        event = {"error": t.get(f"{base}.error.{errors['base']}", errors["base"])}
    else:
        info = estimate({**saved, **log}, data, size_kb)
        key = info.pop("key")
        # The sentence as the row's name (the wide column), the size as its state.
        attrs = {"friendly_name": t[f"{base}.step.logging.sections.{key}.description"].format(**info),
                 "icon": "mdi:file-chart-outline"}
        if key == "estimate_empty":
            state = "—"
        elif "kept" in key:
            state, attrs["unit_of_measurement"] = info["full"], "MB"
        else:
            state, attrs["unit_of_measurement"] = info["year"], "MB/an" if lang.startswith("fr") else "MB/yr"
        event = {"state": state, "attributes": attrs}
    connection.send_message(websocket_api.event_message(msg["id"], event))


NOTIFY_SCHEMA = vol.Schema({
    vol.Optional(CONF_NOTIFY_DEVICES): sel.EntitySelector(sel.EntitySelectorConfig(
        filter=sel.EntityFilterSelectorConfig(domain="notify", integration="mobile_app"), multiple=True)),
    vol.Optional(CONF_NOTIFY_EVENTS): _pick(NOTIFY_EVENTS, "notify_events", multiple=True),
    vol.Required(CONF_NOTIFY_DETAILS): sel.BooleanSelector(),
})


def _notify_options(user_input: dict) -> dict:
    """A list that was emptied is missing from the form's answer: it must not keep its old value."""
    return {CONF_NOTIFY_DEVICES: [], CONF_NOTIFY_EVENTS: [], **user_input}


ADVANCED_SCHEMA = vol.Schema({vol.Required(CONF_SCAN_INTERVAL): _num(2, 60, "s")})


def _check_limit(user_input: dict, old: dict) -> tuple[dict, dict]:
    """Raising the limit needs a fresh acceptance; lowering it is always allowed."""
    limit = int(user_input[CONF_MAX_CURRENT])
    accepted = user_input.get(CONF_ACCEPT, False)
    app = int(user_input[CONF_APP_LIMIT])
    if app > limit:  # the app limit applies whenever HA is away: it must never be the higher one
        return {}, {CONF_APP_LIMIT: "app_above_limit"}
    if limit > old.get(CONF_MAX_CURRENT, 0) and not accepted:
        return {}, {CONF_ACCEPT: "disclaimer_required"}
    now = dt_util.utcnow().isoformat()
    out = {CONF_MAX_CURRENT: limit, CONF_APP_LIMIT: app}
    if app != old.get(CONF_APP_LIMIT):  # the user's statement, dated: the limit that applies when HA is away
        out[APP_HISTORY] = [*old.get(APP_HISTORY, []), {"at": now, "app_limit": app}]
    if accepted:  # proof of acceptance, kept in the config entry: the last one, plus every one in HISTORY
        history = list(old.get(HISTORY, []))
        if not history and old.get(ACCEPTED_AT):  # entries made before the history existed
            history.append({"at": old[ACCEPTED_AT], "version": old.get(TERMS), "max_current": old.get(CONF_MAX_CURRENT)})
        history.append({"at": now, "version": TERMS_VERSION, "max_current": limit, "app_limit": app})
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

    @staticmethod
    async def async_setup_preview(hass: HomeAssistant) -> None:
        await _setup_preview(hass)

    async def async_step_init(self, user_input=None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="init", menu_options=["limit", "logging", "notifications", "advanced"])

    def _save(self, update: dict) -> ConfigFlowResult:
        return self.async_create_entry(data={**DEFAULTS, **self.config_entry.options, **update})

    def _form(self, step_id: str, schema: vol.Schema, user_input, errors) -> ConfigFlowResult:
        # Suggestion only (never saved unless submitted): entries made before the app limit field had none.
        current = {**DEFAULTS, CONF_APP_LIMIT: APP_FACTORY_CURRENT, CONF_LOG_LANG: log_language(self.hass, self.config_entry.options),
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
        opts = self.config_entry.options  # works while the charger is offline: no runtime data needed
        saved = {**DEFAULTS, CONF_LOG_LANG: log_language(self.hass, opts), **opts}
        return _logging_step(self, user_input, saved, self._save)

    async def async_step_notifications(self, user_input=None) -> ConfigFlowResult:
        if user_input is not None:
            return self._save(_notify_options(user_input))
        return self._form("notifications", NOTIFY_SCHEMA, None, {})

    async def async_step_advanced(self, user_input=None) -> ConfigFlowResult:
        if user_input is not None:
            return self._save({CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])})
        return self._form("advanced", ADVANCED_SCHEMA, None, {})
