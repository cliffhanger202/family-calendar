"""Entry point: fetch -> lay out -> render -> write site files.

  python src/build.py --out out                 # real run (needs ICAL_* env vars)
  python src/build.py --sample sample/events.json --now 2026-12-11T05:00 --out out
  python src/build.py --gate                    # only prints/sets run=true|false for the workflow
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import events as ev          # noqa: E402
import layout                # noqa: E402
import render                # noqa: E402
import filler                # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def short_time(now: dt.datetime) -> str:
    h12 = now.hour % 12 or 12
    return f"{h12}:{now.minute:02d}{'a' if now.hour < 12 else 'p'}"


def filler_for(chunks, cfg) -> str:
    """The family illustration, sized to the free space under a page's days (or "" if too little)."""
    opts = cfg.get("filler", {}) or {}
    if not opts.get("enabled", True):
        return ""
    free = layout.BODY_H - layout.page_used(chunks) - layout.GAP     # one flex gap before the filler
    height = min(free - 16, opts.get("max_height", 260))
    if height < opts.get("min_height", 100):
        return ""
    svg, _ = filler.family_svg(render.colors(cfg), height)
    return svg


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "config.yaml"))
    ap.add_argument("--out", default=str(ROOT / "out"))
    ap.add_argument("--sample", help="JSON file of events instead of fetching calendars")
    ap.add_argument("--now", help="pretend it is this local time (YYYY-MM-DDTHH:MM)")
    ap.add_argument("--gate", action="store_true", help="only decide whether this hour is a build hour")
    ap.add_argument("--force", action="store_true", help="with --gate: always run")
    args = ap.parse_args()

    raw_cfg = os.environ.get("CALENDAR_CONFIG", "").strip()
    cfg = yaml.safe_load(raw_cfg) if raw_cfg else yaml.safe_load(open(args.config, encoding="utf-8"))
    tz = ZoneInfo(cfg["timezone"])
    now = dt.datetime.fromisoformat(args.now).replace(tzinfo=tz) if args.now else dt.datetime.now(tz)

    if args.gate:
        run = args.force or now.hour in cfg["publish_hours"]
        print(f"local time {now:%Y-%m-%d %H:%M}; run={str(run).lower()}")
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
                fh.write(f"run={str(run).lower()}\n")
        return 0

    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + dt.timedelta(days=cfg["days"])
    raw = ev.load_sample(args.sample) if args.sample else ev.fetch_all(cfg, start, end, tz)
    if not raw and not args.sample:
        print("[build] no events fetched at all; refusing to publish an empty calendar", file=sys.stderr)
        return 1

    days = layout.build_days(raw, cfg, now, tz)
    pages = layout.paginate(days)
    last = days[-1]["date"]
    meta = {
        "range": f"{start:%a %b} {start.day} – {last:%a %b} {last.day}",
        "stamp": short_time(now),
    }

    out = Path(args.out)
    work = out / "_work"
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    render.copy_fonts(work / "fonts")

    htmls, shots = [], []
    for n, chunks in enumerate(pages, 1):
        htmls.append(render.render_html(chunks, cfg, meta, n, len(pages), work / "fonts", work,
                                        filler=filler_for(chunks, cfg)))
        shots.append(work / f"shot{n}.png")
    warnings = render.screenshot(htmls, shots)

    for n, shot in enumerate(shots, 1):
        render.quantize(shot, cfg, cfg.get("rotate", 0), out / f"page{n}.png", out / f"preview{n}.png")

    (out / "manifest.json").write_text(json.dumps({
        "generated": now.isoformat(timespec="minutes"),
        "pages": len(pages),
        "image_size": list(__import__("PIL.Image", fromlist=["Image"]).open(out / "page1.png").size),
    }, indent=2))
    index = "<!doctype html><meta charset=utf-8><title>preview</title><body style='background:#ccc;font:16px sans-serif'>" + \
        "".join(f"<img src='preview{n}.png' style='margin:8px;border:1px solid #666'>" for n in range(1, len(pages) + 1))
    (out / "index.html").write_text(index)

    for w in warnings:
        print("[layout warning]", w, file=sys.stderr)
    print(f"[build] {len(pages)} page(s) written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
