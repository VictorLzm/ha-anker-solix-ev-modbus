"""Run: python -m pytest tests  (or plain python tests/test_anker.py) with Home Assistant installed."""
from datetime import datetime, timedelta, timezone
import sys, tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[1] / "custom_components"))
from anker_solix_ev.const import parse
from anker_solix_ev.const import DEFAULTS, LOG_HEADER, LOG_WORDS, STATUS
from anker_solix_ev.datalog import estimate, parse_times, prune, write_row
from anker_solix_ev.coordinator import AnkerCoordinator

# Captured from a real A5191 (fw 1.0.6), idle, setpoint 16 A; serial number replaced by a fake one.
INP = [7, 16693, 12601, 12544, 0, 0, 0, 0, 0, 0, 0, 16693, 12601, 12628, 17747, 21552, 12336, 12336, 12544, 0, 0, 0, 0, 12590, 12334, 13870, 13824, 0, 0, 12590, 12334, 12334, 12288, 0, 0, 0, 7400, 0, 0, 0, 32, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2300, 0, 0, 3972, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 12083, 0, 64986, 192, 0, 100, 0, 0, 1, 1]
HOLD = [0, 160, 0, 120, 60, 0]


def test_parse_real_registers():
    d = parse(INP, HOLD)
    assert d["model"] == "A5191"
    assert d["serial"] == "A5191TEST000001" and d["sw_version"].startswith("1.0")
    assert d["rated_power"] == 7400 and d["voltage_l1"] == 230.0
    assert d["current_setpoint"] == 16 and d["modbus_timeout"] == 120
    assert d["status"] == "idle" and d["cp_signal"] == "a_12v"
    assert d["temperature"] == 19.2 and d["phases"] == 1
    assert d["max_power_configured"] == 3680


def test_parse_charging_u32():
    inp = INP.copy()
    inp[20068 - 20000:20070 - 20000] = [1, 2]  # 65538 W: proves high word first
    inp[20097 - 20000] = 2
    d = parse(inp, HOLD)
    assert d["power"] == 65538 and d["status"] == "charging"


def test_session_events():
    events = []
    c = SimpleNamespace(in_session=None, peak_power=0, session_listeners=[events.append],
                        hass=SimpleNamespace(bus=SimpleNamespace(async_fire=lambda *a: None)))
    track = AnkerCoordinator._track_session
    for code, power in [(0, 0), (2, 3000), (2, 3600), (4, 0), (2, 3500), (5, 0)]:
        d = {"status_code": code, "power": power}
        track(c, d)
    assert events == ["session_start", "session_end"]
    assert d["peak_power"] == 3600


def test_parse_times():
    assert parse_times("8:00, 13:30,20:00") == [(8, 0), (13, 30), (20, 0)]
    assert parse_times("") == []
    for bad in ("25:00", "8h", "8:7"):
        try:
            parse_times(bad)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_write_rotate_and_prune():
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "x.csv"
        now = datetime.now(timezone.utc)
        old, new = (now - timedelta(days=10)).isoformat(), now.isoformat()
        write_row(p, ["timestamp", "event", "power"], [old, "scheduled", 1])
        write_row(p, ["timestamp", "event", "power"], [new, "scheduled", 2])
        prune(p, now - timedelta(days=5))
        lines = p.read_text().splitlines()
        assert lines == ["timestamp;event;power", f"{new};scheduled;2"]
        write_row(p, ["timestamp", "event", "status"], [new, "scheduled", "idle"])  # columns changed
        assert len(list(Path(tmp).glob("x_*.csv"))) == 1
        assert p.read_text().splitlines()[0] == "timestamp;event;status"


def test_estimate():
    # 3 fixed times + start/end of one charge = 5 rows a day, kept forever: alert in years.
    opts = {**DEFAULTS, "log_times": "08:00, 13:00, 20:00"}
    e = estimate(opts, None, None)
    assert e["rows"] == "5" and e["key"] == "estimate_forever_years"
    # Every 10 min for 1 week stays far below 20 MB: the alert never comes.
    opts |= {"log_every": {"minutes": 10}, "log_retention": 1, "log_retention_unit": "weeks"}
    assert estimate(opts, None, None)["key"] == "estimate_kept_never"
    assert estimate({**opts, "log_fields": []}, None, None)["key"] == "estimate_empty"
    assert estimate({**opts, "log_max_size_mb": 0}, None, None)["key"] == "estimate_kept_off"
    assert estimate(opts, None, 21 * 1024)["key"] == "estimate_kept_overdown"  # above 20 MB, shrinks with age
    assert estimate({**opts, "log_retention": 0}, None, 21 * 1024)["key"] == "estimate_forever_over"
    e = estimate({**opts, "log_retention": 0, "log_every": {"minutes": 1}}, None, None)  # ~87 KB a day
    assert e["key"] == "estimate_forever_days" and 0 < int(e["days"]) < 730


def test_log_languages_complete():
    for lang in ("en", "fr", "es"):
        assert set(LOG_WORDS[lang]) >= {"scheduled", "session_start", "session_end", *STATUS.values()}
        assert {"timestamp", "event", *DEFAULTS["log_fields"]} <= set(LOG_HEADER[lang])
    assert LOG_HEADER["fr"]["power"] == "Puissance (W)"


def test_disclaimer_history():
    from anker_solix_ev.config_flow import ACCEPTED_AT, HISTORY, TERMS, _check_limit
    out, err = _check_limit({"max_current": 20, "accept_disclaimer": False}, {"max_current": 16})
    assert err  # raising without accepting is refused
    old = {"max_current": 16, ACCEPTED_AT: "2026-12-01T00:00:00+00:00", TERMS: "2026-12-05c"}
    out, _ = _check_limit({"max_current": 20, "accept_disclaimer": True}, old)
    assert [h["max_current"] for h in out[HISTORY]] == [16, 20]  # earlier acceptance kept
    out, _ = _check_limit({"max_current": 25, "accept_disclaimer": True}, {**old, **out})
    assert [h["max_current"] for h in out[HISTORY]] == [16, 20, 25]
    out, _ = _check_limit({"max_current": 10, "accept_disclaimer": False}, {**old, **out})
    assert HISTORY not in out  # lowering without ticking: history untouched (merged options keep it)


def test_prune_keeps_unreadable_lines():
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "x.csv"
        p.write_text("Date;Event\n2000-01-01T00:00:00+00:00;old\n01/02/2026 10:00;excel\n2099-01-01T00:00:00+00:00;new\n")
        prune(p, datetime(2026, 1, 1, tzinfo=timezone.utc))
        assert p.read_text().splitlines() == ["Date;Event", "01/02/2026 10:00;excel", "2099-01-01T00:00:00+00:00;new"]


def test_readme_terms_match_disclaimer():
    """The folded copy of the terms in each README must stay identical to DISCLAIMER.md."""
    root = Path(__file__).parents[1]
    d = (root / "DISCLAIMER.md").read_text(encoding="utf-8")
    fr = d.split("## Français\n", 1)[1].split("\n---\n", 1)[0].strip()
    en = d.split("## English\n", 1)[1].strip()
    for readme, body in (("README.fr.md", fr), ("README.md", en)):
        assert body.replace("\n### ", "\n#### ") in (root / readme).read_text(encoding="utf-8"), readme


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
