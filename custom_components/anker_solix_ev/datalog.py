"""CSV journal: scheduled rows, rows at charge start/end, retention and a size alert."""
from __future__ import annotations

import asyncio
import csv
from datetime import datetime, timedelta
import logging
from pathlib import Path
import re

from aiohttp import web

from homeassistant.components.http import KEY_HASS, HomeAssistantView
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.event import async_track_time_change, async_track_time_interval
from homeassistant.util import dt as dt_util, slugify

from .const import (
    CONF_LOG_EVERY, CONF_LOG_FIELDS, CONF_LOG_MAX_SIZE,
    CONF_LOG_LANG, CONF_LOG_ON_SESSION, CONF_LOG_RETENTION, CONF_LOG_RETENTION_UNIT, CONF_LOG_TIMES,
    DOMAIN, LOG_HEADER, LOG_LANGS, LOG_WORDS, RETENTION_UNITS,
)
from .coordinator import AnkerCoordinator, notify_once

_LOGGER = logging.getLogger(__name__)
TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def parse_times(text: str) -> list[tuple[int, int]]:
    """'8:00, 13:30' -> [(8, 0), (13, 30)]; raises ValueError on a bad entry."""
    out = []
    for part in filter(None, (p.strip() for p in text.split(","))):
        m = TIME_RE.match(part)
        if not m:
            raise ValueError(part)
        out.append((int(m[1]), int(m[2])))
    return out


def write_row(path: Path, header: list[str], row: list) -> int:
    """Append a row; start a new file if the column set changed. Returns the file size."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        with path.open(encoding="utf-8-sig", errors="replace") as f:  # re-saved in another encoding: set aside below
            old = f.readline().rstrip("\r\n").split(";")
        if old != header:  # keep the old file rather than mixing columns
            path.rename(path.with_name(f"{path.stem}_{dt_util.now():%Y%m%d_%H%M%S}.csv"))
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8-sig") as f:  # the mark, on new files only: Excel needs it for accents
        w = csv.writer(f, delimiter=";")
        if new:
            w.writerow(header)
        w.writerow(row)
    return path.stat().st_size


def _older(line: str, cutoff: datetime) -> bool:
    try:
        return datetime.fromisoformat(line.split(";", 1)[0]) < cutoff
    except (ValueError, TypeError):  # edited by hand or by a spreadsheet (TypeError: no time zone): keep it
        return False


def prune(path: Path, cutoff: datetime) -> int:
    """Drop rows older than cutoff. Returns the file size (0 if no file)."""
    if not path.exists():
        return 0
    # surrogateescape: bytes that are not UTF-8 go back unchanged; a damaged journal must never stop the setup
    lines = path.read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True)
    keep = lines[:1] + [line for line in lines[1:] if not _older(line, cutoff)]
    if len(keep) != len(lines):
        tmp = path.with_suffix(".tmp")
        tmp.write_text("".join(keep), encoding="utf-8", errors="surrogateescape")
        tmp.replace(path)  # atomic: a crash never leaves a half-written journal
    return path.stat().st_size


def log_language(hass: HomeAssistant, opts: dict) -> str:
    """The chosen language, else Home Assistant's if supported, else English."""
    lang = opts.get(CONF_LOG_LANG) or (hass.config.language or "en").split("-")[0]
    return lang if lang in LOG_LANGS else "en"


SESSIONS_PER_DAY = 1  # shortcut: the estimate assumes one charge a day; real use varies


def _mb(kb: float) -> str:
    mb = kb / 1024
    return f"{mb:.0f}" if mb >= 10 else f"{max(mb, 0.1):.1f}"


def estimate(opts: dict, data: dict | None, size_kb: float | None) -> dict[str, str]:
    """Approximate journal growth for these settings. "key" picks the sentence to show."""
    fields = opts[CONF_LOG_FIELDS]
    widths = (len(str(data[k])) if data and data.get(k) is not None else 6 for k in fields)
    row = 26 + 16 + sum(widths) + len(fields) + 2  # date, event, values, separators, newline
    every = timedelta(**opts[CONF_LOG_EVERY])
    rows = ((timedelta(days=1) / every if every >= timedelta(minutes=1) else 0)
            + len(parse_times(opts[CONF_LOG_TIMES]))
            + (2 * SESSIONS_PER_DAY if opts[CONF_LOG_ON_SESSION] else 0)) if fields else 0
    day_kb = rows * row / 1024
    keep = opts[CONF_LOG_RETENTION] * RETENTION_UNITS[opts[CONF_LOG_RETENTION_UNIT]]
    limit_kb, size_kb = opts[CONF_LOG_MAX_SIZE] * 1024, size_kb or 0
    days = (limit_kb - size_kb) / day_kb if day_kb else 0
    if not rows:
        key = "estimate_empty"
    else:
        settles = keep and keep * day_kb < limit_kb  # old rows go faster than the limit is reached
        alert = ("off" if not limit_kb else ("overdown" if settles else "over") if size_kb >= limit_kb
                 else "never" if settles else "days" if days < 730 else "years")
        key = f"estimate_{'kept' if keep else 'forever'}_{alert}"
    return {
        "key": key, "rows": f"{rows:.0f}", "full": _mb(keep * day_kb), "year": _mb(day_kb * 365),
        "limit": str(opts[CONF_LOG_MAX_SIZE]), "size": _mb(size_kb),
        "days": f"{days:.0f}", "years": f"{days / 365:.0f}",
    }


class DataLogger:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coord: AnkerCoordinator) -> None:
        self.hass, self.entry, self.coord, self.opts = hass, entry, coord, coord.opts
        self.fields: list[str] = self.opts[CONF_LOG_FIELDS]
        lang = log_language(hass, self.opts)
        self.header = [LOG_HEADER[lang][k] for k in ("timestamp", "event", *self.fields)]
        self.words, self.comma = LOG_WORDS[lang], lang != "en"
        self._io = asyncio.Lock()  # one file operation at a time: rows, rotation and prune never overlap
        self.path = coord.log_path = Path(hass.config.path(DOMAIN, f"{slugify(entry.unique_id or entry.entry_id)}.csv"))

    async def async_start(self) -> None:
        unsub = self.entry.async_on_unload
        unsub(async_track_time_interval(self.hass, self._prune, timedelta(days=1)))
        await self._prune()
        if not self.fields:  # nothing more to log, but the old rows still expire
            return
        if (every := timedelta(**self.opts[CONF_LOG_EVERY])) >= timedelta(minutes=1):
            unsub(async_track_time_interval(self.hass, self._scheduled, every))
        for hour, minute in parse_times(self.opts[CONF_LOG_TIMES]):
            unsub(async_track_time_change(
                self.hass, self._scheduled, hour=hour, minute=minute, second=0))
        if self.opts[CONF_LOG_ON_SESSION]:
            self.coord.session_listeners.append(self._log)
            unsub(lambda: self.coord.session_listeners.remove(self._log))

    async def _prune(self, _now=None) -> None:
        days = self.opts[CONF_LOG_RETENTION] * RETENTION_UNITS[self.opts[CONF_LOG_RETENTION_UNIT]]
        try:
            async with self._io:
                if days:
                    size = await self.hass.async_add_executor_job(
                        prune, self.path, dt_util.now() - timedelta(days=days))
                else:  # 0 = keep everything since creation
                    size = await self.hass.async_add_executor_job(
                        lambda: self.path.stat().st_size if self.path.exists() else 0)
        except OSError as err:
            await self._failed(err)
        else:
            self._check_size(size)

    @callback
    def _scheduled(self, _now: datetime) -> None:
        self._log("scheduled")

    @callback
    def _log(self, event: str) -> None:
        data = self.coord.data
        if not data or (event == "scheduled" and not self.coord.last_update_success):  # offline: data is stale (session events always come from a fresh read)
            return
        row = [dt_util.now().isoformat(timespec="seconds"), self.words[event]]  # ISO date: prune reads it
        for k in self.fields:
            v = data.get(k)
            row.append(self.words.get(v, v) if isinstance(v, str) else
                       str(v).replace(".", ",") if self.comma and isinstance(v, float) else v)
        self.hass.async_create_task(self._write(row))

    async def _write(self, row: list) -> None:
        try:
            async with self._io:
                size = await self.hass.async_add_executor_job(write_row, self.path, self.header, row)
        except OSError as err:
            await self._failed(err)
        else:
            await notify_once(self.hass, self.entry, "log_failed", False)
            self._check_size(size)

    async def _failed(self, err: OSError) -> None:
        """E.g. disk full: tell the user; the charger and its current limit matter more than the log."""
        if await notify_once(self.hass, self.entry, "log_failed", True, error=str(err)):
            _LOGGER.error("Could not write the log %s: %s", self.path, err)

    def _check_size(self, size: int) -> None:
        self.coord.log_size_kb = round(size / 1024, 1)
        if self.coord.data:  # at startup the first read came before this: the sensor would show "unknown" until the next one
            self.coord.data["log_size_kb"] = self.coord.log_size_kb
        limit_mb = self.opts[CONF_LOG_MAX_SIZE]
        issue_id = f"log_size_{self.entry.entry_id}"
        if limit_mb and size > limit_mb * 1024 * 1024:  # a Repair the user can fix in a few clicks
            ir.async_create_issue(
                self.hass, DOMAIN, issue_id, is_fixable=True, severity=ir.IssueSeverity.WARNING,
                translation_key="log_size", data={"entry_id": self.entry.entry_id},
                translation_placeholders={"size": f"{size / 1048576:.1f}", "limit": str(limit_mb)},
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)


def export_name(hass: HomeAssistant, entry: ConfigEntry) -> str:
    """Download name: the charger's name as shown in HA, then the local export time (Excel-friendly)."""
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)  # one charger per entry
    name = slugify(next((d.name_by_user or d.name for d in devices), None) or entry.title)
    return f"{name}_{dt_util.now():%Y-%m-%d_%Hh%M}.csv"


class LogView(HomeAssistantView):
    """Serves the CSV to a logged-in user, or through a short-lived signed link."""

    url = f"/api/{DOMAIN}/log/{{entry_id}}"
    name = f"api:{DOMAIN}:log"
    requires_auth = True

    async def get(self, request: web.Request, entry_id: str) -> web.StreamResponse:
        hass = request.app[KEY_HASS]
        entry = hass.config_entries.async_get_entry(entry_id)
        coord = getattr(entry, "runtime_data", None) if entry and entry.domain == DOMAIN else None
        path = coord.log_path if coord else None
        if not path or not await hass.async_add_executor_job(path.exists):
            return web.Response(status=404, text="No log yet / Pas encore de journal")
        return web.FileResponse(
            path, headers={"Content-Disposition": f'attachment; filename="{export_name(hass, entry)}"',
                           "Content-Type": "text/csv; charset=utf-8"})
