"""Fetch calendar events from Google Calendar secret iCal feeds (or a sample JSON file)."""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from zoneinfo import ZoneInfo

import recurring_ical_events
import requests
from icalendar import Calendar


def _to_local(value, tz: ZoneInfo) -> tuple[dt.datetime, bool]:
    """Return (aware local datetime, is_all_day) for an iCal DTSTART/DTEND value."""
    if isinstance(value, dt.datetime):
        if value.tzinfo is None:  # floating time: treat as local
            return value.replace(tzinfo=tz), False
        return value.astimezone(tz), False
    # plain date means an all-day event
    return dt.datetime.combine(value, dt.time(0), tzinfo=tz), True


def fetch_ical(name: str, url: str, start: dt.datetime, end: dt.datetime, tz: ZoneInfo) -> list[dict]:
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    cal = Calendar.from_ical(resp.content)
    out: list[dict] = []
    for ev in recurring_ical_events.of(cal).between(start, end):
        if str(ev.get("STATUS", "")).upper() == "CANCELLED":
            continue
        s, all_day = _to_local(ev.decoded("DTSTART"), tz)
        if ev.get("DTEND") is not None:
            e, _ = _to_local(ev.decoded("DTEND"), tz)
        else:
            e = s + (dt.timedelta(days=1) if all_day else dt.timedelta())
        out.append({
            "title": str(ev.get("SUMMARY", "")).strip(),
            "start": s.isoformat(),
            "end": e.isoformat(),
            "all_day": all_day,
            "calendar": name,
        })
    return out


def fetch_all(cfg: dict, start: dt.datetime, end: dt.datetime, tz: ZoneInfo) -> list[dict]:
    events: list[dict] = []
    for c in cfg["calendars"]:
        url = os.environ.get(c["url_env"], "").strip()
        if not url:
            print(f"[events] {c['name']}: secret {c['url_env']} is not set, skipping", file=sys.stderr)
            continue
        try:
            got = fetch_ical(c["name"], url, start, end, tz)
        except Exception as exc:  # one bad calendar should not blank the display
            print(f"[events] {c['name']}: failed ({exc.__class__.__name__}: {exc})", file=sys.stderr)
            continue
        print(f"[events] {c['name']}: {len(got)} events", file=sys.stderr)
        events.extend(got)
    return events


def load_sample(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)
