"""Fill a big empty gap at the bottom of a page with a picture (assets/filler.png).

The picture is resized to exact pixels and snapped to the panel palette at build time,
so its lines stay crisp on the e-ink display. Replace assets/filler.png to change it.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

import render

SRC = Path(__file__).resolve().parent.parent / "assets" / "filler.png"
MAX_W = 452          # page content width: 480 minus 14 px margins


def make(cfg: dict, free_px: int, out_png: Path) -> str:
    """Write a sized copy of the picture to out_png and return the <img> tag, or "" if no room."""
    opts = cfg.get("filler", {}) or {}
    if not opts.get("enabled", True) or not SRC.exists():
        return ""
    img = Image.open(SRC).convert("RGB")
    height = min(free_px - 16, int(opts.get("max_height", 280)))
    width = round(height * img.width / img.height)
    if width > MAX_W:
        width, height = MAX_W, round(MAX_W * img.height / img.width)
    if height < int(opts.get("min_height", 110)):
        return ""
    small = img.resize((width, height), Image.LANCZOS)
    render.snap_to_palette(small, cfg).save(out_png)
    return f'<img src="{out_png.name}" width="{width}" height="{height}" alt="">'
