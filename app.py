"""Three taxes and a UBI: a simplified UK tax system, compared with today's.

Run from this folder with:  .venv/bin/streamlit run app.py
The earlier, lever-by-lever version of today's system is in app_detailed.py.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from taxmodel import ALL_PROFILES, BUSINESSES, HOUSEHOLDS, analysis, charts, flowchart, sources
from taxmodel import simple as S
from taxmodel.charts import money

st.set_page_config(page_title="Three taxes and a UBI", page_icon="💷", layout="wide")

# ------------------------------------------------------------------ levers
# field -> (label, kind, min, max, step, help). kind: pct, money
LEVERS = {
    "flat_rate": ("Income tax rate", "pct", 0.0, 80.0, 0.5,
                  "One rate on every £ of income: pay, profits, pensions, rent, gains."),
    "low_rate": ("Lowest rate", "pct", 0.0, 50.0, 0.5, "Marginal rate on the first £ of income."),
    "top_rate": ("Top rate", "pct", 0.0, 95.0, 0.5,
                 "Marginal rate that very high incomes approach."),
    "midpoint": ("Midpoint", "money", 0, 200_000, 1_000,
                 "Income where the marginal rate is halfway between the lowest and top rates."),
    "spread": ("Spread", "money", 1_000, 200_000, 1_000,
               "How gradually the rate rises. One spread below the midpoint the rate is 8% of the "
               "way up; one spread above, 92%."),
    "consumption_rate": ("Consumption tax rate", "pct", 0.0, 40.0, 0.5,
                         "On the pre-tax price of everything people buy except rent and "
                         "mortgage payments."),
    "asset_rate": ("Asset tax, % of value each year", "pct2", 0.0, 3.0, 0.05, None),
    "asset_allowance": ("Tax-free allowance per household", "money", 0, 2_000_000, 25_000, None),
    "ubi_adult": ("UBI per adult, £ a year", "money", 0, 20_000, 250,
                  "Paid to every adult, pensioners included, with no conditions."),
    "ubi_child": ("UBI per child, £ a year", "money", 0, 10_000, 250, None),
}
CHOICES = {"progressive": ["Flat", "Progressive"], "asset_base": ["Property", "Net wealth"]}


def k(field: str) -> str:
    return f"s_{field}"


def to_display(field, v):
    if field == "progressive":
        return CHOICES["progressive"][int(v)]
    if field == "asset_base":
        return "Net wealth" if v == "wealth" else "Property"
    kind = LEVERS[field][1]
    return round(v * 100, 2) if kind.startswith("pct") else int(round(v))


def from_display(field, v):
    if field == "progressive":
        return v == "Progressive"
    if field == "asset_base":
        return "wealth" if v == "Net wealth" else "property"
    return v / 100 if LEVERS[field][1].startswith("pct") else float(v)


def load(p: S.SimplePolicy):
    for f in S.SimplePolicy.field_names():
        st.session_state[k(f)] = to_display(f, getattr(p, f))


def current() -> S.SimplePolicy:
    return S.SimplePolicy(**{f: from_display(f, st.session_state[k(f)])
                             for f in S.SimplePolicy.field_names()})


def on_preset():
    load(S.SIMPLE_PRESETS[st.session_state["preset"]])


def on_balance():
    load(S.balance(current()))


if "initialised" not in st.session_state:
    st.session_state["initialised"] = True
    st.session_state["preset"] = next(iter(S.SIMPLE_PRESETS))
    load(S.DEFAULT)
else:
    # Streamlit forgets the value of a widget that was not drawn on the last run (the
    # flat-rate slider while in progressive mode, say). Re-assigning keeps every lever.
    for _f in S.SimplePolicy.field_names():
        st.session_state[k(_f)] = st.session_state[k(_f)]

policy = current()
new_budget = S.budget(policy)
today = S.TODAY

# ------------------------------------------------------------------ header
# Trim Streamlit's generous top margin so the three charts fit on a laptop screen.
st.html("<style>.stMainBlockContainer{padding-top:2.6rem} .stAppHeader{height:2.4rem;"
        "min-height:2.4rem;background:transparent}"
        # The player line and both player menus share one tint, to show they belong together.
        ".st-key-player_line{background:rgba(100,116,150,.13);border:1px solid "
        "rgba(100,116,150,.55);border-radius:.6rem;padding:.3rem .8rem .3rem .3rem}"
        ".st-key-player .stSelectbox [role=group],.st-key-player_top .stSelectbox [role=group]"
        "{border-color:rgba(100,116,150,.55)}"
        ".st-key-player .stSelectbox [role=group]{background:rgba(100,116,150,.13)}"
        ".st-key-player_top input{font-size:.8rem}</style>")

ABOUT = ("Every tax is a tax on **income**, on **consumption** or on **assets**. This page replaces "
         "the UK's many taxes with one of each, plus an optional universal basic income, and "
         "compares the result with today's system. The levers are under the charts. Static "
         "arithmetic: nobody changes what they earn or buy in response. Figures ≈ 2025/26.")


@st.dialog("Where the figures come from", width="large", icon="📚")
def show_sources():
    st.markdown(
        "The model uses **rounded figures for 2025/26**, typed in by hand. It does not load any "
        "live data. The links below are the official publications to check it against, and some "
        "inputs are estimates with no published equivalent, as noted. "
        f"Links last checked {sources.CHECKED}.")
    t_links, t_check = st.tabs(["Links", "Model against published figures"])
    with t_links:
        for heading, use, links in sources.LINKS:
            st.markdown(f"**{heading}**  \n{use}  \n" + " · ".join(f"[{n}]({u})" for n, u in links))
        st.caption("Rate pages on GOV.UK are updated each April, so some show 2026/27 first.")
    with t_check:
        st.markdown(
            f"£bn, 2025-26. Published figures are from the [OBR's March 2026 outlook]({sources.OBR_URL}) "
            f"(a forecast made as the year ended) and [HM Treasury's PESA 2026]({sources.PESA_URL}). "
            "The two sources define some lines differently from the model, so small gaps are expected.")
        fmt = {"Model": "{:,.0f}", "Published": "{:,.0f}", "Difference": "{:+,.0f}"}
        for title, which in (("Receipts", "receipts"), ("Spending", "spending")):
            st.markdown(f"**{title}**")
            st.dataframe(pd.DataFrame(sources.comparison(which)).style.format(fmt),
                         hide_index=True, width="stretch", height="content")


h1, h2, h3 = st.columns([2.2, 1.6, 0.9], vertical_alignment="center")
h1.markdown("### 💷 Three taxes and a UBI", help=ABOUT)
view = h2.segmented_control("Show", ["Simplified system", "Today's system"],
                            default="Simplified system", key="view", label_visibility="collapsed")
if h3.button("📚 Data sources", width="stretch", help="Links to the official figures, and how the "
             "model compares with them."):
    show_sources()
is_today = view == "Today's system"
b = today if is_today else new_budget


def total(col, label, value, was=None, help=None):
    """One headline figure on a single line, with its change from today."""
    d = 0.0 if was is None or is_today else value - was
    change = f" :gray[:small[({'+' if d > 0 else '−'}{abs(d):,.0f})]]" if abs(d) >= 0.5 else ""
    col.markdown(f":small[{label}] **{money(value, '£bn')}**{change}", help=help)


LINE = [1.3, 1.05, 1, 1.1, 0.9]      # column widths shared by the two summary lines
c = st.columns(LINE)
buckets_now, buckets_today = S.by_bucket(b.receipts), S.by_bucket(today.receipts)
for col, bucket in zip(c[:3], S.BUCKETS[:3]):
    total(col, bucket, buckets_now[bucket], buckets_today[bucket])
total(c[3], "Borrowing", b.borrowing, today.borrowing,
      "Spending minus all receipts. Negative means a surplus. In brackets: change from today, £bn.")
total(c[4], "UBI: net cost", b.ubi.get("net", 0.0), None,
      "UBI paid, minus the child benefit, state pension and Universal Credit it replaces.")

# The chosen player's figures, on one line. The player can be changed here or in the menu
# above the player's chart: each menu copies its choice to the other.
PLAYERS = [p.key for p in [*HOUSEHOLDS, *BUSINESSES]]
prof = ALL_PROFILES[st.session_state.setdefault("player", "family")]
acc_today = S.today_account(prof)
acc = acc_today if is_today else S.account(prof, policy)


def player_name(key):
    return f"{ALL_PROFILES[key].icon}  {ALL_PROFILES[key].name}"


def copy_player(source, target):
    st.session_state[target] = st.session_state[source]


st.session_state.setdefault("player_top", st.session_state["player"])


def figure(col, label, value, note="", help=None):
    col.markdown(f":small[{label}] **{value}**" + (f" :gray[:small[({note})]]" if note else ""),
                 help=help)


c = st.container(key="player_line").columns(LINE, vertical_alignment="center")
c[0].selectbox("Player", PLAYERS, key="player_top", label_visibility="collapsed",
               format_func=player_name, on_change=copy_player, args=("player_top", "player"))
figure(c[1], "Money in", money(acc.gross_income),
       help="For employees this includes the employer NI paid on their salary today, which the "
            "simplified system turns into pay.")
figure(c[2], "All taxes", money(acc.total_tax),
       f"{acc.total_tax / acc.gross_income:.0%}" if acc.gross_income else "",
       help="In brackets: share of money in.")
diff = acc.savings - acc_today.savings
figure(c[3], "Profit kept" if prof.kind == "business" else "Left over", money(acc.savings),
       "" if is_today or abs(diff) < 0.5 else f"{'+' if diff > 0 else '−'}{money(abs(diff))}",
       help="What remains after tax and spending. In brackets: change from today.")
if prof.kind == "household":
    from taxmodel.accounts import marginal_rate as today_marginal
    mr = today_marginal(prof) if is_today else S.household_marginal_rate(prof, policy)
    figure(c[4], "Marginal rate", f"{mr:.0%}",
           help="Of an extra £1,000 earned by the first adult, the share lost to tax and benefit "
                "withdrawal.")

# ------------------------------- winners and losers | one player | government
table = analysis.simple_profile_table(policy)
CHART_HEIGHT = 375       # px; the three charts and the header fit a 1366 x 768 laptop
FLOW_WIDTH = 400         # px, the narrowest a flow chart is likely to be shown
winners, left, right = st.columns([1, 1.25, 1.25], gap="medium")
with winners:
    st.markdown("##### Winners and losers", help=(
        "Change in the money each player has left over in a year: the simplified system, as set "
        "by the levers, against today's. Bars show it as a share of income (for a business, of "
        "its pre-tax profit today). Labels are in £."))
    st.plotly_chart(charts.change_bar(
        [dict(name=r["Profile"], change=r["Change"], pct=r["Change % of income"],
              basis="gross income" if r["kind"] == "household" else "pre-tax profit")
         for _, r in table.iterrows()], height=CHART_HEIGHT, compact=True),
        width="stretch", key="winners")
    st.caption("Change in money left over, as a share of income (for a business, of its pre-tax "
               "profit). Labels in £ a year.")

with left:
    st.selectbox("Choose a player", PLAYERS, key="player", label_visibility="collapsed",
                 format_func=player_name, on_change=copy_player, args=("player", "player_top"))
    st.plotly_chart(flowchart.player_flow(acc, height=CHART_HEIGHT, width=FLOW_WIDTH),
                    width="stretch", key="player_sankey")
    st.caption(prof.description)

with right:
    st.markdown("##### The government", help="£bn a year. Hover over a flow for what is in it and "
                "its change from today.")
    st.plotly_chart(flowchart.government_flow(b, today, height=CHART_HEIGHT, width=FLOW_WIDTH),
                    width="stretch", key="gov_sankey")
    st.caption("Colours in both flow charts: green is income for people, blue is tax, red is "
               "spending, yellow is what is left over, purple is debt interest, grey is borrowing.")

# ------------------------------------------------------------------ levers
r0, r1, r2, r3 = st.columns([1.1, 2.6, 1.2, 0.8], vertical_alignment="bottom")
r0.markdown("### The three taxes")
r1.selectbox("Start from a scenario", list(S.SIMPLE_PRESETS), key="preset", on_change=on_preset,
             help="Each scenario's income-tax rate is set so that borrowing matches today's.")
r2.button("⚖️ Balance the books", on_click=on_balance, width="stretch",
          help="Set the income-tax rate (the top rate, if progressive) so that borrowing matches "
               "today's £120bn.")
r3.button("Reset", on_click=on_preset, width="stretch",
          help="Go back to the scenario chosen on the left.")
if is_today:
    st.info("You are viewing today's system. Switch to **Simplified system** at the top to see "
            "these levers in action.")


def slider(col, field, disabled=False):
    label, kind, lo, hi, step, help_ = LEVERS[field]
    if kind == "money":
        col.slider(label, int(lo), int(hi), step=int(step), key=k(field), help=help_,
                   format="£%d", disabled=disabled)
    else:
        col.slider(label, float(lo), float(hi), step=float(step), key=k(field), help=help_,
                   format="%.2f%%" if kind == "pct2" else "%.1f%%", disabled=disabled)


ci, cc, ca, cu = st.columns(4, gap="medium")
with ci:
    st.markdown(f"#### :blue[Income]")
    st.caption("Replaces income tax, both kinds of NI, corporation tax and capital gains tax. "
               "Employer NI becomes pay. Dividends are not taxed again: the company already paid.")
    st.radio("Shape", CHOICES["progressive"], key=k("progressive"), horizontal=True)
    if policy.progressive:
        for f in ("low_rate", "top_rate", "midpoint", "spread"):
            slider(ci, f)
    else:
        slider(ci, "flat_rate")
with cc:
    st.markdown("#### :blue[Consumption]")
    st.caption("Replaces VAT (with its many exemptions), fuel duty and alcohol and tobacco duty. "
               "A 20% rate on everything raises what they raise today.")
    slider(cc, "consumption_rate")
with ca:
    st.markdown("#### :blue[Assets]")
    st.caption("Replaces council tax, business rates, stamp duty and inheritance tax. "
               "Paid by owners: renters stop paying council tax, landlords pay instead.")
    st.radio("Tax on", CHOICES["asset_base"], key=k("asset_base"), horizontal=True,
             help="Property: the full value of homes, lettings and business premises. Net wealth: "
                  "property less mortgages, plus savings and shares (pensions excluded); business "
                  "premises are still taxed.")
    slider(ca, "asset_rate")
    slider(ca, "asset_allowance")
with cu:
    st.markdown("#### :green[Universal basic income]")
    st.caption("Child benefit is abolished: the child UBI replaces it. The state pension tops "
               "pensioners up to today's level. UBI counts against Universal Credit £ for £.")
    slider(cu, "ubi_adult")
    slider(cu, "ubi_child")
    u = new_budget.ubi
    st.caption(f"Gross cost {money(u['gross'], '£bn')}, less {money(u['pension_saving'], '£bn')} "
               f"state pension, {money(u['cb_saving'], '£bn')} child benefit and "
               f"{money(u['uc_saving'], '£bn')} Universal Credit = **net "
               f"{money(u['net'], '£bn')}**.")

g1, g2 = st.columns([3, 2], gap="large")
with g1:
    st.markdown("**Income tax rates: simplified (blue) against today (grey)**")
    st.plotly_chart(charts.rate_schedule(policy), width="stretch", key="rates")
    st.caption("Marginal rate: tax on the next £1. Average rate: tax as a share of all income. "
               "Today's line is for an employee, counting income tax, employee and employer NI "
               "against the full cost of the job. The spike at £100k–£125k is the personal "
               "allowance being withdrawn.")
with g2:
    st.markdown("**Receipts by bucket, £bn a year**")
    st.plotly_chart(charts.bucket_compare(today, new_budget), width="stretch", key="buckets")

# ---------------------------------------------------------------- analysis
st.divider()
tw, tp, tc, th = st.tabs(["Every adult, by income", "All players", "The circular flow",
                          "How the model works"])

with tw:
    st.markdown("**Every adult, by their own income: UBI minus the change in income taxes**")
    st.plotly_chart(charts.band_chart(analysis.simple_band_impacts(policy)), width="stretch",
                    key="bands")
    st.caption("Today's income taxes here are income tax, dividend tax, CGT and both kinds of NI. "
               "Consumption and asset taxes and benefit withdrawal are left out; the players "
               "include them.")

with tp:
    st.caption("For a business, \"Change % of income\" is a share of its pre-tax profit today.")
    show = table.drop(columns=["key", "kind"])
    st.dataframe(show.style.format({
        "Tax today": "£{:,.0f}", "Tax": "£{:,.0f}", "Left over today": "£{:,.0f}",
        "Left over": "£{:,.0f}", "Change": "£{:+,.0f}", "Tax rate today": "{:.1%}",
        "Tax rate": "{:.1%}", "Change % of income": "{:+.1%}", "Marginal rate today": "{:.0%}",
        "Marginal rate": "{:.0%}"}, na_rep="–"), hide_index=True, width="stretch")

with tc:
    shares = charts.circular_summary(b)
    st.markdown("Tax is paid by households and businesses, and most of it comes straight back to "
                "them. Of each £1 the government spends: " + ", ".join(
                    f"**{v:.0%}** {kk.split(': ')[1]} ({kk.split(':')[0].lower()})"
                    for kk, v in shares.items()) + ".")
    st.plotly_chart(charts.circular_sankey(b), width="stretch", key="circular")

with th:
    st.markdown(r"""
**The idea.** Any tax falls on one of three things: what people *earn*, what they *buy* or what
they *own*. Today's system has many taxes in each bucket, with different rates, thresholds and
exemptions (income tax and NI are both taxes on income). Here each bucket has a single tax.

**Income.** All income is treated alike: pay, self-employed profit, pensions, rent, capital
gains and company profits. Employer NI is assumed to become pay, since economists expect most
of it falls on wages in the end; the employer's costs are unchanged. Dividends come out of
profits already taxed in the company, so they are not taxed again.

*Flat*: one rate on every £, with no tax-free allowance. With a UBI, a flat tax is still
progressive overall: the UBI works like a tax-free allowance paid as cash, so the average tax
rate net of UBI rises with income.

*Progressive*: the marginal rate rises smoothly from the lowest rate to the top rate,
$m(y) = \text{low} + (\text{top}-\text{low})\cdot\tfrac12\,\mathrm{erfc}\!\left(\frac{\text{mid}-y}{\text{spread}}\right)$.
Tax owed is the area under that curve, worked out exactly. There are no bands and no cliff edges.

**Consumption.** One rate on all spending except rent and mortgages, collected by businesses
like VAT (they reclaim it on their own purchases). It is charged on the pre-tax price, which is
taken from what each player spends today with today's VAT and duties removed.

**Assets.** A yearly percentage of the value of property, or of net wealth, above an optional
allowance per household. Whoever owns the asset pays. Business premises are taxed at the same
rate.

**UBI.** Each adult and child gets the same amount. Child benefit is abolished, since a
child UBI does the same job. The state pension is kept only as a top-up to today's level. It counts as income for Universal
Credit, so UC falls £ for £. Disability benefits are unchanged.

**The whole economy.** Income tax is worked out on a stylised spread of the UK's 54.5 million
adults by income (scaled so that today's rules raise today's receipts) and on a spread of company
profits. Asset tax uses a stylised spread of household wealth (≈£8tn of property, £1.6tn of
mortgages, £3.5tn of savings and shares) and £1.2tn of business premises. The consumption base is
£1,080bn. Spending is today's, except for benefits and the UBI. "Other receipts" (vehicle duty,
interest, smaller taxes) stay fixed.

**What it leaves out.** Behaviour: people working more or less, profits moving abroad, house
prices falling when an asset tax arrives, prices rising with the consumption tax, spending rising
with a UBI. These second-round effects can be large. The household and wealth figures are
stylised, not survey data.
""")
