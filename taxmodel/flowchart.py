"""Flow charts with a round picture at the centre: money in → circle → money out.

Plotly's Sankey makes every node as tall as the money through it, so a central
node would be as tall as the whole chart. Here the ribbons are drawn directly as
filled Bézier shapes. The bars on each side are stacked with gaps between them,
and each ribbon squeezes into (or out of) the circle, which holds a picture.

The same drawing serves a player (household or business) and the government.
Coordinates: x from 0 to 100 across the chart, y upwards in px. The circle is sized in
px, so it stays round at any chart width.
"""
from __future__ import annotations

import base64
import textwrap
from dataclasses import dataclass
from functools import lru_cache

import plotly.graph_objects as go

from . import accounts as A
from . import graphics
from . import simple as S
from .accounts import Account
from .charts import COLOURS, _group_spending, _rgba, money
from .economy import Budget

ASSUMED_WIDTH = 760      # px; default chart width, used to wrap labels
LINE_PX = 13             # height of one line of label text
X_IN, X_C, X_OUT = 0.5, 50.0, 99.5
BAR = 1.4                # bar width, % of the chart
GAP = 5.0                # px between bars
EDGE = 6.0               # px above and below the bars
FUNNEL = 0.8             # share of the circle's diameter the ribbons squeeze into


@dataclass
class Side:
    """One bar on the left or right."""
    label: str
    value: float
    colour: str
    hover: str = ""


@lru_cache(maxsize=None)
def round_picture(key: str) -> str:
    """A scene from graphics.py cropped to a circle, as a data URI."""
    inner = graphics.svg(key, card=False)
    body = inner[inner.index(">") + 1: inner.rindex("</svg>")]
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-5 45 250 250" width="500" '
           'height="500"><defs><clipPath id="r"><circle cx="120" cy="170" r="125"/></clipPath>'
           f'</defs><g clip-path="url(#r)">'
           f'<rect x="-10" y="40" width="260" height="260" fill="{graphics.SKY}"/>'
           f'<rect x="-10" y="260" width="260" height="40" fill="{graphics.GROUND}"/>'
           f'{body}</g></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def _bezier(p0, p1, n=24):
    (x0, y0), (x1, y1) = p0, p1
    xm = (x0 + x1) / 2
    pts = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
        pts.append((a * x0 + (b + c) * xm + d * x1, (a + b) * y0 + (c + d) * y1))
    return pts


def _tint(hex_colour: str, amount: float) -> str:
    """Mix a colour with white: 0 leaves it alone, 1 is white."""
    h = hex_colour.lstrip("#")
    return "#" + "".join(f"{round(c + (255 - c) * amount):02x}"
                         for c in (int(h[i:i + 2], 16) for i in (0, 2, 4)))


def _shades(sides: list["Side"]) -> list["Side"]:
    """Give neighbours that share a colour lighter and lighter shades of it."""
    seen: dict[str, int] = {}
    for s in sides:
        n = seen.get(s.colour, 0)
        seen[s.colour] = n + 1
        s.colour = _tint(s.colour, (0.0, 0.25, 0.42, 0.14, 0.33)[n % 5])
    return sides


def _shape(fig, xs, ys, colour, hover):
    fig.add_scatter(x=xs, y=ys, fill="toself", mode="lines", line=dict(width=0),
                    fillcolor=colour, hoveron="fills", text=hover, hoverinfo="text",
                    showlegend=False)


def _ribbon(fig, x0, t0, b0, x1, t1, b1, colour, hover):
    if t0 - b0 <= 1e-6:
        return
    upper = _bezier((x0, t0), (x1, t1))
    lower = _bezier((x0, b0), (x1, b1))[::-1]
    pts = upper + lower + upper[:1]
    _shape(fig, [p[0] for p in pts], [p[1] for p in pts], _rgba(colour, 0.38), hover)


def _spread(centres: list[float], heights: list[float], lo: float, hi: float) -> list[float]:
    """Nudge labels (listed top to bottom) apart so that none overlap, staying within lo..hi."""
    ys = list(centres)
    top = hi
    for i, h in enumerate(heights):                       # push down
        ys[i] = min(ys[i], top - h / 2)
        top = ys[i] - h / 2
    bottom = lo
    for i in range(len(ys) - 1, -1, -1):                  # push back up off the floor
        ys[i] = max(ys[i], bottom + heights[i] / 2)
        bottom = ys[i] + heights[i] / 2
    return ys


def hub_flow(inflows: list[Side], outflows: list[Side], picture: str, badge: str,
             centre_label: str, unit: str = "£", height: int = 620,
             width: int = ASSUMED_WIDTH) -> go.Figure:
    """Bars on the left flow into a circle with `picture` (a scene key), then out to the right.

    The chart fills whatever width it is given. `width` is the narrowest it is likely to be
    shown, in px: labels wrap to suit it."""
    fig = go.Figure()
    cols = [[s.value for s in inflows], [s.value for s in outflows]]
    scale = min((height - 2 * EDGE - GAP * (len(c) - 1)) / sum(c) for c in cols if sum(c) > 0)
    r = min(110.0, height * 0.185)
    cy = height / 2

    def room(dy: float) -> int:
        """Characters that fit beside the circle, `dy` px above or below its centre."""
        clear = max(0.0, (r + 10) ** 2 - dy ** 2) ** 0.5
        return max(12, int((width / 2 - max(clear, 40) - 0.02 * width - 12) / 5.7))

    def side(items, x_bar, label_x, align, into):
        total = sum(s.value for s in items)
        span = total * scale + GAP * (len(items) - 1)
        y = cy + span / 2
        funnel = min(2 * r * FUNNEL, total * scale)
        squeeze = funnel / (total * scale) if total else 1.0
        yc = cy + funnel / 2
        texts, centres = [], []
        for s in items:
            h = s.value * scale
            hover = s.hover or f"{s.label}: {money(s.value, unit)}"
            hc = h * squeeze
            if into:
                _ribbon(fig, x_bar + BAR, y, y - h, X_C, yc, yc - hc, s.colour, hover)
            else:
                _ribbon(fig, X_C, yc, yc - hc, x_bar, y, y - h, s.colour, hover)
            _shape(fig, [x_bar, x_bar + BAR, x_bar + BAR, x_bar, x_bar],
                   [y, y, y - h, y - h, y], s.colour, hover)
            # a no-break space keeps the amount with the last word of the label
            texts.append(textwrap.wrap(f"{s.label}\u00a0 {money(s.value, unit)}",
                                       room(y - h / 2 - cy)))
            centres.append(y - h / 2)
            y -= h + GAP
            yc -= hc
        heights = [len(t) * LINE_PX + 1 for t in texts]
        for t, ly in zip(texts, _spread(centres, heights, 0.0, height)):
            fig.add_annotation(x=label_x, y=ly, text="<br>".join(t), showarrow=False,
                               font=dict(size=11), xanchor=align, align=align,
                               yanchor="middle", bgcolor="rgba(255,255,255,0.6)", borderpad=0)

    side(inflows, X_IN, X_IN + BAR + 0.6, "left", True)
    side(outflows, X_OUT - BAR, X_OUT - BAR - 0.6, "right", False)

    # The centre: picture in a circle, emoji badge, label beneath. Sizes are in px, so the
    # circle stays round however wide the chart is.
    def circle(dx, dy, radius, **style):
        fig.add_shape(type="circle", xref="x", yref="y", xsizemode="pixel", ysizemode="pixel",
                      xanchor=X_C, yanchor=cy, x0=dx - radius, x1=dx + radius,
                      y0=dy - radius, y1=dy + radius, layer="above", **style)

    fig.add_layout_image(source=round_picture(picture), xref="x", yref="y", x=X_C, y=cy,
                         xanchor="center", yanchor="middle", sizex=100, sizey=2 * r,
                         sizing="contain", layer="above")
    circle(0, 0, r, line=dict(color=COLOURS["hub"], width=3))
    off, rb = r * 0.74, max(13.0, r * 0.27)
    circle(off, off, rb, fillcolor="#ffffff", line=dict(color=COLOURS["hub"], width=2))
    fig.add_annotation(x=X_C, y=cy, xshift=off, yshift=off, text=badge, showarrow=False,
                       font=dict(size=round(rb * 1.05)), yanchor="middle")
    fig.add_annotation(x=X_C, y=cy - r - 5, showarrow=False, yanchor="top",
                       text=centre_label, font=dict(size=12, color=COLOURS["hub"]),
                       bgcolor="rgba(255,255,255,0.8)", borderpad=0)
    fig.update_layout(
        height=height, margin=dict(l=0, r=0, t=0, b=0), plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)", hovermode="closest", showlegend=False,
        xaxis=dict(range=[0, 100], visible=False, fixedrange=True),
        yaxis=dict(range=[0, height], visible=False, fixedrange=True))
    return fig


# ------------------------------------------------------------------- players
def player_flow(acc: Account, height: int = 620, width: int = ASSUMED_WIDTH) -> go.Figure:
    """A player's money. Flows that contain tax (living costs, say) are split into
    the part that pays for the thing and the tax inside it, shown in its bucket colour."""
    prof = acc.profile
    hub = "Business income" if prof.kind == "business" else "Household income"
    ins = [Side(f.label, f.amount, COLOURS[f.kind]) for f in acc.inflows if f.amount > 0.5]
    outs: list[Side] = []
    for f in _group_spending(acc.outflows):
        parts = "".join(f"<br>  {p.label}: {money(p.amount)}" for p in getattr(f, "parts", []))
        if f.kind == A.TAX:
            for k, v in f.taxes.items():
                outs.append(Side(f.label, v, COLOURS[S.BUCKET_OF[k]],
                                 f"{f.label}: {money(v)}<br>{S.BUCKET_OF[k]}"))
            continue
        net = f.amount - f.tax
        if net > 0.5:
            label = f"{f.label} (before tax)" if f.tax > 0.5 else f.label
            outs.append(Side(label, net, COLOURS[f.kind], f"{label}: {money(net)}{parts}"))
        taxes = {k: v for k, v in f.taxes.items() if v > 0.5}
        if len(taxes) > 1 and {S.BUCKET_OF[k] for k in taxes} == {S.CONSUMPTION_B}:
            v = sum(taxes.values())         # today's VAT and duties: one bar, split on hover
            name = f"VAT & duties in {f.label.lower()}"
            split = "".join(f"<br>  {k}: {money(x)}" for k, x in taxes.items())
            outs.append(Side(name, v, COLOURS[S.CONSUMPTION_B],
                             f"{name}: {money(v)}<br>{S.CONSUMPTION_B}{split}"))
            taxes = {}
        for k, v in taxes.items():
            if v > 0.5:
                name = f"{k} in {f.label.lower()}"
                outs.append(Side(name, v, COLOURS[S.BUCKET_OF[k]],
                                 f"{name}: {money(v)}<br>{S.BUCKET_OF[k]}"))
    return hub_flow(_shades(ins), _shades(outs), prof.key, prof.icon,
                    f"{hub}<br><b>{money(acc.total_in)}</b>", height=height,
                    width=width)


# ---------------------------------------------------------------- government
# Lines drawn together, to keep the chart short enough to read. Hover lists the parts.
RECEIPT_GROUPS = [
    ("Income & capital gains tax", ["Income tax", "Capital gains tax"]),
    ("National Insurance", ["NI (employee & self-employed)", "NI (employer)"]),
    ("Fuel, alcohol & tobacco duty", ["Fuel duty", "Alcohol & tobacco duty"]),
    ("Stamp duty & inheritance tax", ["Stamp duties", "Inheritance tax"]),
]
SPENDING_GROUPS = [          # (label, colour role, lines), in drawing order
    ("Universal basic income", A.UBI, ["Universal Basic Income"]),
    ("Pensions", A.BENEFIT, ["State pension & pensioner benefits"]),
    ("Other benefits", A.BENEFIT, ["Universal Credit & working-age benefits",
                                   "Disability & incapacity benefits", "Child benefit"]),
    ("Health & social care", "public", ["Health (NHS)", "Social care"]),
    ("Education", "public", ["Education"]),
    ("Defence, police & justice", "public", ["Defence", "Police, courts & prisons"]),
    ("Transport, housing & industry", "public", ["Transport", "Housing & environment",
                                                 "Industry, farming & jobs"]),
    ("Administration & other", "public", ["Government admin & international",
                                          "Culture, sport & other",
                                          "Public sector pensions & other"]),
    ("Debt interest", "debt", ["Debt interest"]),
]


def government_flow(b: Budget, base: Budget | None = None, height: int = 640,
                    width: int = ASSUMED_WIDTH) -> go.Figure:
    """Receipts (blue, shaded by bucket) → government → spending, with small lines grouped."""
    base = base or S.TODAY

    def delta(now, was):
        d = now - was
        return "" if abs(d) < 0.05 else f"<br>vs today: {'+' if d > 0 else '−'}{money(abs(d), '£bn')}"

    def group(label, lines, now, was, colour, note=""):
        v = sum(now.get(x, 0.0) for x in lines)
        parts = [x for x in lines if now.get(x, 0.0) > 0.05]
        detail = "".join(f"<br>  {x}: {money(now[x], '£bn')}" for x in parts) if len(parts) > 1 else ""
        return Side(label, v, colour, f"{label}: {money(v, '£bn')}{note}"
                    f"{delta(v, sum(was.get(x, 0.0) for x in lines))}{detail}")

    grouped = {x for _, lines in RECEIPT_GROUPS for x in lines}
    simplified = not grouped & set(b.receipts) - {"Income tax"}
    receipt_groups = ([] if simplified else RECEIPT_GROUPS)
    done = {x for _, lines in receipt_groups for x in lines}
    receipt_groups = receipt_groups + [(x, [x]) for x in b.receipts if x not in done]
    ins = []
    for label, lines in receipt_groups:
        bucket = S.BUCKET_OF[next(x for x in lines if x in b.receipts)]
        ins.append((S.BUCKETS.index(bucket),
                    group(label, lines, b.receipts, base.receipts, COLOURS[bucket], f"<br>{bucket}")))
    ins = [s for _, s in sorted(ins, key=lambda p: (p[0], -p[1].value)) if s.value > 0.05]
    if b.borrowing > 0:
        ins.append(Side("Borrowing", b.borrowing, COLOURS["borrow"],
                        f"Borrowing: {money(b.borrowing, '£bn')}{delta(b.borrowing, base.borrowing)}"))

    listed = {x for _, _, lines in SPENDING_GROUPS for x in lines}
    assert set(b.spending) <= listed, set(b.spending) - listed   # nothing left off the chart
    outs = [group(label, lines, b.spending, base.spending, COLOURS[role])
            for label, role, lines in SPENDING_GROUPS]
    outs = [s for s in outs if s.value > 0.05]
    if b.borrowing < 0:
        outs.append(Side("Surplus (debt repaid)", -b.borrowing, COLOURS[A.SAVINGS]))
    return hub_flow(_shades(ins), _shades(outs), "government", "🏛️",
                    f"Government<br><b>{money(b.total_spending, '£bn')}</b>", unit="£bn",
                    height=height, width=width)
