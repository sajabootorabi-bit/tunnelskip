"""Generate every TunnelSkip logo/icon asset from one geometric definition.

Geometry (units, origin = shared centre of both arcs, y down):
  - tunnel:  semicircle + vertical legs, constant stroke W
  - route:   semicircle arc concentric with the tunnel (constant GAP), which
             leaves the circle tangentially at exactly 45 degrees
  - head:    right isosceles triangle, so its two short edges are exactly
             horizontal/vertical and stay crisp on the pixel grid

Usage:  pip install resvg_py pillow && python tools/make_icons.py
"""
import io
import math
import os

import resvg_py
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
INK, WHITE = "#0B1220", "#FFFFFF"
STATES = {"green": "#22C55E", "gray": "#7C889C", "red": "#F0475B"}


def mark(route, tunnel, inner, w, gap, leg, head, tip_x):
    """Return (svg fragment, bbox)."""
    r1 = inner + w / 2                 # tunnel centreline
    r2 = inner + w + gap + w / 2       # route centreline, concentric
    k = r2 / math.sqrt(2)              # 45 degree tangent point (k, -k)
    tip_y = tip_x - 2 * k              # the tangent line is y = x - 2k
    mx, my = tip_x - head / 2, tip_y - head / 2   # middle of the head's base
    rj = 5                             # tiny corner rounding on the head
    f = lambda v: f"{v:.3f}".rstrip("0").rstrip(".")
    svg = (
        f'<path d="M{f(-r1)} {f(leg)}V0A{f(r1)} {f(r1)} 0 0 1 {f(r1)} 0V{f(leg)}" '
        f'fill="none" stroke="{tunnel}" stroke-width="{f(w)}"/>'
        f'<path d="M{f(-r2)} {f(leg)}V0A{f(r2)} {f(r2)} 0 0 1 {f(k)} {f(-k)}L{f(mx + 4)} {f(my + 4)}" '
        f'fill="none" stroke="{route}" stroke-width="{f(w)}"/>'
        f'<path d="M{f(tip_x - rj)} {f(tip_y - rj)}H{f(tip_x - head + 2.414 * rj)}L{f(tip_x - rj)} {f(tip_y - head + 2.414 * rj)}Z" '
        f'fill="{route}" stroke="{route}" stroke-width="{2 * rj}" stroke-linejoin="round"/>'
    )
    return svg, (-r2 - w / 2, -r2 - w / 2, tip_x, leg)


REGULAR = dict(inner=66, w=54, gap=28, leg=128, head=120, tip_x=262)
# Optical size for <= 32 px: heavier strokes, wider gap, bigger head.
SMALL = dict(inner=50, w=66, gap=36, leg=126, head=124, tip_x=276)


def svg(route=STATES["green"], tunnel=WHITE, spec=REGULAR, tile=True, fill=0.72, radius=112):
    body, (x0, y0, x1, y1) = mark(route, tunnel, **spec)
    s = 512 * fill / max(x1 - x0, y1 - y0)
    tx, ty = 256 - s * (x0 + x1) / 2, 256 - s * (y0 + y1) / 2
    bg = f'<rect width="512" height="512" rx="{radius}" fill="{INK}"/>' if tile else ""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="TunnelSkip">'
        f'{bg}<g transform="translate({tx:.3f} {ty:.3f}) scale({s:.5f})">{body}</g></svg>\n'
    )


def png(source, size):
    big = Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=source, width=size * 4, height=size * 4))))
    return big.convert("RGBA").resize((size, size), Image.LANCZOS)


def main():
    os.makedirs(OUT, exist_ok=True)
    small = dict(spec=SMALL, fill=0.86, radius=96)
    for name, src in {
        "logo.svg": svg(),
        "logo-mark-dark-bg.svg": svg(tile=False, fill=0.96),
        "logo-mark-light-bg.svg": svg(tile=False, fill=0.96, tunnel=INK, route="#16A34A"),
        "logo-small.svg": svg(**small),
    }.items():
        with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(src)

    png(svg(), 512).save(os.path.join(OUT, "logo.png"))
    for state, color in STATES.items():
        png(svg(route=color, **small), 64).save(os.path.join(OUT, f"tray_{state}.png"))

    frames = [png(svg(**small) if s <= 32 else svg(), s) for s in (16, 20, 24, 32, 48, 64, 128, 256)]
    frames[-1].save(os.path.join(OUT, "icon.ico"), sizes=[f.size for f in frames], append_images=frames[:-1])


if __name__ == "__main__":
    main()
