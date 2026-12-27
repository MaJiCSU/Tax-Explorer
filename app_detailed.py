"""UK tax & UBI explorer — Streamlit app.

Run with:  .venv/bin/streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

from taxmodel import (ALL_PROFILES, BASELINE, BUSINESSES, HOUSEHOLDS, PRESETS, Policy,
                      account, budget, marginal_rate, preset_policy)
from taxmodel import analysis, charts, economy
from taxmodel.charts import money

st.set_page_config(page_title="UK tax & UBI explorer", page_icon="💷", layout="wide")

# ------------------------------------------------------------------ levers
# (tab, field, label, kind, min, max, step, help)
# kind: money (£), pct (a rate), scale (multiple of today's level), pence, bool
LEVERS = [
    ("Income tax", "flat_tax", "Use one flat rate instead of bands", "bool", 0, 0, 0,
     "Replace the 20/40/45% bands with a single rate on all income above the allowance."),
    ("Income tax", "flat_rate", "Flat rate", "pct", 0, 70, 0.5, None),
    ("Income tax", "pa_taper", "Withdraw allowance above £100k", "bool", 0, 0, 0,
     "Today you lose £1 of allowance for every £2 earned over £100k."),
    ("Income tax", "personal_allowance", "Personal allowance", "money", 0, 25_000, 250,
     "Income you can earn before paying any income tax."),
    ("Income tax", "basic_band", "Basic-rate band (taxable income)", "money", 0, 120_000, 500,
     "How much taxable income is charged at the basic rate. The higher rate starts at the "
     "personal allowance plus this band: £12,570 + £37,700 = £50,270 today."),
    ("Income tax", "additional_threshold", "Additional rate starts at", "money", 60_000, 300_000, 5_000, None),
    ("Income tax", "basic_rate", "Basic rate", "pct", 0, 60, 0.5, None),
    ("Income tax", "higher_rate", "Higher rate", "pct", 0, 80, 0.5, None),
    ("Income tax", "additional_rate", "Additional rate", "pct", 0, 80, 0.5, None),

    ("National Insurance", "ni_employee_main", "Employee NI: main rate", "pct", 0, 20, 0.5,
     "Paid on earnings between the primary threshold and the upper limit (£50,270)."),
    ("National Insurance", "ni_employee_upper", "Employee NI: rate above £50,270", "pct", 0, 20, 0.5, None),
    ("National Insurance", "ni_primary_threshold", "Employee NI starts at", "money", 0, 30_000, 250, None),
    ("National Insurance", "ni_class4_main", "Self-employed NI: main rate", "pct", 0, 20, 0.5, None),
    ("National Insurance", "ni_class4_upper", "Self-employed NI: rate above £50,270", "pct", 0, 20, 0.5, None),
    ("National Insurance", "ni_employer_rate", "Employer NI rate", "pct", 0, 25, 0.5,
     "Paid by employers on each salary above the secondary threshold. Not on the payslip, "
     "but economists think most of it ends up coming out of wages."),
    ("National Insurance", "ni_employer_threshold", "Employer NI starts at", "money", 0, 15_000, 250, None),

    ("VAT, duties & property", "vat_standard", "VAT standard rate", "pct", 0, 30, 0.5,
     "Most goods and services. Food, children's clothes, books and public transport are zero-rated; "
     "rent, mortgages, education and childcare are exempt."),
    ("VAT, duties & property", "vat_reduced", "VAT reduced rate", "pct", 0, 20, 0.5,
     "Domestic gas and electricity, among a few others."),
    ("VAT, duties & property", "fuel_duty_scale", "Fuel duty (% of today's 52.95p/litre)", "scale", 0, 200, 5, None),
    ("VAT, duties & property", "alcohol_tobacco_duty_scale", "Alcohol & tobacco duty (% of today)", "scale", 0, 200, 5, None),
    ("VAT, duties & property", "council_tax_scale", "Council tax (% of today's bills)", "scale", 0, 200, 5, None),
    ("VAT, duties & property", "business_rates_multiplier", "Business rates (pence per £ of rateable value)",
     "pence", 0, 100, 0.5, "Small-business multiplier; large properties pay 5.6p more."),

    ("Business & capital", "ct_main_rate", "Corporation tax: main rate (profits > £250k)", "pct", 0, 40, 0.5, None),
    ("Business & capital", "ct_small_rate", "Corporation tax: small profits rate (< £50k)", "pct", 0, 40, 0.5, None),
    ("Business & capital", "dividend_basic_rate", "Dividend tax: basic rate", "pct", 0, 60, 0.25, None),
    ("Business & capital", "dividend_higher_rate", "Dividend tax: higher rate", "pct", 0, 60, 0.25, None),
    ("Business & capital", "dividend_additional_rate", "Dividend tax: additional rate", "pct", 0, 60, 0.25, None),
    ("Business & capital", "cgt_basic_rate", "Capital gains tax: basic rate", "pct", 0, 60, 0.5, None),
    ("Business & capital", "cgt_higher_rate", "Capital gains tax: higher rate", "pct", 0, 60, 0.5, None),
    ("Business & capital", "cgt_allowance", "Capital gains tax-free allowance", "money", 0, 20_000, 500, None),

    ("Benefits", "state_pension", "Full state pension, £/year", "money", 0, 20_000, 100, None),
    ("Benefits", "uc_scale", "Universal Credit award levels (% of today)", "scale", 0, 200, 5, None),
    ("Benefits", "uc_taper", "Universal Credit taper", "pct", 0, 100, 1,
     "How many pence of UC are withdrawn for each extra £1 of take-home pay."),
    ("Benefits", "child_benefit_scale", "Child benefit (% of today)", "scale", 0, 200, 5, None),

    ("Universal Basic Income", "ubi_adult", "UBI per adult, £/year", "money", 0, 20_000, 250,
     "Paid to every adult, including pensioners, with no conditions."),
    ("Universal Basic Income", "ubi_child", "UBI per child, £/year", "money", 0, 10_000, 250,
     "Paid to the parent for each child."),
    ("Universal Basic Income", "ubi_taxable", "UBI counts as taxable income", "bool", 0, 0, 0,
     "If on, income tax claws back part of the UBI from taxpayers."),
    ("Universal Basic Income", "ubi_offsets_uc", "UBI reduces Universal Credit £ for £", "bool", 0, 0, 0,
     "UBI counts as unearned income for UC. Off means UBI comes on top of UC."),
    ("Universal Basic Income", "ubi_offsets_child_benefit", "Child UBI replaces child benefit", "bool", 0, 0, 0, None),
    ("Universal Basic Income", "ubi_offsets_state_pension", "UBI replaces state pension (up to its value)", "bool", 0, 0, 0,
     "Pensioners get whichever is larger, rather than both."),
]
TABS = list(dict.fromkeys(t for t, *_ in LEVERS))


def to_display(kind: str, v):
    return {"pct": lambda x: round(x * 100, 2), "scale": lambda x: round(x * 100),
            "pence": lambda x: round(x * 100, 1), "money": lambda x: int(round(x)),
            "bool": bool}[kind](v)


def from_display(kind: str, v):
    return {"pct": lambda x: x / 100, "scale": lambda x: x / 100, "pence": lambda x: x / 100,
            "money": float, "bool": bool}[kind](v)


def key(field: str) -> str:
    return f"lever_{field}"


def load_policy(p: Policy):
    for _, field, _, kind, *_ in LEVERS:
        st.session_state[key(field)] = to_display(kind, getattr(p, field))


def apply_preset():
    load_policy(preset_policy(st.session_state["preset"]))


def reset():
    st.session_state["preset"] = next(iter(PRESETS))
    load_policy(BASELINE)


if "lever_basic_rate" not in st.session_state:
    load_policy(BASELINE)

policy = BASELINE.with_changes(**{
    field: from_display(kind, st.session_state[key(field)]) for _, field, _, kind, *_ in LEVERS})
base_budget = budget(BASELINE)
b = budget(policy)
changed = [label for _, field, label, kind, *_ in LEVERS
           if to_display(kind, getattr(policy, field)) != to_display(kind, getattr(BASELINE, field))]

# ------------------------------------------------------------------ header
st.title("💷 UK tax & UBI explorer")
st.caption(
    "Follow the money from households and businesses to the government and back. Move the policy "
    "levers further down the page and every chart updates. Static arithmetic only: nobody changes "
    "their behaviour in response, so treat results as first-round effects. Figures ≈ 2025/26.")

c = st.columns(5)
c[0].metric("Tax & other receipts", money(b.total_receipts, "£bn"),
            delta=f"{b.total_receipts - base_budget.total_receipts:+,.1f}bn" if changed else None)
c[1].metric("Public spending", money(b.total_spending, "£bn"),
            delta=f"{b.total_spending - base_budget.total_spending:+,.1f}bn" if changed else None,
            delta_color="off")
c[2].metric("Borrowing", money(b.borrowing, "£bn"),
            delta=f"{b.borrowing - base_budget.borrowing:+,.1f}bn" if changed else None,
            delta_color="inverse", help="Spending minus receipts. Negative means a surplus.")
c[3].metric("UBI: net cost", money(b.ubi["net"], "£bn"),
            help="Gross UBI payments minus benefits it replaces and income tax clawed back.")
c[4].metric("Levers moved from today", len(changed),
            help=", ".join(changed) if changed else "You are looking at today's system.")

# ------------------------------------------------------------ the two Sankeys
left, right = st.columns(2, gap="large")

with left:
    st.subheader("The players")
    options = [p.key for p in [*HOUSEHOLDS, *BUSINESSES]]
    pk = st.selectbox("Choose a player", options, index=3,
                      format_func=lambda k: f"{ALL_PROFILES[k].icon}  {ALL_PROFILES[k].name}",
                      label_visibility="collapsed")
    prof = ALL_PROFILES[pk]
    st.caption(prof.description)
    t1, t2 = st.columns(2)
    show_eni = t1.toggle("Show employer NI", value=False, disabled=prof.kind == "business",
                         help="The NI an employer pays on top of the salary: part of the cost of "
                              "the job that never shows on the payslip.")
    follow = t2.toggle("Follow the tax into public spending", value=False,
                       help="Share this player's tax across the government's spending lines, in "
                            "proportion to what it spends.")
    acc, acc_base = account(prof, policy), account(prof, BASELINE)
    st.plotly_chart(charts.account_sankey(acc, show_employer_ni=show_eni,
                                          follow_tax=b if follow else None,
                                          height=720 if follow else 600),
                    width="stretch", key="player_sankey")
    m = st.columns(4)
    m[0].metric("Money in", money(acc.gross_income))
    m[1].metric("All taxes paid", money(acc.total_tax),
                delta=f"{acc.total_tax / acc.gross_income:.1%} of money in", delta_color="off",
                delta_arrow="off")
    m[2].metric("Profit kept" if prof.kind == "business" else "Left over (savings)", money(acc.savings),
                delta=(f"{'+' if acc.savings >= acc_base.savings else '−'}"
                       f"{money(abs(acc.savings - acc_base.savings))} vs today") if changed else None)
    if prof.kind == "household":
        m[3].metric("Marginal rate", f"{marginal_rate(prof, policy):.0%}",
                    help="Of an extra £1,000 earned by the first adult, the share lost to income tax, "
                         "NI and benefit withdrawal.")

with right:
    st.subheader("The government")
    st.caption("Where tax comes from (left) and what it pays for (right), £bn a year. "
               "Hover over a line to see its change from today.")
    st.plotly_chart(charts.budget_sankey(b, base_budget, height=640),
                    width="stretch", key="gov_sankey")
    if changed:
        diffs = []
        for name, now in {**b.receipts, **b.spending}.items():
            was = base_budget.receipts.get(name, base_budget.spending.get(name, 0.0))
            if abs(now - was) >= 0.05:
                diffs.append((name, was, now, now - was))
        if diffs:
            st.dataframe(
                {"Line": [d[0] for d in diffs], "Today £bn": [d[1] for d in diffs],
                 "Scenario £bn": [d[2] for d in diffs], "Change £bn": [d[3] for d in diffs]},
                hide_index=True, width="stretch",
                column_config={k: st.column_config.NumberColumn(format="%.1f")
                               for k in ["Today £bn", "Scenario £bn", "Change £bn"]})

# ------------------------------------------------------------------ levers
st.divider()
st.header("Policy levers")
p1, p2 = st.columns([3, 1])
p1.selectbox("Start from a ready-made scenario", list(PRESETS), key="preset", on_change=apply_preset)
p2.button("Reset to today's system", on_click=reset, width="stretch")

for tab, name in zip(st.tabs(TABS), TABS):
    with tab:
        levers = [lv for lv in LEVERS if lv[0] == name]
        cols = st.columns(3)
        per_col = -(-len(levers) // 3)   # fill each column top to bottom
        for i, (_, field, label, kind, lo, hi, step, help_) in enumerate(levers):
            col = cols[i // per_col]
            today = to_display(kind, getattr(BASELINE, field))
            unit = {"pct": "%", "scale": "%", "pence": "p", "money": ""}.get(kind, "")
            today_txt = f"£{today:,}" if kind == "money" else f"{today}{unit}"
            h = (help_ + " " if help_ else "") + f"Today: {'on' if today is True else 'off' if today is False else today_txt}."
            disabled = ((field in ("basic_rate", "higher_rate", "additional_rate", "basic_band",
                                   "additional_threshold") and policy.flat_tax)
                        or (field == "flat_rate" and not policy.flat_tax))
            if kind == "bool":
                col.toggle(label, key=key(field), help=h)
            elif kind == "money":
                col.slider(label, int(lo), int(hi), step=int(step), key=key(field), help=h,
                           format="£%d", disabled=disabled)
            else:
                fmt = {"pct": "%.1f%%", "scale": "%d%%", "pence": "%.1fp"}[kind]
                cast = int if kind == "scale" else float
                col.slider(label, cast(lo), cast(hi), step=cast(step), key=key(field), help=h,
                           format=fmt, disabled=disabled)
        if name == "Universal Basic Income":
            u = b.ubi
            k = st.columns(5)
            k[0].metric("Gross cost", money(u["gross"], "£bn"))
            k[1].metric("Universal Credit saved", money(u["uc_saving"], "£bn"))
            k[2].metric("Child benefit saved", money(u["cb_saving"], "£bn"))
            k[3].metric("State pension saved", money(u["pension_saving"], "£bn"))
            k[4].metric("Income tax clawed back", money(u["tax_clawback"], "£bn"))
            st.caption("To pay for a UBI, try lowering the personal allowance (it works like a tax-free "
                       "payment worth up to £2,514 to every basic-rate taxpayer) or moving to a flat rate.")

# ---------------------------------------------------------------- analysis
st.divider()
tw, tc, tp, th = st.tabs(["Winners & losers", "The circular flow", "All players", "How the model works"])

with tw:
    if not changed:
        st.info("Move a lever, or pick a scenario above, to see who gains and who loses.")
    table = analysis.profile_table(policy)
    hh = table[table.kind == "household"]
    a, bcol = st.columns(2, gap="large")
    with a:
        st.markdown("**The ten households: change in money left over each year**")
        st.plotly_chart(charts.change_bar([dict(name=r["Profile"], change=r["Change vs today"],
                                                pct=r["Change % of income"]) for _, r in hh.iterrows()]),
                        width="stretch", key="winners")
        bz = table[table.kind == "business"]
        for _, r in bz.iterrows():
            st.markdown(f"{r['Profile']}: profit kept {money(r['Left over'])} "
                        f"({'+' if r['Change vs today'] >= 0 else '−'}{money(abs(r['Change vs today']))} vs today)")
    with bcol:
        st.markdown("**Every adult, by their own income: UBI minus extra income tax & NI**")
        st.plotly_chart(charts.band_chart(economy.band_impacts(policy)), width="stretch",
                        key="bands")
        st.caption("Direct taxes and UBI only. Benefit offsets and spending taxes are not included "
                   "here; the household profiles on the left include them.")

with tc:
    shares = charts.circular_summary(b)
    st.markdown(
        "Tax is paid by households and businesses, and most of it comes straight back to them. "
        "Of each £1 the government spends: " + ", ".join(
            f"**{v:.0%}** {k.split(': ')[1]} ({k.split(':')[0].lower()})" for k, v in shares.items()) + ".")
    st.plotly_chart(charts.circular_sankey(b), width="stretch", key="circular")
    st.caption("Who pays: VAT is collected by businesses but most of it is in the prices households pay "
               "(80/20 split assumed). Employer NI is shown as paid by businesses, though much of it is "
               "probably passed on as lower wages. The split of each spending line between pay and "
               "contracts is a rough estimate.")

with tp:
    show = table.drop(columns=["key", "kind"])
    st.dataframe(show.style.format({
        "Gross income": "£{:,.0f}", "Total tax": "£{:,.0f}", "Left over": "£{:,.0f}",
        "Change vs today": "£{:+,.0f}", "Tax rate (all taxes)": "{:.1%}",
        "Change % of income": "{:+.1%}", "Marginal rate": "{:.0%}"}, na_rep="–"),
        hide_index=True, width="stretch")
    st.markdown("**Tax paid by type**")
    st.dataframe(analysis.tax_breakdown(policy).style.format("£{:,.0f}"), width="stretch")

with th:
    st.markdown("""
**What it is.** A static, first-round model. Every number is arithmetic on today's incomes and
spending: if a tax goes up, people buy the same things and earn the same amount, so the extra
tax comes out of what they would otherwise have saved.

**Households.** Ten stereotypes with incomes and spending loosely based on ONS *Family Spending*.
Income tax, NI, dividend tax, capital gains tax, council tax, child benefit (with the high income
charge), Universal Credit (standard, child, health and housing elements, 55% taper, work allowance)
and the state pension are calculated from the rules. Each spending line carries its own VAT and
duty: food is mostly zero-rated, energy is at the reduced rate, fuel carries duty plus VAT, rent
and mortgages carry none. Scottish income tax, pension tax relief, the benefit cap and council
tax support are left out.

**Businesses.** A café and the UK arm of a multinational. They charge VAT on sales and reclaim it
on supplies, deduct staff income tax and NI through PAYE, pay employer NI, business rates and
corporation tax. The multinational pays royalties and interest to group companies abroad, which
reduces its UK taxable profit.

**Government.** Rounded 2025/26 figures in the style of the OBR and HM Treasury's PESA. Income
tax and NI are worked out on a stylised spread of the 54.5 million adults by income, then scaled
so that today's rules give today's receipts; corporation tax is done the same way on a spread of
company profits. VAT, duties, council tax, business rates and CGT scale with their rates. Benefit
spending responds to the benefit levers and to the UBI offsets. Everything else is fixed.

**What it leaves out.** Behaviour: people working more or less, firms moving profits, avoidance,
prices rising when VAT rises, wages adjusting to employer NI, spending rising when people get
UBI (which would itself raise VAT). These second-round effects can be large; they are the next
thing to model.
""")
