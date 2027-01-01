"""Constants and register decoding for the Anker SOLIX V1 Smart EV Charger (A5191).

Register map: Anker "V1 Smart EV Charger Modbus Protocol" V1.0.0, with the gains
corrected from real hardware (current x10, temperatures x10, 21001 in 0.1 A).
"""
from __future__ import annotations

DOMAIN = "anker_solix_ev"
DEFAULT_PORT = 502
DEVICE_ID = 1

INPUT_START, INPUT_COUNT = 20000, 101  # FC4 only
HOLD_START, HOLD_COUNT = 21000, 6  # FC3 / FC6 only
REG_COMMAND = 21000  # 1 = start, 2 = stop
REG_MAX_CURRENT = 21001  # 0.1 A
MIN_CURRENT, MAX_CURRENT = 6, 32
SUGGESTED_CURRENT = 16  # first value offered at setup: a common dedicated EV circuit (3.7 kW single-phase)
APP_FACTORY_CURRENT = 32  # the Anker app's factory setting: the likeliest value when the user never changed it
NOMINAL_VOLTAGE = 230  # for the indicative 'configured max power' sensor


def max_power(amps: float, phases: int) -> int:
    """Indicative power in W for a current limit: the one rule for every 'max power' value."""
    return round(amps * NOMINAL_VOLTAGE * phases)

# Options
CONF_SCAN_INTERVAL = "scan_interval"
CONF_MAX_CURRENT = "max_current"  # A, chosen by the user
CONF_APP_LIMIT = "app_limit"  # A, what the user says is set in the Anker app (the fallback)
CONF_ACCEPT = "accept_disclaimer"
CONF_LOG_FIELDS = "log_fields"
CONF_LOG_EVERY = "log_every"  # HA duration dict, e.g. {"hours": 4}; all zero = off
CONF_LOG_TIMES = "log_times"
CONF_LOG_ON_SESSION = "log_on_session"
CONF_LOG_RETENTION = "log_retention"
CONF_LOG_RETENTION_UNIT = "log_retention_unit"
CONF_LOG_MAX_SIZE = "log_max_size_mb"
CONF_LOG_LANG = "log_language"  # unset = Home Assistant's language
CONF_NOTIFY_DEVICES = "notify_devices"  # notify entities of the phones; none = no notification
CONF_NOTIFY_EVENTS = "notify_events"
CONF_NOTIFY_DETAILS = "notify_details"  # may name the charger, its area and its IP
NOTIFY_EVENTS = ["session_end", "error", "wrong_charger"]

DEFAULTS = {
    CONF_SCAN_INTERVAL: 10,
    CONF_LOG_FIELDS: ["status", "power", "max_power_configured", "peak_power", "session_energy"],
    CONF_LOG_EVERY: {"days": 0, "hours": 0, "minutes": 0},
    CONF_LOG_TIMES: "",
    CONF_LOG_ON_SESSION: True,
    CONF_LOG_RETENTION: 0,
    CONF_LOG_RETENTION_UNIT: "days",
    CONF_LOG_MAX_SIZE: 20,
    CONF_NOTIFY_DEVICES: [],
    CONF_NOTIFY_EVENTS: NOTIFY_EVENTS,
    CONF_NOTIFY_DETAILS: False,
}
RETENTION_UNITS = {"days": 1, "weeks": 7, "years": 365}  # days

STATUS = {
    0: "idle", 1: "preparing", 2: "charging", 3: "charger_paused", 4: "vehicle_paused",
    5: "charging_completed", 6: "reserving", 7: "disabled", 8: "error",
}
SESSION_CODES = {2, 3, 4}  # car plugged and a session in progress (incl. pauses)
CP_SIGNAL = {
    0: "a_12v", 3: "b1_9v", 4: "b2_9v", 5: "c1_6v", 6: "c2_6v", 7: "error",
    8: "d1_3v", 9: "d2_3v", 10: "e_0v", 11: "f_minus_12v",
}

# Values the logger can write (keys of the dict returned by parse()).
LOG_FIELDS = [
    "status", "power", "power_l1", "power_l2", "power_l3", "current_l1", "current_l2",
    "current_l3", "voltage_l1", "voltage_l2", "voltage_l3", "current_setpoint",
    "max_power_configured", "peak_power", "session_energy", "session_duration", "temperature",
]


def _text(regs: list[int]) -> str:
    raw = b"".join(r.to_bytes(2, "big") for r in regs)
    return raw.split(b"\0")[0].decode("ascii", "ignore").strip()


def parse(inp: list[int], hold: list[int]) -> dict:
    """Decode the two register blocks into named values."""
    def r(a: int) -> int:
        return inp[a - INPUT_START]

    def u32(a: int) -> int:
        return (r(a) << 16) | r(a + 1)  # big-endian, high word first

    def i16(v: int) -> int:
        return v - 0x10000 if v & 0x8000 else v

    phases = 3 if r(20087) == 3 else 1
    setpoint = hold[REG_MAX_CURRENT - HOLD_START] / 10
    voltage = r(20053) / 10
    code = r(20097)
    return {
        "model": _text(inp[1:11]),
        "serial": _text(inp[11:23]),
        "sw_version": _text(inp[23:29]),
        "hw_version": _text(inp[29:35]),
        "rated_power": u32(20035),
        "voltage_l1": voltage,
        "voltage_l2": r(20054) / 10,
        "voltage_l3": r(20055) / 10,
        "current_l1": r(20059) / 10,
        "current_l2": r(20060) / 10,
        "current_l3": r(20061) / 10,
        "power_l1": u32(20062),
        "power_l2": u32(20064),
        "power_l3": u32(20066),
        "power": u32(20068),
        "session_duration": u32(20082),
        "session_energy": u32(20084) / 1000,  # Wh -> kWh
        "phases": phases,
        "cp_signal": CP_SIGNAL.get(r(20092)),
        "temperature": i16(r(20094)) / 10,
        "status_code": code,
        "status": STATUS.get(code),
        "current_setpoint": setpoint,
        "modbus_timeout": hold[3],
        "max_power_configured": max_power(setpoint, phases),
    }



# CSV text per language: column header (with unit), event names, statuses.
LOG_LANGS = {"en": "English", "fr": "Français", "es": "Español"}
_UNITS = {
    "power": "W", "power_l1": "W", "power_l2": "W", "power_l3": "W", "current_l1": "A", "current_l2": "A",
    "current_l3": "A", "voltage_l1": "V", "voltage_l2": "V", "voltage_l3": "V", "current_setpoint": "A",
    "max_power_configured": "W", "peak_power": "W", "session_energy": "kWh", "session_duration": "s",
    "temperature": "°C",
}
_COLUMNS = {
    "en": ["Date", "Event", "Status", "Power", "Power L1", "Power L2", "Power L3", "Current L1", "Current L2",
           "Current L3", "Voltage L1", "Voltage L2", "Voltage L3", "Max charging current",
           "Configured max power", "Peak power (session)", "Session energy", "Session duration",
           "Relay temperature"],
    "fr": ["Date", "Événement", "Statut", "Puissance", "Puissance L1", "Puissance L2", "Puissance L3",
           "Intensité L1", "Intensité L2", "Intensité L3", "Tension L1", "Tension L2", "Tension L3",
           "Intensité max de charge", "Puissance max configurée", "Puissance max atteinte (session)",
           "Énergie de la session", "Durée de la session", "Température relais"],
    "es": ["Fecha", "Evento", "Estado", "Potencia", "Potencia L1", "Potencia L2", "Potencia L3",
           "Corriente L1", "Corriente L2", "Corriente L3", "Tensión L1", "Tensión L2", "Tensión L3",
           "Corriente máx. de carga", "Potencia máx. configurada", "Potencia máx. alcanzada (sesión)",
           "Energía de la sesión", "Duración de la sesión", "Temperatura del relé"],
}
_WORDS = {  # events, then statuses in STATUS order
    "en": ["scheduled", "charge start", "charge end", "idle", "preparing", "charging", "paused by charger",
           "paused by vehicle", "charge completed", "reserved", "disabled", "error"],
    "fr": ["planifié", "début de charge", "fin de charge", "inactive", "préparation", "en charge",
           "pause (borne)", "pause (véhicule)", "charge terminée", "réservée", "désactivée", "erreur"],
    "es": ["programado", "inicio de carga", "fin de carga", "inactivo", "preparando", "cargando",
           "pausa (cargador)", "pausa (vehículo)", "carga completada", "reservado", "desactivado", "error"],
}
LOG_HEADER = {
    lang: {k: f"{c} ({_UNITS[k]})" if k in _UNITS else c
           for k, c in zip(["timestamp", "event", *LOG_FIELDS], cols, strict=True)}
    for lang, cols in _COLUMNS.items()
}
LOG_WORDS = {
    lang: dict(zip(["scheduled", "session_start", "session_end", *STATUS.values()], words, strict=True))
    for lang, words in _WORDS.items()
}
