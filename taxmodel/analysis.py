"""Comparisons of a policy against today's system."""
from __future__ import annotations

import pandas as pd

from .accounts import account, marginal_rate
from .policy import BASELINE, Policy
from .profiles import BUSINESSES, HOUSEHOLDS


def profile_table(p: Policy, base: Policy = BASELINE) -> pd.DataFrame:
    """One row per profile: income, tax, money left over, and change vs `base`."""
    rows = []
    for prof in [*HOUSEHOLDS, *BUSINESSES]:
        now, was = account(prof, p), account(prof, base)
        row = {
            "key": prof.key,
            "Profile": f"{prof.icon} {prof.name}",
            "Gross income": now.gross_income,
            "Total tax": now.total_tax,
            "Tax rate (all taxes)": now.total_tax / now.gross_income if now.gross_income else 0.0,
            "Left over": now.savings,
            "Change vs today": now.savings - was.savings,
            "Change % of income": (now.savings - was.savings) / was.gross_income if was.gross_income else 0.0,
            "Marginal rate": marginal_rate(prof, p) if prof.kind == "household" else None,
            "kind": prof.kind,
        }
        rows.append(row)
    return pd.DataFrame(rows)


def tax_breakdown(p: Policy) -> pd.DataFrame:
    """Tax paid by each profile, split by type of tax."""
    data = {}
    for prof in [*HOUSEHOLDS, *BUSINESSES]:
        data[f"{prof.icon} {prof.name}"] = account(prof, p).taxes_by_type()
    return pd.DataFrame(data).T.fillna(0.0)


# ------------------------------------------------- simplified system vs today
def _pre_tax_profit(acc) -> float:
    """A business's profit today before corporation tax."""
    return acc.savings + sum(f.taxes.get("Corporation tax", 0.0) for f in acc.outflows)


def simple_profile_table(p) -> pd.DataFrame:
    """Each player under the simplified system `p`, against today's system.

    "Change % of income" is a share of today's gross income for a household, and of
    today's pre-tax profit for a business (its sales mostly go on costs, so they are
    not comparable with a household's income).
    """
    from . import simple as S
    rows = []
    for prof in [*HOUSEHOLDS, *BUSINESSES]:
        now, was = S.account(prof, p), S.today_account(prof)
        basis = was.gross_income if prof.kind == "household" else _pre_tax_profit(was)
        rows.append({
            "key": prof.key,
            "Profile": f"{prof.icon} {prof.name}",
            "Tax today": was.total_tax,
            "Tax": now.total_tax,
            "Tax rate today": was.total_tax / was.gross_income if was.gross_income else 0.0,
            "Tax rate": now.total_tax / now.gross_income if now.gross_income else 0.0,
            "Left over today": was.savings,
            "Left over": now.savings,
            "Change": now.savings - was.savings,
            "Change % of income": (now.savings - was.savings) / basis if basis else 0.0,
            "Marginal rate today": marginal_rate(prof, BASELINE) if prof.kind == "household" else None,
            "Marginal rate": S.household_marginal_rate(prof, p) if prof.kind == "household" else None,
            "kind": prof.kind,
        })
    return pd.DataFrame(rows)


def simple_band_impacts(p) -> list[dict]:
    """Per adult, by income band: change in income after income taxes, plus UBI.

    Today: income tax, dividend tax, CGT and employee NI; employer NI counts as
    part of the job's cost. Simplified: the one income tax. Spending and asset
    taxes and benefit withdrawal are left out (the players show those).
    """
    from . import economy, rules
    from . import simple as S
    rows = []
    for mean, n, e, s, d in economy.INCOME_BANDS:
        inc = S._band_income(mean, e, d)
        emp, se, div, eni, gains = inc["emp"], mean * s, inc["div"], inc["eni"], inc["gains"]
        other = mean - emp - se - div
        t = rules.income_tax(BASELINE, emp + se + other, div)
        taxable = rules.taxable_income(BASELINE, emp + se + other, div)
        before = (t["income_tax"] + t["dividend_tax"] + rules.employee_ni(BASELINE, emp)
                  + rules.class4_ni(BASELINE, se) + eni
                  + rules.capital_gains_tax(BASELINE, gains, taxable))
        after = S.income_tax(p, inc["taxable"])
        rows.append(dict(income=mean, adults_m=n, tax_before=before, tax_after=after,
                         tax_change=after - before, ubi=p.ubi_adult,
                         net_gain=p.ubi_adult - (after - before)))
    return rows
