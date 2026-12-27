"""Vector illustrations of each player, drawn as SVG, for the centre of their Sankey.

Each picture is a card with a building that fits the player (a shared terrace, a
flat, a semi, a bungalow, a mansion, a café, an office tower) and the people in
it. Being vector, they stay sharp at any size. `data_uri(key)` returns one ready
for a Plotly layout image.
"""
from __future__ import annotations

import base64
from functools import lru_cache

from .profiles import ALL_PROFILES, Business, Household

W, H = 240, 300
SKY, GROUND = "#eaf2fb", "#cfe3c2"
INK = "#2f2f2f"
SKIN = ["#f1c7a5", "#c68e63", "#8d5a3b", "#e8b58f"]
SHIRTS = ["#257de0", "#ec4647", "#00b894", "#f2a600", "#6a4ce2", "#f47230"]


def _rect(x, y, w, h, fill, rx=0, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" {extra}/>'


def _poly(points, fill):
    pts = " ".join(f"{x},{y}" for x, y in points)
    return f'<polygon points="{pts}" fill="{fill}"/>'


def _windows(x0, y0, cols, rows, w=18, h=20, gx=10, gy=12, fill="#fff7d6", frame="#ffffff"):
    out = []
    for r in range(rows):
        for c in range(cols):
            x, y = x0 + c * (w + gx), y0 + r * (h + gy)
            out.append(_rect(x - 2, y - 2, w + 4, h + 4, frame, 2))
            out.append(_rect(x, y, w, h, fill, 1))
            out.append(f'<line x1="{x + w / 2}" y1="{y}" x2="{x + w / 2}" y2="{y + h}" '
                       f'stroke="{frame}" stroke-width="2"/>')
    return "".join(out)


def _door(x, y, w=22, h=38, fill="#6b3d22"):
    return _rect(x, y, w, h, fill, 3) + f'<circle cx="{x + w - 5}" cy="{y + h / 2}" r="2" fill="#f2d16b"/>'


def _person(x, base, scale=1.0, i=0):
    """A simple figure standing on y=base, centred on x."""
    s = scale
    skin, shirt = SKIN[i % len(SKIN)], SHIRTS[i % len(SHIRTS)]
    return (
        f'<g transform="translate({x},{base}) scale({s})">'
        f'<rect x="-9" y="-30" width="7" height="30" rx="3" fill="#3b4a5a"/>'
        f'<rect x="2" y="-30" width="7" height="30" rx="3" fill="#3b4a5a"/>'
        f'<rect x="-13" y="-64" width="26" height="38" rx="10" fill="{shirt}"/>'
        f'<circle cx="0" cy="-76" r="12" fill="{skin}"/>'
        f'</g>')


def _people(h: Household, base: float, x0: float = 120.0) -> str:
    figs = [(1.0, i) for i in range(len(h.adults))] + [(0.62, 2 + i) for i in range(h.children)]
    gap = 34
    total = gap * (len(figs) - 1)
    return "".join(_person(x0 - total / 2 + gap * k, base, s, i) for k, (s, i) in enumerate(figs))


# ------------------------------------------------------------------ buildings
def _terrace(roof="#8b4a3c", wall="#d9a679", storeys=3):
    top = 270 - 46 * storeys - 20
    out = [_poly([(40, top + 10), (120, top - 40), (200, top + 10)], roof),
           _rect(50, top + 10, 140, 260 - top - 10, wall)]
    out.append(_windows(66, top + 26, 3, storeys - 1, gx=20, gy=26))
    out.append(_door(109, 222))
    return "".join(out)


def _semi(wall="#e6d3b3", roof="#5b6770", garden=True):
    out = [_poly([(30, 150), (120, 84), (210, 150)], roof), _rect(40, 150, 160, 110, wall)]
    out.append(_windows(58, 168, 2, 1, w=26, gx=94))
    out.append(_windows(58, 210, 1, 1, w=26) + _door(109, 222))
    if garden:
        out.append(f'<circle cx="214" cy="236" r="18" fill="#4f9b4a"/><rect x="211" y="246" '
                   f'width="6" height="16" fill="#6b4a2b"/>')
    return "".join(out)


def _flats(wall="#c9ccd6", floors=5, cols=3, x=50, w=140):
    top = 260 - floors * 34 - 10
    out = [_rect(x, top, w, 260 - top, wall, 3), _rect(x - 4, top - 6, w + 8, 8, "#8a8f9c", 2)]
    out.append(_windows(x + 16, top + 12, cols, floors - 1, w=20, h=20, gx=(w - 32 - 20 * cols) / (cols - 1),
                        gy=14))
    out.append(_door(x + w / 2 - 11, 222))
    return "".join(out)


def _bungalow():
    return (_poly([(30, 175), (120, 125), (210, 175)], "#a0522d") + _rect(40, 175, 160, 85, "#f0e2c4")
            + _windows(60, 192, 1, 1, w=30) + _windows(150, 192, 1, 1, w=30) + _door(109, 222)
            + '<circle cx="28" cy="240" r="10" fill="#e86f9a"/><circle cx="212" cy="242" r="9" '
              'fill="#f2a600"/>')


def _van(x=150, y=228):
    return (_rect(x, y, 70, 30, "#ffffff", 5, 'stroke="#8a8f9c" stroke-width="2"')
            + _rect(x + 48, y + 6, 18, 12, "#bfe0ff", 2)
            + f'<text x="{x + 6}" y="{y + 20}" font-size="10" font-family="sans-serif" '
              f'fill="#257de0" font-weight="700">PLUMB</text>'
            + f'<circle cx="{x + 15}" cy="{y + 32}" r="7" fill="{INK}"/>'
            + f'<circle cx="{x + 55}" cy="{y + 32}" r="7" fill="{INK}"/>')


def _detached():
    return (_poly([(20, 140), (120, 70), (220, 140)], "#3f4a55") + _rect(28, 140, 184, 120, "#f3efe6")
            + _windows(44, 156, 4, 1, w=24, gx=20) + _windows(44, 206, 1, 1, w=24)
            + _windows(172, 206, 1, 1, w=24) + _door(109, 222)
            + _rect(150, 80, 16, 30, "#8b4a3c"))


def _mansion():
    out = [_poly([(14, 130), (120, 76), (226, 130)], "#6b7a86"), _rect(20, 130, 200, 130, "#f6f1e4")]
    for cx in (70, 98, 142, 170):
        out.append(_rect(cx - 4, 140, 8, 120, "#ffffff", 0, 'stroke="#ddd6c4"'))
    out.append(_windows(28, 148, 1, 2, w=22, gy=30) + _windows(190, 148, 1, 2, w=22, gy=30))
    out.append(_door(108, 214, 24, 46, "#2f4a3a"))
    out.append('<rect x="20" y="258" width="200" height="6" fill="#cbbf9f"/>')
    return "".join(out)


def _villa_and_lets():
    return (_flats("#d8c3a5", floors=4, cols=2, x=128, w=90)
            + _poly([(16, 168), (72, 126), (128, 168)], "#a0522d") + _rect(22, 168, 100, 92, "#f3e6cc")
            + _windows(36, 182, 2, 1, w=22, gx=28) + _door(61, 222)
            + '<text x="150" y="96" font-size="16" font-family="sans-serif" fill="#8a5a00" '
              'font-weight="700">TO LET</text>')


def _cafe():
    stripes = "".join(_rect(40 + i * 20, 112, 20, 30, "#ec4647" if i % 2 == 0 else "#ffffff")
                      for i in range(8))
    return (_rect(34, 70, 172, 190, "#3f6e5a", 3) + _rect(34, 70, 172, 34, "#2f5446", 3)
            + '<text x="120" y="94" text-anchor="middle" font-size="18" font-family="Georgia, serif" '
              'fill="#f6e7c1" font-style="italic">Café</text>'
            + stripes + _poly([(40, 142), (200, 142), (200, 148), (40, 148)], "#c63b3b")
            + _rect(48, 160, 88, 70, "#fff3d6", 3) + _door(156, 192, 30, 68, "#2f5446")
            + '<circle cx="76" cy="206" r="9" fill="#7a4a2b"/><rect x="62" y="216" width="28" '
              'height="5" rx="2" fill="#a77b4f"/><circle cx="110" cy="206" r="9" fill="#7a4a2b"/>')


def _tower():
    out = [_rect(34, 110, 56, 150, "#9db8d6", 2), _rect(100, 40, 76, 220, "#5f86b5", 2),
           _rect(184, 140, 40, 120, "#b8cbe0", 2)]
    for x0, y0, cols, rows, w in [(40, 120, 3, 9, 12), (108, 52, 4, 14, 12), (190, 150, 2, 7, 10)]:
        for r in range(rows):
            for c in range(cols):
                out.append(_rect(x0 + c * (w + 5), y0 + r * 15, w, 8, "#e8f2ff", 1))
    out.append(_rect(128, 22, 20, 18, "#4a6f9a"))
    out.append('<text x="138" y="36" text-anchor="middle" font-size="12" '
               'font-family="sans-serif" fill="#ffffff" font-weight="700">PLC</text>')
    return "".join(out)


def _government():
    """Placeholder: a classical public building with a flag."""
    cols = "".join(_rect(52 + i * 28, 150, 12, 100, "#ffffff", 1, 'stroke="#d8d2c2"')
                   for i in range(6))
    return (_rect(118, 34, 3, 60, "#6b6b6b") + _rect(121, 36, 30, 18, "#257de0")
            + _rect(121, 42, 30, 6, "#ec4647")
            + _poly([(30, 140), (120, 92), (210, 140)], "#e9e3d3")
            + _rect(30, 138, 180, 12, "#d8d2c2") + _rect(40, 150, 160, 100, "#efe9da") + cols
            + _rect(30, 248, 180, 8, "#d8d2c2") + _rect(22, 256, 196, 6, "#c9c1ad")
            + '<circle cx="120" cy="118" r="10" fill="#f2a600"/>')


SCENES = {
    "government": _government,
    "shared_house": lambda: _terrace("#8b4a3c", "#c98d5f", 4),
    "young_couple": lambda: _flats("#cfd5e2", floors=6, cols=3),
    "single_parent": lambda: _terrace("#6b4c3b", "#e0b98f", 2),
    "family": lambda: _semi(),
    "tradesperson": lambda: _semi("#efe0c8", "#7a5240", garden=False) + _van(),
    "professional": _detached,
    "long_term_sick": lambda: _flats("#b9b4ab", floors=6, cols=4, x=40, w=160),
    "pensioners": _bungalow,
    "wealthy_retiree": _villa_and_lets,
    "ceo": _mansion,
    "cafe": _cafe,
    "multinational": _tower,
}


@lru_cache(maxsize=None)
def svg(key: str, card: bool = True, aspect: float = W / H) -> str:
    """The player's scene. card=False drops the rounded frame (for the chart panel) and
    stretches the sky to the width/height `aspect` given."""
    prof = ALL_PROFILES.get(key)
    body = SCENES[key]()
    if prof is None:
        people = ""
    elif isinstance(prof, Household):
        people = _people(prof, 292, 92.0 if key == "tradesperson" else 120.0)
    elif key == "cafe":
        people = _person(70, 292, 0.95, 0) + _person(110, 292, 0.95, 3) + _person(150, 292, 0.95, 4)
    else:
        people = "".join(_person(30 + 30 * i, 292, 0.8, i) for i in range(7))
    sun = '<circle cx="34" cy="36" r="16" fill="#ffd56b"/>'
    scene = (f'{_rect(0, 0, W, H, SKY)}{sun}'
             f'{_rect(0, 260, W, 40, GROUND)}{body}{people}')
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W * 2}" '
            f'height="{H * 2}">')
    if not card:
        # Taller than wide panels: extend the sky upwards so the scene stays on the floor.
        extra = max(0.0, W / max(aspect, 0.05) - H)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 {-extra:.1f} {W} {H + extra:.1f}" '
                f'width="{W * 2}" height="{(H + extra) * 2:.0f}">'
                f'{_rect(0, -extra, W, extra + 1, SKY)}{scene.replace(sun, "")}'
                f'<circle cx="34" cy="{36 - extra:.1f}" r="16" fill="#ffd56b"/></svg>')
    return (f'{head}<defs><clipPath id="c"><rect width="{W}" height="{H}" rx="22"/></clipPath></defs>'
            f'<g clip-path="url(#c)">{scene}</g>'
            f'<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" rx="21" fill="none" '
            f'stroke="#4a4a4a" stroke-width="3"/></svg>')


def data_uri(key: str, card: bool = True, aspect: float = W / H) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(
        svg(key, card, round(aspect, 2)).encode()).decode()


ASPECT = W / H


@lru_cache(maxsize=None)
def panel_uri(fill: str = SKY, stroke: str = "#4a4a4a") -> str:
    """A plain panel, stretched behind a player's picture to cover the central node."""
    svg_ = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" '
            f'preserveAspectRatio="none" width="100" height="100">'
            f'<rect x="1" y="0.5" width="98" height="99" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="2" vector-effect="non-scaling-stroke"/></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg_.encode()).decode()
