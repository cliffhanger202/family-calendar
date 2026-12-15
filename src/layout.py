"""Turn raw events into days of rows, then pack whole days onto pages."""
from __future__ import annotations

import datetime as dt
import re
from zoneinfo import ZoneInfo

# Pixel budget of one 480x800 page (portrait). Keep in sync with template.html.j2.
ROW_H, HEAD_H, GAP = 35, 36, 8
BODY_H = 800 - 44 - 44 - 8            # page minus header, footer and top padding
MAX_ROWS_PER_DAY = (BODY_H - HEAD_H) // ROW_H


def _name_regex(cfg: dict) -> tuple[re.Pattern, dict[str, str]]:
    words: dict[str, str] = {}
    for key, p in cfg["people"].items():
        if key == "family" or p.get("match") == []:
            continue
        for w in p.get("match", [p["label"]]):
            words[w.lower()] = key
    alt = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    rx = re.compile(rf"(?<![A-Za-z])({alt})(?:['’]s)?(?![A-Za-z])", re.I)
    return rx, words


def people_in(title: str, default: str, rx: re.Pattern, words: dict[str, str]) -> list[str]:
    seen: list[str] = []
    for m in rx.finditer(title):
        key = words[m.group(1).lower()]
        if key not in seen:
            seen.append(key)
    return seen[:2] or [default]


def clean_title(title: str, cfg: dict, rx: re.Pattern) -> str:
    t = title
    for pat in cfg.get("title_strip", []):
        t = re.sub(pat, "", t)
    # drop parentheses that only exist to name people, e.g. "(Dana & Alex Date)"
    t = re.sub(r"\s*\([^)]*\)", lambda m: "" if rx.search(m.group(0)) else m.group(0), t)
    # drop leading names: "Alex - Swim", "Alex's team photo", "Blake & Alex: ..."
    lead = re.compile(rx.pattern + r"\s*(?:&|and)?\s*[-–:]?\s*", re.I)
    for _ in range(3):
        new = lead.sub("", t, count=1) if rx.match(t) else t
        if new == t:
            break
        t = new
    for pat, repl in cfg.get("title_rewrite", []):
        t = re.sub(pat, repl, t)
    t = re.sub(r"\s+", " ", t).strip(" -–")
    return t[:1].upper() + t[1:] if t else title


def _h(d: dt.datetime) -> tuple[int, int, str]:
    h12 = d.hour % 12 or 12
    return h12, d.minute, "a" if d.hour < 12 else "p"


def _fmt(h: int, m: int) -> str:
    return f"{h}" if m == 0 else f"{h}:{m:02d}"


def time_label(start: dt.datetime, end: dt.datetime, all_day: bool) -> str:
    if all_day:
        return "All day"
    sh, sm, sx = _h(start)
    if end <= start:
        return f"{_fmt(sh, sm)}{sx}"
    eh, em, ex = _h(end)
    s = _fmt(sh, sm) + (sx if sx != ex else "")
    return f"{s}–{_fmt(eh, em)}{ex}"


def build_days(events: list[dict], cfg: dict, now: dt.datetime, tz: ZoneInfo) -> list[dict]:
    rx, words = _name_regex(cfg)
    exclude = [re.compile(p, re.I) for p in cfg.get("exclude_titles", [])]
    defaults = {c["name"]: c.get("default_person", "family") for c in cfg["calendars"]}
    today = now.date()
    days = []
    for i in range(cfg["days"]):
        d = today + dt.timedelta(days=i)
        days.append({"date": d, "today": i == 0, "rows": []})

    for ev in events:
        title = ev["title"]
        if any(p.search(title) for p in exclude):
            continue
        s = dt.datetime.fromisoformat(ev["start"]).astimezone(tz)
        e = dt.datetime.fromisoformat(ev["end"]).astimezone(tz)
        # A title starting with "**" is a reminder: no time, shown first in the day.
        is_rem = title.lstrip().startswith("**")
        body = title.lstrip()[2:].lstrip() if is_rem else title
        if is_rem:
            # chips only for people actually named in the title; otherwise family-wide
            persons = people_in(body, "", rx, words)
            persons = [p for p in persons if p]
        else:
            persons = people_in(body, defaults.get(ev.get("calendar", ""), "family"), rx, words)
        row = {
            "reminder": is_rem,
            "persons": persons,
            "title": clean_title(body, cfg, rx),
            "time": "" if is_rem else time_label(s, e, ev["all_day"]),
            "all_day": ev["all_day"],
            "sort": (-1 if is_rem else (0 if ev["all_day"] else 1), s.timestamp(), e.timestamp()),
        }
        for day in days:
            d = day["date"]
            if ev["all_day"]:
                if not (s.date() <= d < max(e.date(), s.date() + dt.timedelta(days=1))):
                    continue
            else:
                if s.date() != d:
                    continue
                if day["today"] and cfg.get("hide_past_today") and e <= now:
                    continue
            day["rows"].append(row)

    for day in days:
        # exact duplicates (same people, time, title from overlapping calendars)
        seen, uniq = set(), []
        for r in sorted(day["rows"], key=lambda r: r["sort"]):
            k = (r["reminder"], tuple(r["persons"]), r["time"], r["title"].lower())
            if k not in seen:
                seen.add(k)
                uniq.append(r)
        day["rows"] = uniq
    return days


def paginate(days: list[dict]) -> list[list[dict]]:
    """Pack whole days onto pages. A day taller than a page is split ('cont.')."""
    chunks: list[dict] = []
    for day in days:
        rows = day["rows"] or [None]  # None -> "Nothing scheduled" row
        for n, i in enumerate(range(0, len(rows), MAX_ROWS_PER_DAY)):
            chunks.append({
                "date": day["date"], "today": day["today"], "cont": n > 0,
                "rows": rows[i:i + MAX_ROWS_PER_DAY],
            })
    pages: list[list[dict]] = [[]]
    used = 0
    for ch in chunks:
        h = HEAD_H + ROW_H * len(ch["rows"])
        need = (GAP if pages[-1] else 0) + h
        if used + need > BODY_H:
            pages.append([ch])
            used = h
        else:
            pages[-1].append(ch)
            used += need
    return pages


def page_used(chunks: list[dict]) -> int:
    """Pixels used by the day blocks of one page (headers, rows and the gaps between days)."""
    h = sum(HEAD_H + ROW_H * len(ch["rows"]) for ch in chunks)
    return h + GAP * max(0, len(chunks) - 1)
