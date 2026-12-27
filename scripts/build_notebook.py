"""Generate tax_explorer.ipynb from the cells below (keeps the notebook diff-friendly)."""
from pathlib import Path

import nbformat as nbf

md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell

cells = [
    md("""# Three taxes and a UBI

Every tax falls on one of three things: what people **earn** (income), what they **buy**
(consumption) or what they **own** (assets). Today's UK system has many taxes in each bucket,
with different rates, thresholds and exemptions. Income tax and NI, for example, are both
taxes on income.

This notebook replaces them with **one tax per bucket**, plus an optional **universal basic
income**, and compares the result with today's system. It uses the same `taxmodel` package
as the Streamlit app (`app.py`).

It is static, first-round arithmetic. Nobody changes what they earn or buy when a tax
changes, and the figures are rounded illustrations (≈2025/26), not forecasts."""),
    code("""import pandas as pd
import plotly.io as pio

from taxmodel import ALL_PROFILES, analysis, charts, flowchart
from taxmodel import simple as S

pd.options.display.float_format = "{:,.1f}".format

# Send each chart both in Plotly's own format and as plain HTML. JupyterLab needs
# Plotly's extension (installed with the plotly package in the environment that runs
# JupyterLab) to draw the first; the HTML copy shows without it.
pio.renderers.default = "plotly_mimetype+notebook\""""),
    md("""## 1. Today's taxes, sorted into the three buckets

The government raises about £1,150bn a year. Here is each of today's tax lines and the
bucket it belongs to."""),
    code("""today = S.TODAY
lines = pd.DataFrame({"£bn": today.receipts})
lines["Bucket"] = [S.BUCKET_OF[k] for k in lines.index]
lines.sort_values(["Bucket", "£bn"], ascending=[True, False])"""),
    code("""pd.Series(S.by_bucket(today.receipts), name="£bn today").to_frame()"""),
    md("""The same picture as a flow: each tax (coloured by its bucket: dark blue income, mid blue consumption, light blue assets) → the government → what it pays for."""),
    code("""flowchart.government_flow(today)"""),
    md("""## 2. The simplified system

A `SimplePolicy` holds every lever:

| Lever | Meaning |
|---|---|
| `progressive` | `False`: one flat income-tax rate. `True`: a smooth erfc-shaped schedule |
| `flat_rate` | the flat rate, on every £ of income (no tax-free allowance) |
| `low_rate`, `top_rate`, `midpoint`, `spread` | the progressive schedule (see section 3) |
| `consumption_rate` | one rate on all spending except rent and mortgages |
| `asset_rate`, `asset_base`, `asset_allowance` | yearly % of property (or net wealth) above an allowance per household |
| `ubi_adult`, `ubi_child` | the UBI, £ a year |

**Income** covers pay, self-employed profit, pensions, rent, capital gains and company profits.
It replaces income tax, both kinds of NI, corporation tax and capital gains tax. Employer NI is
assumed to become pay. Dividends are not taxed again, because the company already paid.

**Consumption** replaces VAT, fuel duty and alcohol and tobacco duty. **Assets** replaces
council tax, business rates, stamp duty and inheritance tax; the owner pays. Child
benefit is abolished, because the child **UBI** does the same job. The state pension tops
pensioners up to today's level, and the UBI counts against Universal Credit £ for £.

In the player charts the spending lines (food, energy, leisure, childcare ...) are grouped as
**Living costs**; hover over it for the breakdown. The panel in the middle is the player.

The ready-made scenarios each set the income-tax rate so that borrowing matches today's:"""),
    code("""rows = []
for name, p in S.SIMPLE_PRESETS.items():
    b = S.budget(p)
    rows.append({"Scenario": name,
                 "Income tax": f"{p.top_rate:.1%} top" if p.progressive else f"{p.flat_rate:.1%} flat",
                 "Consumption": f"{p.consumption_rate:.0%}",
                 "Assets": f"{p.asset_rate:.2%} of {p.asset_base}",
                 "UBI net cost £bn": b.ubi["net"], "Borrowing £bn": b.borrowing})
pd.DataFrame(rows).set_index("Scenario")"""),
    md("""## 3. A progressive income tax without brackets

Instead of bands, the marginal rate (the tax on the next £1) rises smoothly from a lowest
rate to a top rate:

$$m(y) = \\text{low} + (\\text{top} - \\text{low})\\cdot\\tfrac12\\,\\mathrm{erfc}\\!\\left(\\frac{\\text{midpoint} - y}{\\text{spread}}\\right)$$

The midpoint is the income where the rate is halfway up. One spread below it the rate is 8%
of the way up, and one spread above it, 92%. The tax owed is the area under the curve, which
has a closed form, so there are no bands and no cliff edges.

The chart compares the schedule with today's rates for an employee (grey). Today's line counts
income tax plus employee and employer NI against the full cost of the job."""),
    code("""prog = S.SIMPLE_PRESETS["Same revenue as today: progressive income tax"]
print(f"low {prog.low_rate:.0%}, top {prog.top_rate:.1%}, midpoint £{prog.midpoint:,.0f}, "
      f"spread £{prog.spread:,.0f}")
charts.rate_schedule(prog)"""),
    md("""The tax on a few incomes under today's system, a revenue-neutral flat tax and the
revenue-neutral progressive schedule. "Income" here is the full cost of a job, and today's
tax includes both kinds of NI:"""),
    code("""flat = S.SIMPLE_PRESETS["Same revenue as today: flat income tax"]
salaries = [10_000, 20_000, 30_000, 50_000, 80_000, 125_000, 250_000, 1_000_000]
rows = []
for r in S.today_employee_rates(salaries):
    y = r["cost"]
    rows.append({"Salary today": r["salary"], "Job cost": y,
                 "Today": r["tax"] / y, "Flat": S.income_tax(flat, y) / y,
                 "Progressive": S.income_tax(prog, y) / y})
pd.DataFrame(rows).set_index("Salary today").style.format(
    {"Job cost": "£{:,.0f}", "Today": "{:.1%}", "Flat": "{:.1%}", "Progressive": "{:.1%}"})"""),
    md("""## 4. The players: today against the simplified system

Each chart follows one player's money: where it comes from, where it goes, and the tax in
each flow, which runs into its bucket on the right. Today's version shows employer NI as part
of pay, so the two compare like for like."""),
    code("""family = ALL_PROFILES["family"]
flowchart.player_flow(S.today_account(family))"""),
    code("""flowchart.player_flow(S.account(family, flat))"""),
    md("""The café, a business. It collects consumption tax and its staff's income tax for the
government, and pays income tax on its profits:"""),
    code("""flowchart.player_flow(S.account(ALL_PROFILES["cafe"], flat))"""),
    md("""Every player under the revenue-neutral flat tax. `Left over` is savings for a household,
and dividends plus retained profit for a business:"""),
    code("""def players(p):
    t = analysis.simple_profile_table(p).drop(columns=["key", "kind"])
    return t.style.format({
        "Tax today": "£{:,.0f}", "Tax": "£{:,.0f}", "Left over today": "£{:,.0f}",
        "Left over": "£{:,.0f}", "Change": "£{:+,.0f}", "Tax rate today": "{:.1%}",
        "Tax rate": "{:.1%}", "Change % of income": "{:+.1%}",
        "Marginal rate today": "{:.0%}", "Marginal rate": "{:.0%}"}, na_rep="–")

players(flat)"""),
    md("""With no allowance and no UBI, a flat tax hits pensioners and low earners from their first £,
while the top earners gain. That is the case for pairing it with a UBI."""),
    md("""## 5. Adding a UBI

£5,000 a year per adult and £2,500 per child, with a flat income tax set to keep borrowing at
today's level:"""),
    code("""ubi = S.SIMPLE_PRESETS["UBI £5,000 (child £2,500), flat tax"]
b = S.budget(ubi)
print(f"Flat rate needed: {ubi.flat_rate:.1%}")
pd.Series(b.ubi, name="£bn").drop("tax_clawback").to_frame().T"""),
    code("""flowchart.government_flow(b, today)"""),
    code("""charts.bucket_compare(today, b)"""),
    md("""### Who gains and who loses?"""),
    code("""t = analysis.simple_profile_table(ubi)
charts.change_bar([dict(name=r["Profile"], change=r["Change"], pct=r["Change % of income"],
                        basis="gross income" if r["kind"] == "household" else "pre-tax profit")
                   for _, r in t.iterrows()], compact=True, height=460)"""),
    md("""Bars show the change as a share of gross income or, for the two businesses, of today's
pre-tax profit. The labels are in £ a year."""),
    md("""Across all 54.5 million adults, by their own income: the UBI minus the change in income
taxes. Consumption and asset taxes and benefit withdrawal are left out here."""),
    code("""charts.band_chart(analysis.simple_band_impacts(ubi))"""),
    md("""## 6. Try your own

Change the levers and re-run. `S.balance(p)` sets the income-tax rate (the top rate, if
progressive) so that borrowing matches today's."""),
    code("""mine = S.SimplePolicy(
    progressive=True, low_rate=0.20, top_rate=0.50, midpoint=40_000, spread=40_000,
    consumption_rate=0.20,
    asset_rate=0.01, asset_base="wealth", asset_allowance=250_000,
    ubi_adult=6_000, ubi_child=3_000,
)
mine = S.balance(mine)
b = S.budget(mine)
print(f"Top rate needed: {mine.top_rate:.1%}. UBI net cost £{b.ubi['net']:,.0f}bn; "
      f"borrowing £{b.borrowing:,.0f}bn (today £{today.borrowing:,.0f}bn)")
print({k: round(v) for k, v in S.by_bucket(b.receipts).items()})
charts.rate_schedule(mine)"""),
    code("""players(mine)"""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={
    "kernelspec": {"name": "taxmodels", "display_name": "Python (TaxModels)", "language": "python"}})
out = Path(__file__).resolve().parent.parent / "tax_explorer.ipynb"
nbf.write(nb, out)
print("wrote", out)
