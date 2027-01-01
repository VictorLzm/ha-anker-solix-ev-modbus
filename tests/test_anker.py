"""Run: python -m pytest tests  (or plain python tests/test_anker.py) with Home Assistant installed."""
from datetime import datetime, timedelta, timezone
import logging, sys, tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[1] / "custom_components"))
from fake_charger import HOLD, INP, FakeCharger
from anker_solix_ev.const import parse
from anker_solix_ev.const import DEFAULTS, LOG_HEADER, LOG_WORDS, STATUS
from anker_solix_ev.datalog import estimate, parse_times, prune, write_row
from anker_solix_ev.coordinator import AnkerCoordinator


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
    c = SimpleNamespace(in_session=None, peak_power=0, session_listeners=[events.append], _session={},
                        hass=SimpleNamespace(bus=SimpleNamespace(async_fire=lambda *a: None)))
    track = AnkerCoordinator._track_session
    for code, power, kwh in [(0, 0, 9), (2, 3000, 0), (2, 3600, 3), (4, 0, 3), (2, 3500, 5.2), (5, 0, 0)]:
        d = {"status_code": code, "power": power, "session_energy": kwh, "session_duration": kwh * 1000}
        track(c, d)
    assert events == ["session_start", "session_end"]
    assert d["peak_power"] == 3600
    assert d["session_energy"] == 5.2 and d["session_duration"] == 5200  # the charger was already back to 0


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
        assert p.read_bytes().count(b"\xef\xbb\xbf") == 1  # Excel's UTF-8 mark: once, at the start, kept by prune
        lines = p.read_text(encoding="utf-8-sig").splitlines()
        assert lines == ["timestamp;event;power", f"{new};scheduled;2"]
        write_row(p, ["timestamp", "event", "status"], [new, "scheduled", "idle"])  # columns changed
        assert len(list(Path(tmp).glob("x_*.csv"))) == 1
        assert p.read_text(encoding="utf-8-sig").splitlines()[0] == "timestamp;event;status"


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


def test_repair_changes_only_the_log():
    """The large-log Repair must never touch the user's current limit or the acceptance history."""
    import asyncio
    from homeassistant.data_entry_flow import AbortFlow
    from anker_solix_ev.repairs import LogSizeFlow
    kept = {"max_current": 16, "app_limit": 10, "disclaimer_history": [{"max_current": 16}]}
    entry = SimpleNamespace(options={**DEFAULTS, **kept}, runtime_data=SimpleNamespace(log_size_kb=25 * 1024))
    entries = SimpleNamespace(async_get_entry=lambda entry_id: entry,
                              async_update_entry=lambda e, options: setattr(e, "options", options))
    flow = LogSizeFlow("e1")
    flow.hass, flow.handler, flow.context = SimpleNamespace(config_entries=entries), "anker_solix_ev", {}

    before = dict(entry.options)
    res = asyncio.run(flow.async_step_raise({"log_max_size_mb": 25}))  # not above the 25 MB log: refused
    assert res["errors"] == {"log_max_size_mb": "too_small"} and entry.options == before
    res = asyncio.run(flow.async_step_raise({"log_max_size_mb": 50.0}))
    assert res["type"] == "create_entry" and entry.options == {**before, "log_max_size_mb": 50}
    res = asyncio.run(flow.async_step_retention({"log_retention": 6.0, "log_retention_unit": "weeks"}))
    assert res["type"] == "create_entry"
    assert entry.options == {**before, "log_max_size_mb": 50, "log_retention": 6, "log_retention_unit": "weeks"}

    entries.async_get_entry = lambda entry_id: None  # integration removed meanwhile
    for step in (flow.async_step_init, flow.async_step_raise, flow.async_step_retention):
        try:
            asyncio.run(step())
        except AbortFlow as err:
            assert err.reason == "entry_removed"
        else:
            raise AssertionError("not aborted")


def test_log_languages_complete():
    for lang in ("en", "fr", "es"):
        assert set(LOG_WORDS[lang]) >= {"scheduled", "session_start", "session_end", *STATUS.values()}
        assert {"timestamp", "event", *DEFAULTS["log_fields"]} <= set(LOG_HEADER[lang])
    assert LOG_HEADER["fr"]["power"] == "Puissance (W)"


def test_disclaimer_history():
    from anker_solix_ev.config_flow import ACCEPTED_AT, APP_HISTORY, HISTORY, TERMS, _check_limit
    ui = lambda amps, accept, app=16: {"max_current": amps, "accept_disclaimer": accept, "app_limit": app}
    out, err = _check_limit(ui(20, False), {"max_current": 16})
    assert err  # raising without accepting is refused
    assert _check_limit(ui(16, True, app=32), {})[1] == {"app_limit": "app_above_limit"}  # app above HA's limit
    old = {"max_current": 16, ACCEPTED_AT: "2026-12-01T00:00:00+00:00", TERMS: "2026-12-05c"}
    out, _ = _check_limit(ui(20, True), old)
    assert [h["max_current"] for h in out[HISTORY]] == [16, 20]  # earlier acceptance kept
    assert out[HISTORY][-1]["app_limit"] == 16 and [h["app_limit"] for h in out[APP_HISTORY]] == [16]
    saved = {**old, **out}  # options are merged on save, like the options flow does
    out, _ = _check_limit(ui(25, True), saved)
    assert [h["max_current"] for h in out[HISTORY]] == [16, 20, 25]
    assert APP_HISTORY not in out  # same app limit: nothing new to record
    saved |= out
    out, _ = _check_limit(ui(10, False, app=10), saved)
    assert HISTORY not in out  # lowering without ticking: history untouched (merged options keep it)
    assert [h["app_limit"] for h in out[APP_HISTORY]] == [16, 10]  # a new app limit is recorded, dated


def test_prune_keeps_unreadable_lines():
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "x.csv"
        p.write_text("Date;Event\n2000-01-01T00:00:00+00:00;old\n01/02/2026 10:00;excel\n2099-01-01T00:00:00+00:00;new\n")
        prune(p, datetime(2026, 1, 1, tzinfo=timezone.utc))
        assert p.read_text().splitlines() == ["Date;Event", "01/02/2026 10:00;excel", "2099-01-01T00:00:00+00:00;new"]
        # Re-saved by Excel in the Windows encoding, with a date that lost its time zone.
        kept = "Date;Événement\n2000-01-01 10:00:00;début\n".encode("cp1252")
        p.write_bytes(kept + b"2000-01-01T00:00:00+00:00;old\n")
        prune(p, datetime(2026, 1, 1, tzinfo=timezone.utc))
        assert p.read_bytes() == kept  # only the old row goes, the other bytes are untouched
        write_row(p, ["Date", "Événement"], ["2099-01-01T00:00:00+00:00", "new"])  # damaged header: file set aside
        assert p.read_text(encoding="utf-8-sig").splitlines() == ["Date;Événement", "2099-01-01T00:00:00+00:00;new"]
        assert [f.read_bytes() for f in Path(tmp).glob("x_*.csv")] == [kept]


def test_readme_terms_match_disclaimer():
    """The folded copy of the terms in each README must stay identical to DISCLAIMER.md."""
    root = Path(__file__).parents[1]
    d = (root / "DISCLAIMER.md").read_text(encoding="utf-8")
    fr = d.split("## Français\n", 1)[1].split("\n---\n", 1)[0].strip()
    en = d.split("## English\n", 1)[1].strip()
    for readme, body in (("README.fr.md", fr), ("README.md", en)):
        assert body.replace("\n### ", "\n#### ") in (root / readme).read_text(encoding="utf-8"), readme


def test_limit_written_back():
    """The charger above the user's limit (e.g. back to 32 A after a Modbus timeout) gets the limit again."""
    import asyncio
    from anker_solix_ev import coordinator as co
    writes = []

    async def fake_read(_client):
        return {"serial": "S1", "current_setpoint": 32, "phases": 1, "status_code": 0, "power": 0}

    async def fake_read_ok(_client):
        return {"serial": "S1", "current_setpoint": 16, "phases": 1, "status_code": 0, "power": 0}

    async def fake_write(address, value):
        writes.append((address, value))

    c = SimpleNamespace(_lock=asyncio.Lock(), client=None, opts={"max_current": 16}, async_write=fake_write,
                        _track_session=lambda d: None, log_size_kb=None, _writeback_failed=False,
                        hass=SimpleNamespace(data={}), config_entry=SimpleNamespace(unique_id="S1", entry_id="e1"))
    real, co.read_all = co.read_all, fake_read
    try:
        data = asyncio.run(co.AnkerCoordinator._async_update_data(c))
    finally:
        co.read_all = real
    assert writes == [(co.REG_MAX_CURRENT, 160)]
    assert data["current_setpoint"] == 16 and data["max_power_configured"] == 3680

    async def failing_write(address, value):
        raise co.ChargerError("refused")

    c.async_write = failing_write  # a failed write-back keeps the fresh readings instead of going offline
    logs = []
    handler = logging.Handler(logging.WARNING)
    handler.emit = logs.append
    co._LOGGER.addHandler(handler)
    co.read_all = fake_read
    try:
        data = asyncio.run(co.AnkerCoordinator._async_update_data(c))
        assert len(logs) == 2  # one warning, one error
        asyncio.run(co.AnkerCoordinator._async_update_data(c))
        assert len(logs) == 2  # still refused: nothing more
        co.read_all = fake_read_ok  # back under the limit by itself, then above it again
        asyncio.run(co.AnkerCoordinator._async_update_data(c))
        co.read_all = fake_read
        asyncio.run(co.AnkerCoordinator._async_update_data(c))
        assert len(logs) == 4  # a new problem: reported again
    finally:
        co.read_all = real
        co._LOGGER.removeHandler(handler)
    assert data["current_setpoint"] == 32 and data["power"] == 0
    assert c._writeback_failed  # the next failures log at debug level only


def test_other_charger_is_never_written_to():
    """Two chargers, and the router swaps their IPs: the other one must not get this entry's limit."""
    import asyncio, json
    from anker_solix_ev import coordinator as co
    writes, closed, notes = [], [], []

    async def other_charger(_client):
        return {"serial": "S2", "current_setpoint": 32, "phases": 1, "status_code": 0, "power": 0}

    async def fake_write(address, value):
        writes.append((address, value))

    c = SimpleNamespace(_lock=asyncio.Lock(), client=SimpleNamespace(close=lambda: closed.append(True)),
                        opts={"max_current": 16}, async_write=fake_write,
                        hass=SimpleNamespace(data={}, config=SimpleNamespace(language="en")),
                        config_entry=SimpleNamespace(unique_id="S1", entry_id="e1", title="Anker", data={"host": "192.0.2.1"}))

    async def texts(*_args):
        return {"component.anker_solix_ev.exceptions.wrong_charger.message": "another charger"}

    real = co.read_all, co.async_get_translations, co.persistent_notification
    pushed = []

    async def fake_push(hass, entry, event):
        pushed.append(event)

    real_push, co.push = co.push, fake_push
    co.read_all, co.async_get_translations = other_charger, texts
    co.persistent_notification = SimpleNamespace(
        async_create=lambda hass, message, title, notification_id: notes.append(message),
        async_dismiss=lambda hass, notification_id: notes.append("dismissed"))
    try:
        for _ in range(2):
            try:
                asyncio.run(co.AnkerCoordinator._async_update_data(c))
            except co.UpdateFailed as err:
                assert err.translation_key == "wrong_charger"
            else:
                raise AssertionError("another charger was accepted")
        assert notes == ["another charger"]  # once, not at every reading
        for _ in range(2):  # the right charger is back (or the entry is removed)
            asyncio.run(co.notify_once(c.hass, c.config_entry, "wrong_charger", False))
        assert notes == ["another charger", "dismissed"]

        async def blank_serial(_client):
            return {**await other_charger(_client), "serial": ""}

        co.read_all = blank_serial  # a charger that is still starting: unreachable, but no false alarm
        try:
            asyncio.run(co.AnkerCoordinator._async_update_data(c))
        except co.UpdateFailed as err:
            assert err.translation_key is None
        else:
            raise AssertionError("a reading without a serial number was accepted")
        assert notes == ["another charger", "dismissed"]
    finally:
        co.read_all, co.async_get_translations, co.persistent_notification = real
        co.push = real_push
    assert pushed == ["wrong_charger"]
    assert writes == [] and closed == [True] * 3  # its Modbus slot is freed too
    for lang in ("en", "fr"):
        texts = json.loads((Path(co.__file__).parent / "translations" / f"{lang}.json").read_text(encoding="utf-8"))
        assert texts["exceptions"]["wrong_charger"]["message"]


def test_no_log_row_when_offline():
    """After a failed read the coordinator still holds the last values: they must not be logged as current."""
    from anker_solix_ev.datalog import DataLogger
    tasks = []
    lg = SimpleNamespace(coord=SimpleNamespace(data={"power": 1000}, last_update_success=False),
                         hass=SimpleNamespace(async_create_task=tasks.append), fields=["power"],
                         words={"scheduled": "scheduled"}, comma=False, _write=lambda row: row)
    DataLogger._log(lg, "scheduled")
    assert tasks == []
    lg.words["session_end"] = "charge end"  # the first read after an outage sees the end: it is fresh, log it
    DataLogger._log(lg, "session_end")
    assert len(tasks) == 1
    tasks.clear()
    lg.coord.last_update_success = True
    DataLogger._log(lg, "scheduled")
    assert len(tasks) == 1 and tasks[0][2] == 1000



def test_setup_failure_closes_client():
    """The charger takes only two Modbus clients: a failed setup must not leave one open for the retry."""
    import asyncio
    import anker_solix_ev as integ
    closed = []

    class FakeCoord:
        def __init__(self, hass, entry): pass
        async def async_config_entry_first_refresh(self): raise RuntimeError("charger offline")
        async def async_close(self): closed.append(True)

    real, integ.AnkerCoordinator = integ.AnkerCoordinator, FakeCoord
    try:
        asyncio.run(integ.async_setup_entry(SimpleNamespace(http=None), SimpleNamespace()))
    except RuntimeError:
        pass
    finally:
        integ.AnkerCoordinator = real
    assert closed == [True]


def test_export_name():
    """The download is named after the charger as the user named it, plus the local export time."""
    import anker_solix_ev.datalog as dl
    real = dl.dr.async_get, dl.dr.async_entries_for_config_entry
    dev = SimpleNamespace(name="Anker SOLIX EV Charger", name_by_user="Borne Garage")
    devices = [dev]
    dl.dr.async_get = lambda hass: None
    dl.dr.async_entries_for_config_entry = lambda reg, entry_id: devices
    entry = SimpleNamespace(entry_id="e1", title="Anker A5191X")
    try:
        name = dl.export_name(None, entry)
        assert name.startswith("borne_garage_20") and name.endswith(".csv"), name
        dev.name_by_user = None
        assert dl.export_name(None, entry).startswith("anker_solix_ev_charger_")
        devices.clear()  # no device yet: fall back to the entry title
        assert dl.export_name(None, entry).startswith("anker_a5191x_")
    finally:
        dl.dr.async_get, dl.dr.async_entries_for_config_entry = real


def test_number_writes_stay_in_limit():
    """The A and kW fields never write above the user's limit or below 6 A; kW rounds down to whole amps."""
    import asyncio
    from anker_solix_ev import number
    writes = []

    async def fake_write(address, value):
        writes.append((address, value))

    async def no_refresh():
        pass

    coord = SimpleNamespace(data={"phases": 1, "current_setpoint": 16}, async_write=fake_write,
                            async_update_listeners=lambda: None, async_request_refresh=no_refresh)
    for cls, value in [(number.MaxPower, 99), (number.MaxPower, 3.7), (number.MaxPower, 3.0),
                       (number.MaxPower, 1.0), (number.MaxCurrent, 40), (number.MaxCurrent, 2)]:
        entity = cls.__new__(cls)
        entity.coordinator, entity.limit = coord, 16
        asyncio.run(entity.async_set_native_value(value))
    assert [v for _, v in writes] == [160, 160, 130, 60, 160, 60], writes
    assert {a for a, _ in writes} == {number.REG_MAX_CURRENT}


def test_disk_error_never_blocks_setup():
    """A full disk, with logging off or on: the charger still loads, and the user is told once."""
    import asyncio
    import anker_solix_ev.datalog as dl
    calls = []

    def full(*_args):
        calls.append(1)
        raise OSError(28, "No space left on device")

    async def executor(fn, *args):
        return fn(*args)

    shown = []

    async def fake_notify(_hass, _entry, problem, active, **placeholders):
        shown.append((problem, active))
        return active

    real = dl.prune, dl.async_track_time_interval, dl.notify_once, dl.write_row, dl.ir.async_delete_issue
    dl.prune, dl.async_track_time_interval, dl.notify_once = full, lambda *a: None, fake_notify
    dl.ir.async_delete_issue = lambda *a: None
    dl._LOGGER.disabled = True
    try:
        for fields in ([], ["power"]):
            coord = SimpleNamespace(opts={**DEFAULTS, "log_retention": 30, "log_fields": fields}, session_listeners=[])
            hass = SimpleNamespace(config=SimpleNamespace(path=lambda *p: "/".join(p), language="en"),
                                   async_add_executor_job=executor)
            entry = SimpleNamespace(unique_id="x", entry_id="e", async_on_unload=lambda unsub: None)
            logger = dl.DataLogger(hass, entry, coord)
            asyncio.run(logger.async_start())
            assert len(coord.session_listeners) == len(fields)  # the rest of the setup went on
        assert shown == [("log_failed", True)] * 2
        coord.data = None
        dl.write_row = full
        asyncio.run(logger._write([]))  # the same later, for a row
        dl.write_row = lambda *a: 10
        asyncio.run(logger._write([]))  # space again: the notification goes away
        assert shown[2:] == [("log_failed", True), ("log_failed", False)]
    finally:
        dl.prune, dl.async_track_time_interval, dl.notify_once, dl.write_row, dl.ir.async_delete_issue = real
        dl._LOGGER.disabled = False
    assert len(calls) == 3


def test_log_size_known_at_startup():
    """The first read comes before the log is measured: the sensor must not start as 'unknown'."""
    import asyncio
    import anker_solix_ev.datalog as dl

    async def executor(fn, *args):
        return fn(*args)

    async def start(folder):
        coord = SimpleNamespace(opts={**DEFAULTS, "log_fields": []}, session_listeners=[], data={"log_size_kb": None})
        hass = SimpleNamespace(config=SimpleNamespace(path=lambda *p: str(Path(folder, *p)), language="en"),
                               async_add_executor_job=executor)
        entry = SimpleNamespace(unique_id="x", entry_id="e", async_on_unload=lambda unsub: None)
        logger = dl.DataLogger(hass, entry, coord)
        write_row(logger.path, ["Date"], ["x" * 2048])
        await logger.async_start()
        return coord.data["log_size_kb"]

    real = dl.async_track_time_interval, dl.ir.async_delete_issue
    dl.async_track_time_interval = dl.ir.async_delete_issue = lambda *a: None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            assert asyncio.run(start(tmp)) == 2.0
    finally:
        dl.async_track_time_interval, dl.ir.async_delete_issue = real


def test_over_modbus():
    """The real client code against the fake charger: read, write, a refused write, start and stop."""
    import asyncio
    from pymodbus.client import AsyncModbusTcpClient
    from anker_solix_ev import coordinator as co

    async def run():
        fake = FakeCharger()
        async with await asyncio.start_server(fake.serve, "127.0.0.1", 0) as server:
            client = AsyncModbusTcpClient("127.0.0.1", port=server.sockets[0].getsockname()[1], timeout=2)
            c = SimpleNamespace(_lock=asyncio.Lock(), client=client)
            write = lambda address, value: co.AnkerCoordinator.async_write(c, address, value)
            try:
                assert (await co.read_all(client))["status"] == "idle"
                await write(co.REG_MAX_CURRENT, 100)
                await write(21000, 1)
                fake.tick(3600)
                d = await co.read_all(client)
                assert (d["status"], d["current_setpoint"], d["power"], d["session_energy"]) == ("charging", 10, 2300, 2.3)
                fake.refuse = True
                try:
                    await write(co.REG_MAX_CURRENT, 160)
                except co.ChargerError:
                    pass
                else:
                    raise AssertionError("a refused write must raise")
                fake.refuse = False
                await write(21000, 2)
                d = await co.read_all(client)
                assert d["status"] == "charging_completed" and d["power"] == 0 and d["current_setpoint"] == 10
            finally:
                client.close()

    asyncio.run(run())


def test_log_button_works_offline():
    """The journal is on the HA server: its download button must not go grey with the charger."""
    from anker_solix_ev.button import OpenLog
    button = OpenLog.__new__(OpenLog)
    button.coordinator = SimpleNamespace(last_update_success=False)
    assert button.available


def test_switch_on_while_car_pauses():
    """A pause by the car is still a session: the switch must stay on, so that pressing it stops the charge."""
    from anker_solix_ev.switch import Charging
    switch = Charging.__new__(Charging)
    states = {}
    for status in STATUS.values():
        switch.coordinator = SimpleNamespace(data={"status": status})
        states[status] = switch.is_on
    assert {s for s, on in states.items() if on} == {"charging", "vehicle_paused"}


def test_energy_total():
    """The Energy dashboard total: adds each session once, ignores idle jumps, starts again after a new session."""
    from anker_solix_ev.sensor import EnergyTotalSensor
    sensor = EnergyTotalSensor.__new__(EnergyTotalSensor)
    sensor._total, sensor._last, sensor._was_active = 0.0, None, False
    steps = [(2, 0.0), (2, 1.0), (2, 2.5), (1, 2.6),  # session: 2.6 kWh, ends on the idle reading
             (1, 0.0), (1, 2.6),                       # idle: the charger may show 0 then the old value
             (2, 0.4), (2, 1.0), (1, 1.0),             # next session: 1.0 kWh
             (2, 0.5), (3, 0.0), (3, 0.5), (2, 0.8),   # a 0 read during a pause is not a new session: 0.8 kWh
             (2, 0.3), (2, 0.6)]                       # the charger lost power and counts from 0 again: 0.6 kWh
    for code, energy in steps:
        sensor.coordinator = SimpleNamespace(data={"status_code": code, "session_energy": energy})
        sensor._count()
    assert round(sensor._total, 3) == 5.0, sensor._total


def test_new_address_reloads_once():
    """Adding a known charger again saves its new IP and port, and reloads the entry exactly once."""
    import asyncio
    from homeassistant.config_entries import ConfigEntryState
    from homeassistant.data_entry_flow import AbortFlow
    from anker_solix_ev import config_flow as cf

    async def fake_probe(host, port):
        assert host == "192.0.2.2"  # the space pasted with the IP is gone before the test and the save
        return {"serial": "A5191TEST000001"}

    real, cf._probe = cf._probe, fake_probe
    new = {"host": "192.0.2.2", "port": 1502}
    try:
        for state, listeners in ((ConfigEntryState.LOADED, ["listener"]), (ConfigEntryState.SETUP_RETRY, [])):
            saved, reloads = [], []
            entry = SimpleNamespace(entry_id="e1", data={"host": "192.0.2.1", "port": 502}, state=state,
                                    source="user", update_listeners=listeners)

            def update(e, data):
                saved.append(data)
                reloads.extend(e.update_listeners)  # as HA does: each listener reloads the entry
                return True

            flow = cf.AnkerConfigFlow()
            flow.handler, flow.context = cf.DOMAIN, {"source": "user", "unique_id": "A5191TEST000001"}
            flow.hass = SimpleNamespace(config_entries=SimpleNamespace(
                async_entry_for_domain_unique_id=lambda *a: entry, async_update_entry=update,
                async_schedule_reload=reloads.append))

            async def set_id(serial):
                return entry

            flow.async_set_unique_id = set_id
            try:
                asyncio.run(flow.async_step_user({**new, "host": " 192.0.2.2 "}))
            except AbortFlow as err:
                assert err.reason == "already_configured"
            else:
                raise AssertionError("not aborted")
            assert saved == [new] and len(reloads) == 1, (state, saved, reloads)
    finally:
        cf._probe = real


def test_setup_and_phone_settings():
    """Every setup screen up to the saved entry, then the phones emptied in the options."""
    import asyncio
    from anker_solix_ev import config_flow as cf

    async def fake_probe(host, port):
        return parse(INP, HOLD)

    async def set_id(serial):
        return None

    async def setup():
        flow = cf.AnkerConfigFlow()
        flow.handler, flow.context, flow.flow_id = cf.DOMAIN, {"source": "user"}, "f1"
        flow.hass = SimpleNamespace(config=SimpleNamespace(language="fr"))
        flow.async_set_unique_id, flow._abort_if_unique_id_configured = set_id, lambda **kw: None
        step = await flow.async_step_user({"host": "192.0.2.1", "port": 502})
        assert step["step_id"] == "limit"
        step = await flow.async_step_limit({"max_current": 16, "app_limit": 16, "accept_disclaimer": True})
        assert step["step_id"] == "logging"
        step = await flow.async_step_logging(cf._nest({**DEFAULTS, "log_language": "fr", "log_times": "08:00"}))
        assert step["step_id"] == "notifications"
        return await flow.async_step_notifications({"notify_devices": ["notify.phone"], "notify_details": False})

    real, cf._probe = cf._probe, fake_probe
    try:
        saved = asyncio.run(setup())["options"]
    finally:
        cf._probe = real
    assert (saved["max_current"], saved["log_times"], saved["notify_devices"]) == (16, "08:00", ["notify.phone"])
    assert saved["notify_events"] == []  # every alert unticked: the form leaves the list out

    class Options(cf.AnkerOptionsFlow):
        config_entry = SimpleNamespace(options=saved)

    options = Options()
    options.handler, options.context, options.flow_id = "e1", {}, "f2"
    new = asyncio.run(options.async_step_notifications({"notify_details": True}))["data"]
    assert new == {**saved, "notify_devices": [], "notify_details": True}


def test_language_without_ha_internals():
    """If HA moves its internal profile storage, the preview uses the server's language instead of failing."""
    import asyncio
    from anker_solix_ev.config_flow import _user_language
    name = "homeassistant.components.frontend.storage"
    real = sys.modules.get(name)
    sys.modules[name] = None  # makes the import fail
    try:
        hass = SimpleNamespace(config=SimpleNamespace(language="fr"))
        assert asyncio.run(_user_language(hass, "u1")) == "fr"
    finally:
        sys.modules.pop(name) if real is None else sys.modules.update({name: real})


def test_diagnostics_redacted():
    """A diagnostics file is posted publicly in issues: no IP and no serial."""
    import asyncio
    from anker_solix_ev.diagnostics import async_get_config_entry_diagnostics
    coord = SimpleNamespace(data=parse(INP, HOLD), last_update_success=True)
    entry = SimpleNamespace(runtime_data=coord, as_dict=lambda: {
        "data": {"host": "192.168.1.75", "port": 502}, "unique_id": "A5191TEST000001", "options": {**DEFAULTS, "notify_devices": ["notify.phone_of_alice"]}})
    out = asyncio.run(async_get_config_entry_diagnostics(None, entry))
    assert "192.168.1.75" not in str(out) and "A5191TEST000001" not in str(out) and "alice" not in str(out)
    assert out["data"]["status"] == "idle" and out["entry"]["data"]["port"] == 502
    del entry.runtime_data  # the charger has never answered since the start
    out = asyncio.run(async_get_config_entry_diagnostics(None, entry))
    assert out["data"] is None and out["last_update_success"] is False


def test_write_errors_are_translated():
    """A failed command shows a sentence in the user's language, not a raw Modbus error."""
    import asyncio, json
    from anker_solix_ev import coordinator as co

    class Offline:
        connected = False
        async def connect(self): raise OSError("no route to host")
        def close(self): pass

    c = SimpleNamespace(_lock=asyncio.Lock(), client=Offline())
    try:
        asyncio.run(co.AnkerCoordinator.async_write(c, co.REG_MAX_CURRENT, 160))
    except co.ChargerError as err:
        assert err.translation_key == "write_failed" and "no route" in err.translation_placeholders["error"]
    else:
        raise AssertionError("no error raised")
    for lang in ("en", "fr"):
        texts = json.loads((Path(co.__file__).parent / "translations" / f"{lang}.json").read_text(encoding="utf-8"))
        assert all("{error}" in texts["exceptions"][k]["message"] for k in ("write_failed", "write_refused"))


def test_phone_alerts():
    """Nothing is sent unless a phone is chosen; name, area and IP only go out when allowed."""
    import asyncio, json
    from anker_solix_ev import push as pu
    sent = []

    async def call(domain, service, data, target):
        sent.append((data["title"], data["message"], target["entity_id"]))

    async def texts(_hass, lang, _category, _domains):
        raw = json.loads((Path(pu.__file__).parent / "translations" / f"{lang}.json").read_text(encoding="utf-8"))
        return {f"component.anker_solix_ev.exceptions.{k}.message": v["message"] for k, v in raw["exceptions"].items()}

    hass = SimpleNamespace(config=SimpleNamespace(language="fr"), services=SimpleNamespace(async_call=call))
    entry = SimpleNamespace(entry_id="e1", title="Anker", data={"host": "192.0.2.1"}, options={})
    device = SimpleNamespace(name="Anker", name_by_user="Borne", area_id="g")
    real = pu.dr, pu.ar, pu.async_get_translations
    pu.dr = SimpleNamespace(async_get=lambda h: None, async_entries_for_config_entry=lambda r, e: [device])
    pu.ar = SimpleNamespace(async_get=lambda h: SimpleNamespace(async_get_area=lambda a: SimpleNamespace(name="Garage")))
    pu.async_get_translations = texts
    try:
        send = lambda event, **kw: asyncio.run(pu.push(hass, entry, event, **kw))
        send("session_end", energy=12.34)
        assert sent == []  # default: no phone chosen
        entry.options = {"notify_devices": ["notify.phone"], "notify_events": ["session_end", "wrong_charger"]}
        send("error")
        assert sent == []  # not ticked
        send("session_end", energy=12.34)
        assert sent.pop() == ("Borne de recharge", "Charge terminée : 12,3 kWh.", ["notify.phone"])
        entry.options["notify_details"] = True
        hass.config.language = "en"
        send("wrong_charger")
        assert sent.pop()[0] == "Borne · Garage · 192.0.2.1"
    finally:
        pu.dr, pu.ar, pu.async_get_translations = real


def test_alerts_follow_the_charge():
    """One alert at the end of a charge with its energy, one when an error starts."""
    import asyncio
    from anker_solix_ev import push as pu
    events, listeners = [], []

    async def fake_push(_hass, _entry, event, energy=0):
        events.append((event, energy))

    state = lambda code, energy: {"status_code": code, "status": STATUS[code], "session_energy": energy}
    coord = SimpleNamespace(data=state(0, 9.0), async_add_listener=listeners.append)
    real, pu.push = pu.push, fake_push
    try:
        pu.watch(SimpleNamespace(async_create_task=lambda task: asyncio.run(task)), None, coord)
        for step in [(2, 0.0), (2, 5.0), (4, 5.2), (5, 5.2), (0, 0.0),  # a pause is not an end
                     (2, 1.0), (8, 1.0), (8, 1.0), (0, 0.0)]:           # an error ends the charge: one alert, not two
            coord.data = state(*step)
            listeners[0]()
    finally:
        pu.push = real
    assert events == [("session_end", 5.2), ("error", 0)]


def test_car_connected():
    """Every pilot signal gives plugged, unplugged, or unknown on a fault."""
    from anker_solix_ev.binary_sensor import CarConnected
    from anker_solix_ev.const import CP_SIGNAL
    sensor = CarConnected.__new__(CarConnected)
    got = {}
    for signal in (*CP_SIGNAL.values(), None):
        sensor.coordinator = SimpleNamespace(data={"cp_signal": signal})
        got[signal] = sensor.is_on
    assert [s for s, on in got.items() if on is False] == ["a_12v"]
    assert [s for s, on in got.items() if on is None] == ["error", "e_0v", "f_minus_12v", None]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
