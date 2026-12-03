#!/usr/bin/env python3
"""Generate private, offline PlayStation Wrapped HTML from local JSON data.

Input formats are documented in plan.md. GoldHEN's native file format is not
claimed here: its adapter remains gated on primary evidence and verified units.
"""

from __future__ import annotations

import argparse
import configparser
from publish_report import publish_report
import datetime as dt
import html
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

UTC = dt.timezone.utc


def parse_utc(value: Any, label: str) -> dt.datetime:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be an ISO-8601 timestamp with timezone")
    try:
        stamp = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"{label} must be an ISO-8601 timestamp with timezone") from error
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError(f"{label} must include a timezone")
    if stamp.microsecond:
        raise ValueError(f"{label} must have whole-second precision")
    return stamp.astimezone(UTC)


def nonnegative_int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label} must be a non-negative integer")
    return value


def title_fields(row: Any, label: str) -> tuple[str, str]:
    if not isinstance(row, dict):
        raise ValueError(f"{label} must be an object")
    title = row.get("title") or row.get("title_id")
    if not isinstance(title, str) or not title.strip():
        raise ValueError(f"{label} needs title or title_id")
    title_id = row.get("title_id", "")
    if not isinstance(title_id, str):
        raise ValueError(f"{label}.title_id must be a string")
    return title.strip(), title_id.strip()


def record_map(rows: Any, label: str, time_field: str = "playtime_seconds") -> dict[str, dict[str, Any]]:
    if not isinstance(rows, list):
        raise ValueError(f"{label} must be an array")
    result = {}
    for index, row in enumerate(rows):
        row_label = f"{label}[{index}]"
        title, title_id = title_fields(row, row_label)
        key = title_id.casefold() if title_id else title.casefold()
        if key in result:
            raise ValueError(f"{row_label} duplicates title identity")
        value = nonnegative_int(row.get(time_field), f"{row_label}.{time_field}")
        result[key] = {
            "title": title,
            "title_id": title_id,
            "launches": nonnegative_int(row.get("launches"), f"{row_label}.launches"),
            "seconds": value if time_field == "playtime_seconds" else 0,
            "raw": value if time_field == "playtime_raw" else 0,
        }
    return result


def parse_goldhen_directory(path: Path, time_unit: str) -> dict[str, Any]:
    if not path.is_dir():
        raise ValueError("GoldHEN input path must be a directory")
    entries = sorted(item for item in path.iterdir() if item.name.lower().endswith(".ini"))
    if any(item.is_symlink() for item in entries):
        raise ValueError("GoldHEN stats directory cannot contain symlinked INI files")
    files = [item for item in entries if item.is_file()]
    if not files:
        raise ValueError("GoldHEN stats directory contains no .ini files")
    records = []
    unattributed_count = 0
    for file_path in files:
        title_id = file_path.name[:-len(".ini")]
        if title_id and not re.fullmatch(r"[A-Za-z0-9_-]{3,24}", title_id):
            raise ValueError(f"invalid title id filename: {file_path.name}")
        with file_path.open("rb") as stream:
            raw_ini = stream.read(4097)
        if len(raw_ini) > 4096:
            raise ValueError(f"{file_path.name} exceeds the 4 KiB stats-file limit")
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.optionxform = str
        try:
            parser.read_string(raw_ini.decode("utf-8"))
        except (UnicodeError, configparser.Error) as error:
            raise ValueError(f"invalid GoldHEN INI: {file_path.name}") from error
        if parser.defaults() or parser.sections() != ["GoldHEN Game Stats"]:
            raise ValueError(f"{file_path.name} must contain exactly [GoldHEN Game Stats]")
        section = parser["GoldHEN Game Stats"]
        if set(section) != {"Time_Played", "Game_Starts"}:
            raise ValueError(f"{file_path.name} must contain Time_Played and Game_Starts only")
        seconds_text = section["Time_Played"].strip()
        launches_text = section["Game_Starts"].strip()
        if not re.fullmatch(r"[0-9]+", seconds_text) or not re.fullmatch(r"[0-9]+", launches_text):
            raise ValueError(f"{file_path.name} counters must be non-negative decimal integers")
        seconds = int(seconds_text, 10)
        launches = int(launches_text, 10)
        launches = nonnegative_int(launches, f"{file_path.name}.Game_Starts")
        value = nonnegative_int(seconds, f"{file_path.name}.Time_Played")
        if not title_id:
            # A bare .ini file has no usable title identity. Do not invent a
            # title or risk merging a private row into a visible game.
            unattributed_count += 1
            continue
        record = {
            "title": title_id,
            "title_id": title_id,
            "launches": launches,
        }
        record["playtime_seconds" if time_unit == "seconds" else "playtime_raw"] = value
        records.append(record)
    unit_label = "seconds (operator selected)" if time_unit == "seconds" else "raw units (unit unknown)"
    return {
        "source": f"GoldHEN native INI · Time_Played {unit_label}",
        "records": records,
        "time_unit": time_unit,
        "unattributed_count": unattributed_count,
    }


def parse_native_ledger(path: Path) -> dict[str, Any]:
    grouped: dict[str, dict[str, Any]] = {}
    gaps = 0
    unplaced = 0
    with path.open("rb") as stream:
        line_number = 0
        while line := stream.readline(4097):
            line_number += 1
            if len(line) > 4096:
                raise ValueError(f"ledger line {line_number} exceeds 4 KiB")
            if not line.endswith(b"\n"):
                # The writer commits newline-delimited records. A short tail
                # can be an interrupted write or an append still in flight.
                unplaced += 1
                break
            try:
                event = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError(f"invalid ledger JSON on line {line_number}") from error
            if not isinstance(event, dict):
                raise ValueError(f"ledger line {line_number} must be an object")
            state = event.get("state")
            if state == "gap":
                gaps += 1
                continue
            if state not in ("active", "unknown"):
                raise ValueError(f"ledger line {line_number} has invalid state")
            title_id = event.get("title_id")
            if not isinstance(title_id, str) or not re.fullmatch(r"[A-Z0-9]{9}", title_id):
                unplaced += 1
                continue
            try:
                start = dt.datetime.fromtimestamp(nonnegative_int(event.get("wall_start"), "wall_start"), UTC)
                end = dt.datetime.fromtimestamp(nonnegative_int(event.get("wall_end"), "wall_end"), UTC)
                mono_delta = nonnegative_int(event.get("mono_delta_us"), "mono_delta_us")
            except (ValueError, OverflowError, OSError):
                unplaced += 1
                continue
            interval = {
                "state": state,
                "start_utc": start.isoformat().replace("+00:00", "Z"),
                "end_utc": end.isoformat().replace("+00:00", "Z"),
            }
            if state == "active":
                interval["active_seconds"] = mono_delta // 1_000_000
            session = grouped.setdefault(title_id, {"title": title_id, "title_id": title_id, "intervals": []})
            session["intervals"].append(interval)
    return {
        "source": "orbisStats local observed ledger",
        "sessions": list(grouped.values()),
        "gap_count": gaps,
        "unplaced_count": unplaced,
    }


def load_inventory(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    mapping = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = line.split(maxsplit=3)
        if len(fields) != 4 or fields[0].upper() == "TID":
            continue
        title_id, _base_size, _patch_size, title = fields
        mapping[title_id.casefold()] = title.strip()
    return mapping


def load_title_map(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("title map must be valid UTF-8 JSON") from error
    if isinstance(data, dict) and isinstance(data.get("titles"), dict):
        data = data["titles"]
    if not isinstance(data, dict):
        raise ValueError("title map must be a JSON object of title IDs to names")
    result = {}
    for title_id, value in data.items():
        if not isinstance(title_id, str) or not isinstance(value, str) or not value.strip():
            raise ValueError("title map entries must map string IDs to non-empty names")
        result[title_id.casefold()] = value.strip()
    return result


def apply_title_policy(
    payload: dict[str, Any], title_map: dict[str, str], excluded_title_ids: set[str],
    included_title_ids: set[str],
) -> dict[str, Any]:
    payload = dict(payload)

    def filter_rows(rows: list[Any]) -> list[Any]:
        filtered = []
        for row in rows:
            if not isinstance(row, dict):
                filtered.append(row)
                continue
            row = dict(row)
            title_id = row.get("title_id", "")
            key = title_id.casefold() if isinstance(title_id, str) else ""
            if key in excluded_title_ids or (included_title_ids and key not in included_title_ids):
                continue
            if key in title_map:
                row["title"] = title_map[key]
            filtered.append(row)
        return filtered

    if "records" in payload:
        payload["records"] = filter_rows(payload["records"])
    elif "sessions" in payload:
        payload["sessions"] = filter_rows(payload["sessions"])
    elif "snapshots" in payload:
        snapshots = []
        for snapshot in payload["snapshots"]:
            if isinstance(snapshot, dict):
                snapshot = dict(snapshot)
                snapshot["records"] = filter_rows(snapshot.get("records", []))
            snapshots.append(snapshot)
        payload["snapshots"] = snapshots
    return payload


def load_input(
    path: Path,
    *,
    inventory: Path | None = None,
    title_map_path: Path | None = None,
    excluded_title_ids: set[str] | None = None,
    included_title_ids: set[str] | None = None,
    goldhen_time_unit: str | None = None,
) -> dict[str, Any]:
    if path.is_dir():
        time_unit = goldhen_time_unit or "raw"
        if time_unit not in ("raw", "seconds"):
            raise ValueError("GoldHEN time unit must be raw or seconds")
        payload = parse_goldhen_directory(path, time_unit)
    else:
        if goldhen_time_unit is not None:
            raise ValueError("--goldhen-time-unit applies only to a native GoldHEN stats directory")
        if path.suffix.lower() == ".jsonl":
            payload = parse_native_ledger(path)
        else:
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except UnicodeError as error:
                raise ValueError("input must be valid UTF-8 JSON") from error
            except json.JSONDecodeError as error:
                raise ValueError(f"invalid JSON: {error.msg} at line {error.lineno}") from error
    if isinstance(payload, list):
        payload = {"source": "Imported GoldHEN data", "records": payload}
    if not isinstance(payload, dict):
        raise ValueError("input must be a record array or a JSON object")
    source = payload.get("source", "Imported GoldHEN data")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("source must be a non-empty string")
    kinds = sum(key in payload for key in ("records", "sessions", "snapshots"))
    if kinds != 1:
        raise ValueError("input must contain exactly one of records, sessions, or snapshots")
    payload["source"] = source.strip()
    names = load_inventory(inventory)
    names.update(load_title_map(title_map_path))
    excluded = {item.casefold() for item in excluded_title_ids or set()}
    included = {item.casefold() for item in included_title_ids or set()}
    return apply_title_policy(payload, names, excluded, included)


def new_stats(title: str) -> dict[str, Any]:
    return {"title": title, "launches": 0, "seconds": 0}


def lifetime(payload: dict[str, Any]) -> dict[str, Any]:
    time_unit = payload.get("time_unit", "seconds")
    if time_unit not in ("seconds", "raw"):
        raise ValueError("lifetime time_unit must be seconds or raw")
    time_field = "playtime_seconds" if time_unit == "seconds" else "playtime_raw"
    rows = record_map(payload["records"], "records", time_field)
    stats: dict[str, dict[str, Any]] = {}
    for key, row in rows.items():
        stats[key] = {
            "title": row["title"], "launches": row["launches"],
            "seconds": row["seconds"], "raw": row["raw"],
        }
    notes = []
    if time_unit == "seconds":
        notes.append("Imported duration counters may be approximate; their unit was selected by the operator.")
    else:
        notes.append("GoldHEN Time_Played unit is unknown; values are shown raw without time conversion.")
    if payload.get("unattributed_count", 0):
        count = payload["unattributed_count"]
        notes.append(f"{count} stats file(s) lacked a title ID and were excluded before aggregation.")
    return {
        "scope": "Lifetime",
        "source": "Imported · " + payload["source"],
        "stats": list(stats.values()),
        "launches_available": True,
        "time_format": time_unit,
        "uncertain_seconds": 0,
        "coverage": "Lifetime counters; no dates supplied",
        "notes": notes + ["The source label is supplied input."],
    }


def add_interval_seconds(
    totals: dict[int, int], start: dt.datetime, end: dt.datetime, *, year: int | None
) -> None:
    cursor = start
    while cursor < end:
        boundary = dt.datetime(cursor.year + 1, 1, 1, tzinfo=UTC)
        stop = min(end, boundary)
        if year is None or cursor.year == year:
            totals[cursor.year] += int((stop - cursor).total_seconds())
        cursor = stop


def next_year(stamp: dt.datetime) -> dt.datetime:
    return dt.datetime(stamp.year + 1, 1, 1, tzinfo=UTC)


def session_recap(payload: dict[str, Any], year: int | None) -> dict[str, Any]:
    sessions = payload["sessions"]
    if not isinstance(sessions, list):
        raise ValueError("sessions must be an array")
    if year is None:
        scope = "Dated session history"
    else:
        scope = f"{year} recap"
    stats: dict[str, dict[str, Any]] = {}
    uncertain_by_year: dict[int, int] = defaultdict(int)
    notes: list[str] = []

    for si, session in enumerate(sessions):
        label = f"sessions[{si}]"
        title, title_id = title_fields(session, label)
        key = title_id.casefold() if title_id else title.casefold()
        row = stats.setdefault(key, new_stats(title))
        if row["title"] != title:
            raise ValueError(f"{label} changes title name for the same title identity")
        intervals = session.get("intervals")
        if not isinstance(intervals, list):
            raise ValueError(f"{label}.intervals must be an array")
        for ii, interval in enumerate(intervals):
            item = f"{label}.intervals[{ii}]"
            if not isinstance(interval, dict):
                raise ValueError(f"{item} must be an object")
            state = interval.get("state")
            if state not in ("active", "unknown"):
                raise ValueError(f"{item}.state must be active or unknown")
            start = parse_utc(interval.get("start_utc"), f"{item}.start_utc")
            end = parse_utc(interval.get("end_utc"), f"{item}.end_utc")
            if end <= start:
                notes.append(f"{item}: backward or empty wall-clock interval; excluded without date placement.")
                continue
            if state == "active":
                elapsed = nonnegative_int(interval.get("active_seconds"), f"{item}.active_seconds")
                wall_seconds = int((end - start).total_seconds())
                if abs(elapsed - wall_seconds) > 2:
                    # Wall/monotonic disagreement signals a clock adjustment. Keep it visible,
                    # but never invent a period placement or add it to active time.
                    notes.append(f"{item}: wall/active time disagreement; excluded as unknown.")
                    add_interval_seconds(uncertain_by_year, start, end, year=year)
                    continue
                if year is None:
                    row["seconds"] += elapsed
                else:
                    if start.year != end.year and elapsed != wall_seconds:
                        notes.append(f"{item}: monotonic duration crosses a year boundary with wall-clock drift; excluded as unknown.")
                        add_interval_seconds(uncertain_by_year, start, end, year=year)
                        continue
                    cursor = start
                    while cursor < end:
                        stop = min(end, next_year(cursor))
                        if cursor.year == year:
                            segment = int((stop - cursor).total_seconds())
                            if start.year == end.year:
                                segment = elapsed
                            row["seconds"] += segment
                        cursor = stop
            else:
                add_interval_seconds(uncertain_by_year, start, end, year=year)
    if not sessions:
        notes.append("No local session intervals were supplied.")
    if payload.get("gap_count"):
        notes.append(f"{payload['gap_count']} recording discontinuity marker(s); intervening time is unknown.")
    if payload.get("unplaced_count"):
        notes.append(f"{payload['unplaced_count']} ledger event(s) lacked a usable title or date and were excluded.")
    # Check every placeable interval, including trusted active segments.
    raw_ranges: list[tuple[dt.datetime, dt.datetime]] = []
    for session in sessions:
        for interval in session.get("intervals", []):
            start = parse_utc(interval.get("start_utc"), "interval.start_utc")
            end = parse_utc(interval.get("end_utc"), "interval.end_utc")
            if end > start:
                raw_ranges.append((start, end))
    raw_ranges.sort()
    for previous, current in zip(raw_ranges, raw_ranges[1:]):
        if current[0] < previous[1]:
            raise ValueError("session intervals overlap; refusing to double count history")

    target_year = year
    uncertain = uncertain_by_year.get(target_year, 0) if target_year is not None else sum(uncertain_by_year.values())
    if year is not None:
        # Remove titles with no activity or uncertainty in the requested period.
        stats = {key: value for key, value in stats.items() if value["seconds"] > 0}
        coverage = f"UTC calendar year {year}; only supplied intervals are covered"
    elif raw_ranges:
        coverage = f"{min(start for start, _ in raw_ranges).date()} to {max(end for _, end in raw_ranges).date()} UTC"
    else:
        coverage = "No dated coverage"
    if uncertain:
        notes.append("Unknown and clock-discrepant intervals are excluded from active totals.")
    return {
        "scope": scope,
        "source": payload["source"],
        "stats": list(stats.values()),
        "launches_available": False,
        "time_format": "seconds",
        "uncertain_seconds": uncertain,
        "coverage": coverage,
        "notes": notes,
    }


def snapshot_recap(payload: dict[str, Any], year: int) -> dict[str, Any]:
    snapshots = payload["snapshots"]
    if not isinstance(snapshots, list) or len(snapshots) < 2:
        raise ValueError("snapshots needs at least two dated snapshots")
    parsed = []
    for si, snap in enumerate(snapshots):
        label = f"snapshots[{si}]"
        if not isinstance(snap, dict):
            raise ValueError(f"{label} must be an object")
        captured = parse_utc(snap.get("captured_at"), f"{label}.captured_at")
        records = record_map(snap.get("records"), f"{label}.records")
        parsed.append((captured, records))
    parsed.sort(key=lambda pair: pair[0])
    if len({captured for captured, _ in parsed}) != len(parsed):
        raise ValueError("snapshot timestamps must be unique")

    stats: dict[str, dict[str, Any]] = {}
    uncertain_seconds = 0
    accepted_ranges: list[tuple[dt.datetime, dt.datetime]] = []
    notes: list[str] = []
    for index, ((start, before), (end, after)) in enumerate(zip(parsed, parsed[1:])):
        span = int((end - start).total_seconds())
        year_start = dt.datetime(year, 1, 1, tzinfo=UTC)
        year_end = dt.datetime(year + 1, 1, 1, tzinfo=UTC)
        if end <= year_start or start >= year_end:
            continue
        if start < year_start or end > year_end:
            overlap_start = max(start, year_start)
            overlap_end = min(end, year_end)
            uncertain_seconds += int((overlap_end - overlap_start).total_seconds())
            notes.append(f"Snapshot pair {index + 1} crosses a year boundary; delta excluded.")
            continue
        keys = set(before) | set(after)
        if set(before) != set(after):
            uncertain_seconds += span
            notes.append(f"Snapshot pair {index + 1} has missing titles; delta excluded.")
            continue
        deltas = []
        invalid = False
        for key in keys:
            old, new = before[key], after[key]
            if new["launches"] < old["launches"] or new["seconds"] < old["seconds"]:
                invalid = True
                break
            deltas.append((key, new["title"], new["launches"] - old["launches"], new["seconds"] - old["seconds"]))
        if invalid:
            uncertain_seconds += span
            notes.append(f"Snapshot pair {index + 1} contains a counter reset/decrease; delta excluded.")
            continue
        for key, title, launches, seconds in deltas:
            row = stats.setdefault(key, new_stats(title))
            row["launches"] += launches
            row["seconds"] += seconds
        if accepted_ranges and accepted_ranges[-1][1] == start:
            accepted_ranges[-1] = (accepted_ranges[-1][0], end)
        else:
            accepted_ranges.append((start, end))
    if not accepted_ranges:
        notes.append(f"No valid snapshot delta is fully inside UTC year {year}.")
        coverage = f"No verified delta coverage in UTC year {year}"
    else:
        coverage = "Verified UTC intervals: " + "; ".join(
            f"{start.isoformat()} to {end.isoformat()}" for start, end in accepted_ranges
        )
    if uncertain_seconds:
        notes.append("Excluded intervals are not assigned to a year total.")
    return {
        "scope": f"{year} recap",
        "source": "Imported · " + payload["source"] + " snapshot deltas",
        "stats": list(stats.values()),
        "launches_available": True,
        "time_format": "seconds",
        "uncertain_seconds": uncertain_seconds,
        "coverage": coverage,
        "notes": notes + ["Snapshot dates and source labels are supplied input, not authenticated."],
    }


def build_recap(payload: dict[str, Any], year: int | None) -> dict[str, Any]:
    payload = dict(payload)
    payload.setdefault("source", "Imported local play history")
    if year is not None and not 1 <= year <= 9998:
        raise ValueError("year must be between 1 and 9998")
    if "records" in payload:
        if year is not None:
            raise ValueError("lifetime aggregate records have no dates; --year needs sessions or snapshots")
        return lifetime(payload)
    if "sessions" in payload:
        return session_recap(payload, year)
    if "snapshots" in payload:
        if year is None:
            raise ValueError("snapshot deltas require --year YYYY")
        return snapshot_recap(payload, year)
    raise ValueError("input must contain records, sessions, or snapshots")


def fmt_time(seconds: int) -> str:
    hours, remainder = divmod(seconds, 3600)
    minutes = remainder // 60
    return f"{hours:,}h {minutes:02}m" if hours >= 100 else f"{hours}h {minutes:02}m"


def render(recap: dict[str, Any]) -> str:
    time_format = recap.get("time_format", "seconds")
    raw_units = time_format == "raw"
    metric = lambda row: row["raw"] if raw_units else row["seconds"]
    format_metric = (lambda value: f"{value:,} raw units") if raw_units else fmt_time
    stats = sorted(recap["stats"], key=lambda row: (-metric(row), row["title"].casefold()))
    total_time = sum(metric(row) for row in stats)
    launches_available = recap["launches_available"]
    total_launches = sum(row["launches"] for row in stats) if launches_available else None
    most_played = next((row for row in stats if metric(row) > 0), None)
    most_launched = max((row for row in stats if row["launches"] > 0), key=lambda row: row["launches"], default=None) if launches_available else None
    top = [row for row in stats if metric(row) > 0][:5]
    peak = max((metric(row) for row in top), default=0)
    esc = lambda value: html.escape(str(value), quote=True)
    ranked = "".join(
        '<li class="rank"><div class="rank-head"><span>' + esc(row["title"])
        + '</span><strong>' + format_metric(metric(row)) + '</strong></div>'
        + '<div class="track"><i style="width:' + str(round(metric(row) * 100 / peak) if peak else 0)
        + '%"></i></div></li>' for row in top
    ) or '<li class="empty">No trusted active playtime in this recap.</li>'
    most_played_title = esc(most_played["title"]) if most_played else "No recorded leader"
    most_launched_title = esc(most_launched["title"]) if most_launched else "No recorded leader"
    most_played_time = format_metric(metric(most_played)) if most_played else "No time recorded"
    most_launched_count = f'{most_launched["launches"]:,}' if most_launched else "Not recorded"
    most_launched_time = " · " + format_metric(metric(most_launched)) if most_launched else ""
    launches_label = "Launches" if launches_available else "Launches in input"
    launches_value = f"{total_launches:,}" if launches_available else "Not recorded"
    most_launched_title = most_launched_title if launches_available else "Not available"
    time_label = "GoldHEN counter total" if raw_units else "Trusted / reported time"
    played_label = "Highest counter value" if raw_units else "Longest stay"
    ranking_label = "Top titles by raw GoldHEN counter" if raw_units else "Top titles by recorded time"
    notes = " ".join(esc(note) for note in recap["notes"])
    uncertain = recap["uncertain_seconds"]
    uncertainty_card = (
        '<div class="card"><small>Unknown / excluded interval</small><div class="metric">'
        + fmt_time(uncertain) + '</div></div>' if uncertain else ""
    )
    cards = 4 if uncertain else 3
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>PlayStation Wrapped · {esc(recap["scope"])}</title>
<style>
:root{{--ink:#f7f5ff;--muted:#b9b5ce;--panel:#17162a;--line:#34314c;--pink:#ff4e9b;--cyan:#56e0d0;--violet:#9a78ff}}
*{{box-sizing:border-box}}body{{margin:0;background:#0d0c18;color:var(--ink);font:16px/1.5 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
main{{max-width:980px;margin:auto;padding:36px 22px 64px}}.eyebrow{{color:var(--cyan);font-size:.77rem;font-weight:800;letter-spacing:.16em;text-transform:uppercase}}
h1{{font-size:clamp(2.8rem,9vw,6.6rem);line-height:.95;letter-spacing:-.07em;margin:12px 0 18px}}h1 span{{color:var(--pink)}}
.intro{{max-width:660px;color:var(--muted);font-size:1.05rem}}.badge{{display:inline-block;border:1px solid #625388;border-radius:999px;padding:5px 11px;color:#d9ceff;font-size:.78rem;font-weight:700;letter-spacing:.04em}}
.grid{{display:grid;grid-template-columns:repeat({cards},1fr);gap:14px;margin:32px 0}}.card,section{{background:var(--panel);border:1px solid var(--line);border-radius:20px;padding:22px}}
.card small,.label{{color:var(--muted);font-weight:650;letter-spacing:.08em;text-transform:uppercase;font-size:.72rem}}.metric{{font-size:clamp(1.7rem,4vw,2.7rem);font-weight:850;letter-spacing:-.05em;margin-top:8px;line-height:1.05}}
section{{margin-top:16px}}h2{{font-size:1.35rem;margin:6px 0 20px;letter-spacing:-.02em}}.two{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}.feature{{min-height:145px;background:linear-gradient(135deg,#251b3b,#17162a)}}.feature .metric{{font-size:1.55rem;overflow-wrap:anywhere}}.sub{{color:var(--muted);font-size:.9rem;margin-top:8px}}
.ranks{{list-style:none;padding:0;margin:0}}.rank{{margin:18px 0}}.rank-head{{display:flex;justify-content:space-between;gap:18px;margin-bottom:8px}}.rank-head span{{overflow-wrap:anywhere}}.rank-head strong{{white-space:nowrap;color:var(--cyan)}}.track{{height:8px;border-radius:99px;background:#302d45;overflow:hidden}}.track i{{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,var(--pink),var(--violet),var(--cyan))}}
.note{{margin-top:22px;color:var(--muted);font-size:.84rem;border-top:1px solid var(--line);padding-top:17px}}footer{{margin-top:20px;color:#8e8aa5;font-size:.77rem}}.empty{{color:var(--muted)}}
@media(max-width:780px){{main{{padding:26px 16px 42px}}.grid{{grid-template-columns:repeat(2,1fr);gap:9px;margin:22px 0}}.card{{padding:17px}}.two{{grid-template-columns:1fr}}section{{padding:18px}}}}
@media(max-width:420px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body><main>
<div class="eyebrow">A look back at your library</div><h1>PlayStation<br><span>Wrapped</span></h1>
<p class="intro">{esc(recap["scope"])} from local play history. Imported counters stay separate from observed sessions.</p>
<p><span class="badge">{esc(recap["source"].upper())} · {esc(recap["scope"].upper())}</span></p>
<div class="grid"><div class="card"><small>{esc(time_label)}</small><div class="metric">{format_metric(total_time)}</div></div>
<div class="card"><small>{esc(launches_label)}</small><div class="metric">{esc(launches_value)}</div></div>
<div class="card"><small>Titles in recap</small><div class="metric">{len(stats)}</div></div>{uncertainty_card}</div>
<div class="two"><section class="feature"><div class="label">{esc(played_label)}</div><div class="metric">{most_played_title}</div><div class="sub">{most_played_time}</div></section>
<section class="feature"><div class="label">Most launches</div><div class="metric">{most_launched_title}</div><div class="sub">{most_launched_count} launches{most_launched_time}</div></section></div>
<section><div class="label">{esc(ranking_label)}</div><h2>{esc(recap["coverage"])}</h2><ol class="ranks">{ranked}</ol>
<p class="note">{notes} Unknown, suspended, or clock-discrepant intervals are never added to trusted active time. GoldHEN counters may be approximate. No data is sent anywhere.</p></section>
<footer>Generated locally · Offline HTML · Source: {esc(recap["source"])}</footer></main></body></html>'''


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a private offline PlayStation Wrapped HTML recap.")
    parser.add_argument("input", type=Path, help="normalized JSON file or directory of native GoldHEN .ini stats")
    parser.add_argument("output", type=Path, help="output HTML path")
    parser.add_argument("--year", type=int, help="UTC calendar year for dated sessions or snapshot deltas")
    parser.add_argument("--inventory", type=Path, help="local inventory.txt title-name mapping")
    parser.add_argument("--title-map", type=Path, help="local JSON title-ID to name mapping; overrides inventory")
    parser.add_argument("--goldhen-time-unit", choices=("raw", "seconds"), help="interpret native GoldHEN Time_Played; defaults to raw because its unit is unverified")
    parser.add_argument("--include-title", action="append", default=[], metavar="TITLE_ID", help="include only listed IDs when an explicit game allowlist is needed")
    parser.add_argument("--exclude-title", action="append", default=[], metavar="TITLE_ID", help="exclude an app/title before aggregation")
    parser.add_argument("--private-title", action="append", default=[], metavar="TITLE_ID", help="exclude a private title before aggregation")
    args = parser.parse_args(argv)
    try:
        excluded = set(args.exclude_title) | set(args.private_title)
        payload = load_input(
            args.input, inventory=args.inventory, title_map_path=args.title_map,
            excluded_title_ids=excluded, included_title_ids=set(args.include_title),
            goldhen_time_unit=args.goldhen_time_unit,
        )
        recap = build_recap(payload, args.year)
        publish_report(args.input, args.output, render(recap), args.inventory, args.title_map)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
