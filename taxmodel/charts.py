"""Plotly figures: Sankey diagrams for a household/business and for government."""
from __future__ import annotations

import textwrap

import plotly.graph_objects as go

from . import accounts as A
from .accounts import Account
from .economy import PAYER_SPLIT, RECIPIENT_SPLIT, Budget, budget, recipients
from .policy import BASELINE

# One colour family per *role* of money, used everywhere in the app:
#   green = income for people, blue = tax, red = spending, yellow = what is left over,
#   purple = debt interest, grey = borrowing.
COLOURS = {
    A.INCOME: "#1e7d3c",     # earned income - dark green
    A.BENEFIT: "#5fb760",    # pensions and benefits - mid green
    A.UBI: "#a5c93a",        # UBI - lime green
    A.PAY: "#1e7d3c",        # wages a business pays: income for its staff
    A.TAX: "#1d4e9e",        # tax - blue
    A.HOUSING: "#a32a2a",    # rent / mortgage - dark red
    A.SPEND: "#e0584f",      # goods & services - red
    A.SUPPLIER: "#e0584f",
    A.SAVINGS: "#f2a600",    # savings / profit - yellow
    A.PROFIT: "#f2a600",
    A.SHORTFALL: "#9c9c9c",  # grey
    "hub": "#4a4a4a",
    "gov": "#1d4e9e",
    "public": "#e0584f",     # public services
    "debt": "#7a4cc4",       # debt interest - purple
    "borrow": "#9c9c9c",
}
DESTINATION_KIND = {
    "Government": "gov", "Savings": A.SAVINGS, "Landlord": A.HOUSING, "Mortgage lender": A.HOUSING,
    "Shops & services": A.SPEND, "Other businesses": A.SUPPLIER, "Staff households": A.PAY,
    "Overseas group": A.SUPPLIER, "Reinvestment": A.PROFIT, "Owner": A.PROFIT,
    "Shareholders": A.PROFIT,
}


def money(x: float, unit: str = "£") -> str:
    """£1,234 / £1.2m / £1.2bn. `unit='£bn'` means x is already in billions."""
    if x < 0:
        return "−" + money(-x, unit)
    if unit == "£bn":
        return f"£{x:,.0f}bn" if abs(x) >= 10 else f"£{x:,.1f}bn"
    ax = abs(x)
    if ax >= 1e9:
        return f"£{x / 1e9:,.2f}bn"
    if ax >= 1e6:
        return f"£{x / 1e6:,.1f}m"
    return f"£{x:,.0f}"


def _rgba(hex_colour: str, alpha: float) -> str:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


class _Sankey:
    """Small helper to accumulate nodes and links by name."""

    def __init__(self, unit: str = "£"):
        self.unit = unit
        self.nodes: dict[str, int] = {}
        self.node_colour: list[str] = []
        self.node_value: dict[str, float] = {}
        self.node_hover: dict[str, str] = {}
        self.src, self.tgt, self.val, self.link_colour, self.link_hover = [], [], [], [], []

    def node(self, name: str, kind: str, hover: str = "") -> int:
        if name not in self.nodes:
            self.nodes[name] = len(self.nodes)
            self.node_colour.append(COLOURS[kind])
            self.node_value[name] = 0.0
        if hover:
            self.node_hover[name] = hover
        return self.nodes[name]

    def link(self, a: str, b: str, value: float, kind: str, hover: str = ""):
        if value <= 0:
            return
        self.src.append(self.nodes[a])
        self.tgt.append(self.nodes[b])
        self.val.append(value)
        self.link_colour.append(_rgba(COLOURS[kind], 0.38))
        self.link_hover.append(hover or f"{a} → {b}: {money(value, self.unit)}")

    @staticmethod
    def _positions(names, size, columns: dict[str, float], pad: float = 0.025) -> dict:
        """Pin each node to a column x, stacking nodes top-down within the column.

        Fixed columns leave room for labels, which Plotly draws to the right of
        a node except in the last column.
        """
        by_col: dict[float, list[int]] = {}
        for i, n in enumerate(names):
            by_col.setdefault(columns[n], []).append(i)
        biggest = max(sum(size[i] for i in idx) + 1e-9 for idx in by_col.values())
        most = max(len(idx) for idx in by_col.values())
        scale = (1 - pad * most) / biggest
        xs, ys, hs = [0.0] * len(names), [0.0] * len(names), [0.0] * len(names)
        for x, idx in by_col.items():
            y = 0.005
            for i in idx:
                h = size[i] * scale
                xs[i], ys[i], hs[i] = x, min(0.995, y + h / 2), h
                y += h + pad
        return {"x": xs, "y": ys, "h": hs}

    def figure(self, title: str = "", height: int = 560, columns: dict | None = None) -> go.Figure:
        names = list(self.nodes)
        # A node's size is the larger of what flows in and out of it.
        ins = [0.0] * len(names)
        outs = [0.0] * len(names)
        for s, t, v in zip(self.src, self.tgt, self.val):
            outs[s] += v
            ins[t] += v
        size = [max(i, o) for i, o in zip(ins, outs)]
        hidden = getattr(self, "hidden", set())
        labels = ["" if n in hidden else f"{n}  {money(v, self.unit)}" for n, v in zip(names, size)]
        hover = [self.node_hover.get(n, f"{n}: {money(v, self.unit)}") for n, v in zip(names, size)]
        node = dict(label=labels, color=self.node_colour, pad=14, thickness=16,
                    line=dict(width=0), customdata=hover,
                    hovertemplate="%{customdata}<extra></extra>")
        self.geom = {}
        if columns:
            pos = self._positions(names, size, columns)
            node.update(x=pos["x"], y=pos["y"])
            self.geom = {n: (pos["x"][i], pos["y"][i], pos["h"][i]) for i, n in enumerate(names)}
        fig = go.Figure(go.Sankey(
            arrangement="snap",
            valueformat=",.0f",
            node=node,
            link=dict(source=self.src, target=self.tgt, value=self.val,
                      color=self.link_colour, customdata=self.link_hover,
                      hovertemplate="%{customdata}<extra></extra>"),
        ))
        fig.update_layout(title=dict(text=title, font=dict(size=15)), height=height,
                          margin=dict(l=8, r=8, t=40 if title else 8, b=8), font=dict(size=12))
        return fig


# ------------------------------------------------------------ profile Sankey
def account_sankey(acc: Account, *, show_employer_ni: bool = False,
                   follow_tax: Budget | None = None, height: int = 600) -> go.Figure:
    """Money in → the household/business → where it goes → who receives it.

    follow_tax: pass a Budget to carry the tax on into public spending lines.
    """
    is_business = acc.profile.kind == "business"
    hub = "Business income" if is_business else "Household income"
    sk = _Sankey()
    sk.node(hub, "hub")

    inflows = list(acc.inflows)
    outflows = list(acc.outflows)
    if show_employer_ni and acc.hidden_employer_ni > 0.5:
        inflows.insert(0, A.Flow("Employer NI (paid on top of salary)", acc.hidden_employer_ni,
                                 A.INCOME))
        outflows.insert(0, A.Flow("Employer NI", acc.hidden_employer_ni, A.TAX,
                                  {"NI (employer)": acc.hidden_employer_ni}, "Government"))

    for f in inflows:
        sk.node(f.label, f.kind)
        sk.link(f.label, hub, f.amount, f.kind)

    for f in outflows:
        tax_note = ""
        if f.taxes and f.kind != A.TAX:
            parts = ", ".join(f"{k} {money(v)}" for k, v in f.taxes.items())
            tax_note = f"<br>of which tax: {parts}"
        sk.node(f.label, f.kind, f"{f.label}: {money(f.amount)}{tax_note}")
        sk.link(hub, f.label, f.amount, f.kind)
        tax = f.tax
        if tax > 0:
            sk.node("Government", "gov")
            for k, v in f.taxes.items():
                sk.link(f.label, "Government", v, A.TAX, f"{k} in {f.label}: {money(v)}")
        rest = f.amount - tax
        if rest > 0.5 and f.destination:
            dest = f.destination
            sk.node(dest, DESTINATION_KIND.get(dest, A.SPEND))
            kind = f.kind if f.kind != A.TAX else A.SPEND
            sk.link(f.label, dest, rest, kind)

    if follow_tax is not None and "Government" in sk.nodes:
        total_tax = sum(v for f in outflows for v in f.taxes.values())
        spend = follow_tax.spending
        total = sum(spend.values())
        for line, amount in sorted(spend.items(), key=lambda kv: -kv[1]):
            share = total_tax * amount / total
            sk.node(line, "public", f"{line}: {money(share)} of this tax "
                                    f"({amount / total:.0%} of public spending)")
            sk.link("Government", line, share, "public")

    # Columns: sources | the household | where it goes | who gets it | (public spending)
    xs = [0.001, 0.2, 0.46, 0.999] if follow_tax is None else [0.001, 0.14, 0.36, 0.6, 0.999]
    in_names = {f.label for f in inflows}
    out_names = {f.label for f in outflows}
    spend_names = set(follow_tax.spending) if follow_tax is not None else set()
    columns = {}
    for n in sk.nodes:
        if n in in_names:
            columns[n] = xs[0]
        elif n == hub:
            columns[n] = xs[1]
        elif n in out_names:
            columns[n] = xs[2]
        elif n in spend_names:
            columns[n] = xs[4]
        else:
            columns[n] = xs[3]
    return sk.figure(height=height, columns=columns)


# --------------------------------------------------------- government Sankey
def budget_sankey(b: Budget, base: Budget | None = None, height: int = 640) -> go.Figure:
    base = base or budget(BASELINE)
    sk = _Sankey(unit="£bn")
    hub = "Government"
    sk.node(hub, "hub")

    def delta(name, now, table):
        was = table.get(name, 0.0)
        d = now - was
        return "" if abs(d) < 0.05 else f"<br>change: {'+' if d > 0 else '−'}{money(abs(d), '£bn')}"

    for line, v in sorted(b.receipts.items(), key=lambda kv: -kv[1]):
        sk.node(line, A.TAX, f"{line}: {money(v, '£bn')}{delta(line, v, base.receipts)}")
        sk.link(line, hub, v, A.TAX)
    if b.borrowing > 0:
        sk.node("Borrowing", "borrow",
                f"Borrowing: {money(b.borrowing, '£bn')}{delta('x', b.borrowing, {'x': base.borrowing})}")
        sk.link("Borrowing", hub, b.borrowing, "borrow")
    for line, v in sorted(b.spending.items(), key=lambda kv: -kv[1]):
        kind = A.UBI if line == "Universal Basic Income" else (
            A.BENEFIT if RECIPIENT_SPLIT[line].get("Households: cash benefits", 0) == 1 else "public")
        sk.node(line, kind, f"{line}: {money(v, '£bn')}{delta(line, v, base.spending)}")
        sk.link(hub, line, v, kind)
    if b.borrowing < 0:
        sk.node("Surplus (debt repaid)", A.SAVINGS)
        sk.link(hub, "Surplus (debt repaid)", -b.borrowing, A.SAVINGS)
    return sk.figure(height=height)


# ------------------------------------------------------------ circular flow
def circular_sankey(b: Budget, height: int = 760) -> go.Figure:
    """Households & businesses → taxes → government → spending → back to households & businesses."""
    sk = _Sankey(unit="£bn")
    payers = {"Households": A.INCOME, "Businesses": A.SPEND}
    for p, k in payers.items():
        sk.node(f"{p} pay", k)
    sk.node("Government", "hub")
    for line, v in sorted(b.receipts.items(), key=lambda kv: -kv[1]):
        sk.node(line, A.TAX)
        for payer, share in PAYER_SPLIT[line].items():
            sk.link(f"{payer} pay", line, v * share, payers[payer])
        sk.link(line, "Government", v, A.TAX)
    if b.borrowing > 0:
        sk.node("Borrowing", "borrow")
        sk.link("Borrowing", "Government", b.borrowing, "borrow")
    rec_kind = {"Households: cash benefits": A.BENEFIT, "Households: public sector pay": A.PAY,
                "Businesses: contracts & supplies": A.SPEND, "Lenders: debt interest": "borrow"}
    for line, v in sorted(b.spending.items(), key=lambda kv: -kv[1]):
        sk.node(line, "public")
        sk.link("Government", line, v, "public")
        for who, share in RECIPIENT_SPLIT[line].items():
            sk.node(f"→ {who}", rec_kind[who])
            sk.link(line, f"→ {who}", v * share, rec_kind[who])
    if b.borrowing < 0:
        sk.node("Surplus (debt repaid)", A.SAVINGS)
        sk.link("Government", "Surplus (debt repaid)", -b.borrowing, A.SAVINGS)
    return sk.figure(height=height)


def circular_summary(b: Budget) -> dict[str, float]:
    """Share of each £1 the government spends that lands with each group."""
    r = recipients(b)
    total = sum(r.values())
    return {k: v / total for k, v in r.items()}


# --------------------------------------------------------- winners & losers
GAIN, LOSS = "#1e7d3c", "#e0584f"     # more / less money for people


def change_bar(rows: list[dict], height: int = 420, compact: bool = False) -> go.Figure:
    """rows: dicts with 'name', 'change' (£/yr), 'pct' (of gross income).

    `compact` is for a narrow column: names wrap, and bars show the change as a share of
    income (so one very rich household does not flatten the rest) with the £ as the label.
    A row may give 'basis', the words for what 'pct' is a share of."""
    key = "pct" if compact else "change"
    rows = sorted(rows, key=lambda r: r[key])
    vals = [r[key] for r in rows]

    def amount(x):
        return f"£{x / 1e3:,.0f}k" if compact and 1e5 <= x < 1e6 else money(x)

    fig = go.Figure(go.Bar(
        x=vals,
        y=["<br>".join(textwrap.wrap(r["name"], 24)) if compact else r["name"] for r in rows],
        orientation="h", marker=dict(color=[GAIN if v >= 0 else LOSS for v in vals],
                                     cornerradius=4),
        text=[f"{'+' if r['change'] >= 0 else '−'}{amount(abs(r['change']))}"
              + ("" if compact else f" ({r['pct']:+.1%})") for r in rows],
        textposition="outside", cliponaxis=False,
        customdata=[[r["pct"], r["name"], r["change"], r.get("basis", "gross income")]
                    for r in rows],
        hovertemplate=("%{customdata[1]}<br>%{customdata[2]:+,.0f} £/yr (%{customdata[0]:+.1%} "
                       "of %{customdata[3]})<extra></extra>"),
    ))
    # Leave room either side of zero for the value labels drawn outside the bars.
    lo, hi = min(0.0, *vals), max(0.0, *vals)
    span = max(hi - lo, 0.01 if compact else 100.0)
    title = None if compact else "Change in money left over, £ per year"
    fig.update_layout(height=height, margin=dict(l=4, r=8, t=4, b=24), bargap=0.3,
                      xaxis=dict(title=title, zeroline=True,
                                 tickformat="+.0%" if compact else None,
                                 range=[lo - 0.6 * span if lo < 0 else -0.05 * span,
                                        hi + 0.6 * span if hi > 0 else 0.05 * span],
                                 zerolinecolor="#888", gridcolor="rgba(128,128,128,0.15)"),
                      yaxis=dict(automargin=True, tickfont=dict(size=11)))
    return fig


def band_chart(rows: list[dict], height: int = 380) -> go.Figure:
    labels = [money(r["income"]) for r in rows]
    gains = [r["net_gain"] for r in rows]
    fig = go.Figure(go.Bar(
        x=labels, y=gains, marker=dict(color=[GAIN if g >= 0 else LOSS for g in gains],
                                       cornerradius=4),
        customdata=[[r["adults_m"], r["ubi"], r["tax_change"]] for r in rows],
        hovertemplate=("Adults with income around %{x} (%{customdata[0]:.2f}m)<br>"
                       "UBI: %{customdata[1]:+,.0f}<br>Change in income taxes: %{customdata[2]:+,.0f}<br>"
                       "Net: %{y:+,.0f} £/yr<extra></extra>"),
    ))
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=10, b=40), bargap=0.3,
                      xaxis=dict(title="Adult's own income (typical value in band)", type="category"),
                      yaxis=dict(title="Net gain per adult, £/yr", zeroline=True, zerolinecolor="#888",
                                 gridcolor="rgba(128,128,128,0.15)"))
    return fig


# ================================================== three-bucket (simplified) views
from . import simple as S  # noqa: E402

BUCKET_COLOURS = {
    S.INCOME_B: "#1d4e9e",        # dark blue
    S.CONSUMPTION_B: "#3f8fe0",   # mid blue
    S.ASSETS_B: "#6cc3e8",        # light blue
    S.OTHER_B: "#a3b4c9",         # grey-blue
}
for _b, _c in BUCKET_COLOURS.items():
    COLOURS[_b] = _c


# Hover notes for inflows whose short label needs explaining.
INFLOW_NOTES = {
    "Pay": "includes what is paid as employer NI today, which becomes pay",
    "Employer NI": "paid by the employer on top of the salary: part of the cost of the job",
    "Dividends": "paid out of company profits that were already taxed",
}
LIVING = "Living costs"


def _group_spending(outflows: list) -> list:
    """Fold the spending lines (food, energy, leisure ...) into one 'Living costs' flow."""
    spend = [f for f in outflows if f.kind == A.SPEND]
    if len(spend) < 2:
        return outflows
    taxes: dict[str, float] = {}
    for f in spend:
        for k, v in f.taxes.items():
            taxes[k] = taxes.get(k, 0.0) + v
    merged = A.Flow(LIVING, sum(f.amount for f in spend), A.SPEND, taxes, "Shops & services")
    merged.parts = spend
    out, placed = [], False
    for f in outflows:
        if f.kind == A.SPEND:
            if not placed:
                out.append(merged)
                placed = True
        else:
            out.append(f)
    return out


def bucket_account_sankey(acc: Account, height: int = 600, group_spending: bool = True,
                          picture: bool = True) -> go.Figure:
    """Money in → the player → where it goes → who gets it.

    Each piece of tax runs to its bucket (income / consumption / assets), so the
    same chart reads the same way for today's system and the simplified one. The
    player itself is drawn as a picture panel that the money flows into and out of.
    """
    from . import graphics

    prof = acc.profile
    is_business = prof.kind == "business"
    hub = "Business income" if is_business else "Household income"
    outflows = _group_spending(acc.outflows) if group_spending else list(acc.outflows)
    sk = _Sankey()
    sk.node(hub, "hub")
    for f in acc.inflows:
        note = next((v for k, v in INFLOW_NOTES.items() if f.label.startswith(k)), "")
        sk.node(f.label, f.kind, f"{f.label}: {money(f.amount)}" + (f"<br>{note}" if note else ""))
        sk.link(f.label, hub, f.amount, f.kind)
    for f in outflows:
        note = ""
        for part in getattr(f, "parts", []):
            note += f"<br>  {part.label}: {money(part.amount)}"
        if f.taxes and f.kind != A.TAX:
            note += "<br>of which tax: " + ", ".join(f"{k} {money(v)}" for k, v in f.taxes.items())
        sk.node(f.label, f.kind, f"{f.label}: {money(f.amount)}{note}")
        sk.link(hub, f.label, f.amount, f.kind)
        for k, v in f.taxes.items():
            bucket = S.BUCKET_OF[k]
            sk.node(bucket, bucket)
            sk.link(f.label, bucket, v, bucket, f"{k} in {f.label}: {money(v)}")
        rest = f.amount - f.tax
        if rest > 0.5 and f.destination:
            dest = f.destination
            sk.node(dest, DESTINATION_KIND.get(dest, A.SPEND))
            sk.link(f.label, dest, rest, f.kind if f.kind != A.TAX else A.SPEND)

    xs = [0.001, 0.31, 0.585, 0.999] if picture else [0.001, 0.2, 0.46, 0.999]
    ins = {f.label for f in acc.inflows}
    outs = {f.label for f in outflows}
    columns = {n: xs[0] if n in ins else xs[1] if n == hub else xs[2] if n in outs else xs[3]
               for n in sk.nodes}
    # Order the last column by where its money comes from (weighted mean position
    # of its sources), so that links cross as little as possible.
    names = list(sk.nodes)
    pos: dict[str, list[float]] = {}
    for s_, t_, v in zip(sk.src, sk.tgt, sk.val):
        if columns[names[t_]] == xs[3]:
            acc_ = pos.setdefault(names[t_], [0.0, 0.0])
            acc_[0] += s_ * v
            acc_[1] += v
    last = sorted((n for n in names if columns[n] == xs[3]),
                  key=lambda n: pos[n][0] / pos[n][1] if n in pos and pos[n][1] else 1e9)
    others = [n for n in names if columns[n] != xs[3]]
    sk.nodes = {n: i for i, n in enumerate(others + last)}
    old_colour = dict(zip(names, sk.node_colour))
    remap = {names.index(n): sk.nodes[n] for n in names}
    sk.node_colour = [old_colour[n] for n in sk.nodes]
    sk.src = [remap[i] for i in sk.src]
    sk.tgt = [remap[i] for i in sk.tgt]
    if picture:
        sk.hidden = {hub}
        sk.node_colour[sk.nodes[hub]] = "rgba(0,0,0,0)"
    fig = sk.figure(height=height, columns=columns)
    if not picture:
        return fig

    # --- the player's picture panel, over the (hidden) central node
    # Full height: Plotly sizes nodes its own way, so the panel spans the whole plot to be
    # sure of covering the central node.
    x = sk.geom[hub][0]
    half_w = 0.105
    top, bottom = 1.0, 0.0
    # The panel is an image too: Plotly draws shapes over images, so a shape would hide
    # the picture. Images draw in order, panel first.
    fig.add_layout_image(source=graphics.panel_uri(), xref="paper", yref="paper",
                         x=x - half_w, y=top, xanchor="left", yanchor="top",
                         sizex=2 * half_w, sizey=top - bottom, sizing="stretch", layer="above")
    # The scene stands on the panel's floor, above the income label; sky fills the rest.
    # Width/height of the box in pixels, assuming the chart is about 760px wide.
    box_w, box_h = 2 * half_w - 0.004, max(0.05, top - bottom - 0.13)
    aspect = (box_w * 760) / (box_h * (height - 16))
    fig.add_layout_image(source=graphics.data_uri(prof.key, card=False, aspect=aspect),
                         xref="paper", yref="paper", x=x, y=bottom + 0.075, xanchor="center",
                         yanchor="bottom", sizex=box_w, sizey=box_h, sizing="contain",
                         layer="above")
    fig.add_annotation(x=x, y=top - 0.005, xref="paper", yref="paper", showarrow=False,
                       yanchor="top", text=prof.icon, font=dict(size=30))
    fig.add_annotation(x=x, y=bottom + 0.005, xref="paper", yref="paper", showarrow=False,
                       yanchor="bottom", text=f"{hub}<br><b>{money(acc.total_in)}</b>",
                       font=dict(size=12, color=COLOURS["hub"]))
    return fig


def bucket_budget_sankey(b: Budget, base: Budget | None = None, height: int = 640) -> go.Figure:
    """Each tax → its bucket → government → spending."""
    base = base or S.TODAY
    sk = _Sankey(unit="£bn")
    hub = "Government"
    base_buckets = S.by_bucket(base.receipts)

    def delta(now, was):
        d = now - was
        return "" if abs(d) < 0.05 else f"<br>vs today: {'+' if d > 0 else '−'}{money(abs(d), '£bn')}"

    buckets = S.by_bucket(b.receipts)
    for bucket in S.BUCKETS:
        sk.node(bucket, bucket, f"{bucket}: {money(buckets[bucket], '£bn')}"
                                f"{delta(buckets[bucket], base_buckets[bucket])}")
    sk.node(hub, "hub")
    for line, v in sorted(b.receipts.items(),
                          key=lambda kv: (S.BUCKETS.index(S.BUCKET_OF[kv[0]]), -kv[1])):
        bucket = S.BUCKET_OF[line]
        sk.node(line, bucket, f"{line}: {money(v, '£bn')}")
        sk.link(line, bucket, v, bucket)
    for bucket in S.BUCKETS:
        sk.link(bucket, hub, buckets[bucket], bucket)
    if b.borrowing > 0:
        sk.node("Borrowing", "borrow", f"Borrowing: {money(b.borrowing, '£bn')}"
                                       f"{delta(b.borrowing, base.borrowing)}")
        sk.link("Borrowing", hub, b.borrowing, "borrow")
    for line, v in sorted(b.spending.items(), key=lambda kv: -kv[1]):
        kind = A.UBI if line == "Universal Basic Income" else (
            A.BENEFIT if RECIPIENT_SPLIT[line].get("Households: cash benefits", 0) == 1 else "public")
        sk.node(line, kind, f"{line}: {money(v, '£bn')}{delta(v, base.spending.get(line, 0.0))}")
        sk.link(hub, line, v, kind)
    if b.borrowing < 0:
        sk.node("Surplus (debt repaid)", A.SAVINGS)
        sk.link(hub, "Surplus (debt repaid)", -b.borrowing, A.SAVINGS)
    lines = set(b.receipts)
    columns = {n: 0.001 if n in lines else 0.25 if n in S.BUCKETS or n == "Borrowing"
               else 0.5 if n == hub else 0.999 for n in sk.nodes}
    return sk.figure(height=height, columns=columns)


RATE_INCOMES = [round(1_000 * 1.06 ** i) for i in range(0, 135)]   # £1k … ≈£2.6m


def rate_schedule(p: "S.SimplePolicy", height: int = 360) -> go.Figure:
    """Marginal and average income-tax rate against income, with today's for reference."""
    ys = RATE_INCOMES
    new_m = [S.marginal_rate_at(p, y) for y in ys]
    new_a = [S.income_tax(p, y) / y for y in ys]
    rows = S.today_employee_rates([round(1_000 * 1.06 ** i) for i in range(0, 135)])
    t_cost = [r["cost"] for r in rows]
    t_avg = [r["tax"] / r["cost"] if r["cost"] else 0 for r in rows]
    t_marg = [0.0] + [(rows[i]["tax"] - rows[i - 1]["tax"]) / (rows[i]["cost"] - rows[i - 1]["cost"])
                      for i in range(1, len(rows))]
    fig = go.Figure()
    fig.add_scatter(x=t_cost, y=t_marg, name="Today: marginal (income tax + all NI)",
                    line=dict(color="#9c9c9c", width=1.5, shape="hv"),
                    hovertemplate="Job costing £%{x:,.0f}: %{y:.0%} today<extra></extra>")
    fig.add_scatter(x=t_cost, y=t_avg, name="Today: average",
                    line=dict(color="#9c9c9c", width=1.5, dash="dot"),
                    hovertemplate="£%{x:,.0f}: average %{y:.1%} today<extra></extra>")
    fig.add_scatter(x=ys, y=new_m, name="New: marginal rate", line=dict(color="#1d4e9e", width=2.5),
                    hovertemplate="£%{x:,.0f}: next £1 taxed at %{y:.1%}<extra></extra>")
    fig.add_scatter(x=ys, y=new_a, name="New: average rate",
                    line=dict(color="#1d4e9e", width=2, dash="dot"),
                    hovertemplate="£%{x:,.0f}: %{y:.1%} of all income<extra></extra>")
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=10, b=40),
        legend=dict(orientation="h", y=-0.25, x=0),
        xaxis=dict(title="Income (for a job: its full cost, including what is employer NI today)",
                   type="log", tickvals=[1e3, 5e3, 1e4, 2e4, 5e4, 1e5, 2e5, 5e5, 1e6, 2e6],
                   ticktext=["£1k", "£5k", "£10k", "£20k", "£50k", "£100k", "£200k", "£500k",
                             "£1m", "£2m"], gridcolor="rgba(128,128,128,0.15)"),
        yaxis=dict(tickformat=".0%", rangemode="tozero", gridcolor="rgba(128,128,128,0.15)"),
        hovermode="closest")
    return fig


def bucket_compare(today: Budget, new: Budget, height: int = 300) -> go.Figure:
    t, n = S.by_bucket(today.receipts), S.by_bucket(new.receipts)
    names = S.BUCKETS
    fig = go.Figure()
    fig.add_bar(y=names, x=[t[k] for k in names], orientation="h", name="Today",
                marker=dict(color="#c8c8c8", cornerradius=4),
                hovertemplate="%{y} today: £%{x:,.0f}bn<extra></extra>")
    fig.add_bar(y=names, x=[n[k] for k in names], orientation="h", name="Simplified",
                marker=dict(color=[BUCKET_COLOURS[k] for k in names], cornerradius=4),
                text=[f"£{n[k]:,.0f}bn" for k in names], textposition="outside", cliponaxis=False,
                hovertemplate="%{y} simplified: £%{x:,.0f}bn<extra></extra>")
    fig.update_layout(height=height, barmode="group", bargap=0.3, bargroupgap=0.08,
                      margin=dict(l=8, r=40, t=10, b=30),
                      legend=dict(orientation="h", y=-0.2, x=0),
                      yaxis=dict(autorange="reversed", automargin=True),
                      xaxis=dict(title="£bn a year", gridcolor="rgba(128,128,128,0.15)"))
    return fig
