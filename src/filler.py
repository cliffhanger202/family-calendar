"""A flat, e-ink friendly family illustration for the empty space at the bottom of a page.

Pure palette colors, thick strokes, no gradients, no text (so nothing personal is in the repo).
Five figures holding hands: two adults and three kids of different heights.
"""
from __future__ import annotations

GROUND = 176     # y of the ground line inside the viewBox
VIEW_H = 196


def _figure(cx: float, h: float, fill: str | None, dashed: bool, c: dict) -> tuple[str, float, float, float]:
    """Return (svg, left, right, shoulder_y) for one figure whose feet are on the ground."""
    ink, paper = c["ink"], c["paper"]
    r = max(11.0, 0.13 * h)                    # head radius
    head_cy = GROUND - h + r
    torso_top = head_cy + r + 3
    torso_h = 0.34 * h
    tw = max(28.0, 0.37 * h)                   # torso width
    hip = torso_top + torso_h
    left, right = cx - tw / 2, cx + tw / 2
    sy = torso_top + 14                        # shoulder height (where arms attach)
    body_fill = paper if dashed else fill
    dash = ' stroke-dasharray="7 5"' if dashed else ""
    legs = "".join(
        f'<line x1="{cx + dx:.1f}" y1="{hip - 2:.1f}" x2="{cx + dx:.1f}" y2="{GROUND}" '
        f'stroke="{ink}" stroke-width="6" stroke-linecap="round"/>'
        for dx in (-tw * 0.22, tw * 0.22))
    torso = (f'<rect x="{left:.1f}" y="{torso_top:.1f}" width="{tw:.1f}" height="{torso_h:.1f}" '
             f'rx="{min(14, tw * 0.3):.1f}" fill="{body_fill}" stroke="{ink}" stroke-width="4"{dash}/>')
    head = f'<circle cx="{cx:.1f}" cy="{head_cy:.1f}" r="{r:.1f}" fill="{paper}" stroke="{ink}" stroke-width="4"/>'
    er = max(2.2, r * 0.15)
    eyes = "".join(f'<circle cx="{cx + dx * r:.1f}" cy="{head_cy - r * 0.12:.1f}" r="{er:.1f}" fill="{ink}"/>'
                   for dx in (-0.38, 0.38))
    smile = (f'<path d="M{cx - r * 0.42:.1f} {head_cy + r * 0.28:.1f} Q{cx:.1f} {head_cy + r * 0.78:.1f} '
             f'{cx + r * 0.42:.1f} {head_cy + r * 0.28:.1f}" fill="none" stroke="{ink}" stroke-width="3" '
             f'stroke-linecap="round"/>')
    return legs + torso + head + eyes + smile, left, right, sy


def family_svg(c: dict, height_px: float) -> tuple[str, float]:
    """Build the scene. Returns (svg markup, width in px) for the given pixel height."""
    ink = c["ink"]
    # (height, fill, dashed) left to right: adult, three kids tall to small, adult
    spec = [(128, c["red"], False), (100, c["blue"], False), (88, c["green"], False),
            (70, c["yellow"], False), (138, None, True)]
    GAP = 40
    x = 26.0
    figs, centers = [], []
    for i, (h, fill, dashed) in enumerate(spec):
        tw = max(28.0, 0.37 * h)
        cx = x + tw / 2
        svg, left, right, sy = _figure(cx, h, fill, dashed, c)
        figs.append((svg, left, right, sy))
        centers.append(cx)
        x = right + GAP
    width = figs[-1][2] + 26

    arms = []
    for (s1, l1, r1, y1), (s2, l2, r2, y2) in zip(figs, figs[1:]):
        arms.append(f'<line x1="{r1:.1f}" y1="{y1:.1f}" x2="{l2:.1f}" y2="{y2:.1f}" stroke="{ink}" '
                    f'stroke-width="6" stroke-linecap="round"/>')
    # outer arms hang down
    s, l, r, y = figs[0]
    arms.append(f'<line x1="{l:.1f}" y1="{y:.1f}" x2="{l - 10:.1f}" y2="{y + 30:.1f}" stroke="{ink}" stroke-width="6" stroke-linecap="round"/>')
    s, l, r, y = figs[-1]
    arms.append(f'<line x1="{r:.1f}" y1="{y:.1f}" x2="{r + 10:.1f}" y2="{y + 30:.1f}" stroke="{ink}" stroke-width="6" stroke-linecap="round"/>')

    # heart above the middle
    hx = (centers[2] + centers[3]) / 2
    hy = 30
    heart = (f'<path d="M{hx:.1f} {hy + 22:.1f} C{hx - 34:.1f} {hy - 2:.1f} {hx - 14:.1f} {hy - 18:.1f} {hx:.1f} {hy - 2:.1f} '
             f'C{hx + 14:.1f} {hy - 18:.1f} {hx + 34:.1f} {hy - 2:.1f} {hx:.1f} {hy + 22:.1f}Z" '
             f'fill="{c["red"]}" stroke="{ink}" stroke-width="4" stroke-linejoin="round"/>')

    ground = f'<line x1="8" y1="{GROUND + 3}" x2="{width - 8:.1f}" y2="{GROUND + 3}" stroke="{ink}" stroke-width="5" stroke-linecap="round"/>'
    tufts = ""
    for (s1, l1, r1, y1), (s2, l2, r2, y2) in zip(figs, figs[1:]):
        tx = (r1 + l2) / 2
        tufts += (f'<path d="M{tx - 5:.1f} {GROUND + 1} l-3 -10 M{tx:.1f} {GROUND + 1} l0 -13 M{tx + 5:.1f} {GROUND + 1} l3 -10" '
                  f'fill="none" stroke="{ink}" stroke-width="3" stroke-linecap="round"/>')

    body = ground + tufts + "".join(arms) + "".join(f[0] for f in figs) + heart
    height_px = min(height_px, 452 * VIEW_H / width)      # never wider than the page content
    w_px = height_px * width / VIEW_H
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_px:.0f}" height="{height_px:.0f}" '
           f'viewBox="0 0 {width:.0f} {VIEW_H}" role="img" aria-label="A family of five holding hands">{body}</svg>')
    return svg, w_px
