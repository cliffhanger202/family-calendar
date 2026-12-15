"""HTML -> screenshot -> six-color PNG for the Spectra 6 panel."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import numpy as np
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def colors(cfg: dict) -> dict[str, str]:
    return {k: v["measured"] for k, v in cfg["palette"].items()}


def block_style(persons: list[str], cfg: dict) -> str:
    """Inline CSS for one event block (single color, outline, or two-color split)."""
    c = colors(cfg)
    spec = []
    for key in persons:
        color = cfg["people"][key]["color"]
        spec.append(color)
    if len(spec) == 1:
        color = spec[0]
        if color == "outline":
            return f"background:{c['paper']};color:{c['ink']};border-color:{c['ink']}"
        if color == "outline_dashed":
            return f"background:{c['paper']};color:{c['ink']};border:3px dashed {c['ink']}"
        fg = c["ink"] if color == "yellow" else c["paper"]
        return f"background:{c[color]};color:{fg};border-color:{c[color]}"
    fill = [c["paper"] if s.startswith("outline") else c[s] for s in spec]
    light = all(f in (c["yellow"], c["paper"]) for f in fill)
    fg = c["ink"] if light else c["paper"]
    return (f"background:linear-gradient(90deg,{fill[0]} 50%,{fill[1]} 50%);"
            f"color:{fg};border-color:{c['ink'] if light else 'transparent'}")


def chip_style(person: dict, cfg: dict) -> str:
    c = colors(cfg)
    color = person["color"]
    if color == "outline":
        return f"background:{c['paper']};border-color:{c['ink']}"
    if color == "outline_dashed":
        return f"background:{c['paper']};border:3px dashed {c['ink']}"
    return f"background:{c[color]};border-color:{c[color]}"


def small_chip_style(person: dict, cfg: dict) -> str:
    """Inline CSS for the little initial chip inside a reminder row."""
    c = colors(cfg)
    color = person["color"]
    if color == "outline":
        return f"background:{c['paper']};color:{c['ink']};border:2px solid {c['ink']}"
    if color == "outline_dashed":
        return f"background:{c['paper']};color:{c['ink']};border:2px dashed {c['ink']}"
    fg = c["ink"] if color == "yellow" else c["paper"]
    return f"background:{c[color]};color:{fg};border:2px solid {c[color]}"


def render_html(page_chunks, cfg, meta, page_no, page_total, fonts_dir: Path, out_dir: Path, filler: str = "") -> Path:
    env = Environment(loader=FileSystemLoader(str(HERE)), undefined=StrictUndefined, autoescape=True)
    tpl = env.get_template("template.html.j2")

    used: list[str] = []
    chunks = []
    for ch in page_chunks:
        d = ch["date"]
        title = ("TODAY · " if ch["today"] else "") + d.strftime("%a %b ") + str(d.day)
        if ch["cont"]:
            title += " (cont.)"
        rows = []
        for r in ch["rows"]:
            if r is None:
                rows.append(None)
                continue
            for p in r["persons"]:
                if p not in used:
                    used.append(p)
            if r.get("reminder"):
                chips = [{"style": small_chip_style(cfg["people"][p], cfg),
                          "initial": cfg["people"][p]["initial"]} for p in r["persons"][:2]]
                rows.append({"reminder": True, "chips": chips, "title": r["title"]})
                continue
            if len(r["persons"]) > 1:
                # Two people: plain outlined block with one colored chip each, so the
                # time is always on a plain background (a split fill is hard to read).
                c = colors(cfg)
                chips = [{"style": small_chip_style(cfg["people"][p], cfg),
                          "initial": cfg["people"][p]["initial"]} for p in r["persons"][:2]]
                rows.append({"reminder": False, "multi": True, "chips": chips,
                             "style": f"background:{c['paper']};color:{c['ink']};border-color:{c['ink']}",
                             "initial": "", "time": r["time"], "title": r["title"]})
                continue
            ini = "+".join(cfg["people"][p]["initial"] for p in r["persons"])
            rows.append({"reminder": False, "multi": False, "style": block_style(r["persons"], cfg),
                         "initial": ini, "time": r["time"], "title": r["title"]})
        chunks.append({"title": title, "today": ch["today"], "rows": rows})

    order = [k for k in cfg["people"] if k in used or k == "family" and not used]
    legend = [{"name": cfg["people"][k].get("short", cfg["people"][k]["label"]),
               "style": chip_style(cfg["people"][k], cfg)} for k in order]

    html = tpl.render(c=colors(cfg), chunks=chunks, legend=legend,
                      range=meta["range"], stamp=f"{meta['stamp']} · {page_no}/{page_total}",
                      filler=filler)
    path = out_dir / f"page{page_no}.html"
    path.write_text(html, encoding="utf-8")
    return path


def screenshot(html_paths: list[Path], out_pngs: list[Path]) -> list[str]:
    """Render each HTML file to a 480x800 PNG. Returns layout warnings."""
    from playwright.sync_api import sync_playwright

    warnings: list[str] = []
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            exe = os.environ.get("CHROME_PATH")
            if not exe:
                raise
            browser = p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 480, "height": 800}, device_scale_factor=1)
        for html, png in zip(html_paths, out_pngs):
            page.goto(html.resolve().as_uri())
            page.evaluate("document.fonts.ready.then(() => true)")
            over = page.evaluate("""() => {
                const bad = [];
                document.querySelectorAll('.blk').forEach(e => { if (e.scrollWidth > e.clientWidth + 1) bad.push('block: ' + e.textContent.trim()); });
                document.querySelectorAll('.ttl').forEach(e => { if (e.scrollWidth > e.clientWidth + 1) bad.push('title cut: ' + e.textContent.trim()); });
                const f = document.querySelector('.foot'); if (f.scrollWidth > f.clientWidth + 1) bad.push('legend too wide');
                const b = document.querySelector('.body'); if (b.scrollHeight > b.clientHeight + 1) bad.push('page content too tall');
                return bad; }""")
            warnings += [f"{html.name}: {w}" for w in over]
            page.screenshot(path=str(png))
        browser.close()
    return warnings


def quantize(src: Path, cfg: dict, rotate: int, out_device: Path, out_preview: Path) -> None:
    """Snap every pixel to the nearest of the six panel colors (no dithering: flat design)."""
    names = list(cfg["palette"])
    measured = np.array([hex_rgb(cfg["palette"][n]["measured"]) for n in names], dtype=np.int32)
    device = np.array([hex_rgb(cfg["palette"][n]["device"]) for n in names], dtype=np.uint8)

    img = np.asarray(Image.open(src).convert("RGB"), dtype=np.int32)
    flat = img.reshape(-1, 3)
    dist = ((flat[:, None, :] - measured[None, :, :]) ** 2).sum(axis=2)
    # Anti-aliased black text on paper is gray; keep gray pixels to ink/paper only,
    # otherwise glyph edges snap to the dark green/blue and the text looks tinted.
    gray = (flat.max(axis=1) - flat.min(axis=1)) < 45
    neutral = [i for i, n in enumerate(names) if n in ("ink", "paper")]
    mask = np.full(len(names), 1e12)
    mask[neutral] = 0
    dist = np.where(gray[:, None], dist + mask[None, :], dist)
    idx = dist.argmin(axis=1).reshape(img.shape[:2])

    dev_img = Image.fromarray(device[idx].astype(np.uint8), "RGB")
    prev_img = Image.fromarray(measured[idx].astype(np.uint8), "RGB")
    if rotate % 360:
        dev_img = dev_img.rotate(-rotate, expand=True)    # PIL angles are counter-clockwise
        prev_img = prev_img.rotate(-rotate, expand=True)
    dev_img.save(out_device)
    prev_img.save(out_preview)


def copy_fonts(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "fonts").glob("*.woff2"):
        shutil.copy(f, dest / f.name)


def snap_to_palette(img: Image.Image, cfg: dict) -> Image.Image:
    """Snap every pixel of a PIL image to the nearest measured panel color (gray stays ink/paper)."""
    names = list(cfg["palette"])
    measured = np.array([hex_rgb(cfg["palette"][n]["measured"]) for n in names], dtype=np.int32)
    arr = np.asarray(img.convert("RGB"), dtype=np.int32)
    flat = arr.reshape(-1, 3)
    dist = ((flat[:, None, :] - measured[None, :, :]) ** 2).sum(axis=2)
    gray = (flat.max(axis=1) - flat.min(axis=1)) < 45
    mask = np.full(len(names), 1e12)
    mask[[i for i, n in enumerate(names) if n in ("ink", "paper")]] = 0
    dist = np.where(gray[:, None], dist + mask[None, :], dist)
    idx = dist.argmin(axis=1).reshape(arr.shape[:2])
    return Image.fromarray(measured[idx].astype(np.uint8), "RGB")
