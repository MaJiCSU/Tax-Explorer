"""The tax and benefit rules, as plain functions of a Policy.

These are shared by the household profiles, the business profiles and the
whole-economy (government) model, so a lever moves all three consistently.
"""
from __future__ import annotations

from .policy import Policy

PA_TAPER_START = 100_000


# ---------------------------------------------------------------- income tax
def _banded(start: float, amount: float, bands: list[tuple[float, float]]) -> float:
    """Tax `amount` of income stacked on top of `start`, through `bands`.

    bands: list of (upper limit of taxable income, rate), ascending.
    """
    tax, lo = 0.0, start
    hi_total = start + amount
    for upper, rate in bands:
        if lo >= hi_total:
            break
        if lo < upper:
            chunk = min(hi_total, upper) - lo
            tax += chunk * rate
            lo += chunk
    return tax


def personal_allowance(p: Policy, total_income: float) -> float:
    pa = p.personal_allowance
    if p.pa_taper and total_income > PA_TAPER_START:
        pa = max(0.0, pa - (total_income - PA_TAPER_START) / 2)
    return pa


def basic_band(p: Policy) -> float:
    """Width of the basic-rate band, in taxable income."""
    return max(0.0, p.basic_band)


def income_tax(p: Policy, non_savings: float, dividends: float = 0.0) -> dict[str, float]:
    """Income tax on one person. Returns {'income_tax', 'dividend_tax'}."""
    non_savings = max(0.0, non_savings)
    dividends = max(0.0, dividends)
    pa = personal_allowance(p, non_savings + dividends)
    ns_taxable = max(0.0, non_savings - pa)
    div_taxable = max(0.0, dividends - max(0.0, pa - non_savings))

    bb = basic_band(p)
    add = max(bb, p.additional_threshold)
    if p.flat_tax:
        ns_tax = ns_taxable * p.flat_rate
    else:
        ns_tax = _banded(0, ns_taxable, [(bb, p.basic_rate), (add, p.higher_rate),
                                         (float("inf"), p.additional_rate)])
    # Dividends sit on top of other income; the allowance uses up band space at 0%.
    allowance = min(div_taxable, p.dividend_allowance)
    div_tax = _banded(ns_taxable + allowance, div_taxable - allowance,
                      [(bb, p.dividend_basic_rate), (add, p.dividend_higher_rate),
                       (float("inf"), p.dividend_additional_rate)])
    return {"income_tax": ns_tax, "dividend_tax": div_tax}


def capital_gains_tax(p: Policy, gains: float, taxable_income: float) -> float:
    taxable = max(0.0, gains - p.cgt_allowance)
    room = max(0.0, basic_band(p) - taxable_income)
    at_basic = min(taxable, room)
    return at_basic * p.cgt_basic_rate + (taxable - at_basic) * p.cgt_higher_rate


def taxable_income(p: Policy, non_savings: float, dividends: float) -> float:
    total = non_savings + dividends
    return max(0.0, total - personal_allowance(p, total))


# ---------------------------------------------------------- National Insurance
def employee_ni(p: Policy, earnings: float) -> float:
    return _banded(0, max(0.0, earnings), [
        (p.ni_primary_threshold, 0.0),
        (max(p.ni_primary_threshold, p.ni_upper_limit), p.ni_employee_main),
        (float("inf"), p.ni_employee_upper)])


def class4_ni(p: Policy, profits: float) -> float:
    return _banded(0, max(0.0, profits), [
        (p.ni_primary_threshold, 0.0),
        (max(p.ni_primary_threshold, p.ni_upper_limit), p.ni_class4_main),
        (float("inf"), p.ni_class4_upper)])


def employer_ni(p: Policy, salary: float) -> float:
    return max(0.0, salary - p.ni_employer_threshold) * p.ni_employer_rate


# ------------------------------------------------------------ corporation tax
CT_LOWER, CT_UPPER = 50_000, 250_000


def corporation_tax(p: Policy, profit: float) -> float:
    if profit <= 0:
        return 0.0
    if profit <= CT_LOWER:
        return profit * p.ct_small_rate
    if profit >= CT_UPPER:
        return profit * p.ct_main_rate
    # Marginal relief: tax rises linearly between the two thresholds.
    lo, hi = CT_LOWER * p.ct_small_rate, CT_UPPER * p.ct_main_rate
    return lo + (profit - CT_LOWER) * (hi - lo) / (CT_UPPER - CT_LOWER)


# ------------------------------------------------------------- business rates
def business_rates(p: Policy, rateable_value: float) -> float:
    if rateable_value < 51_000:
        bill = rateable_value * p.business_rates_multiplier
        # Small business rate relief: 100% up to £12k, tapering away by £15k.
        if rateable_value <= 12_000:
            relief = 1.0
        elif rateable_value < 15_000:
            relief = (15_000 - rateable_value) / 3_000
        else:
            relief = 0.0
        return bill * (1 - relief)
    return rateable_value * (p.business_rates_multiplier + p.business_rates_large_supplement)


# ----------------------------------------------------------- spending taxes
# Share of each spending category (before VAT) charged at the standard and
# reduced VAT rates, and the share of the pre-VAT price that is excise duty.
SPENDING_CATEGORIES: dict[str, dict] = {
    "food":      dict(label="Food & groceries",       std=0.20, reduced=0.0, duty=None, duty_share=0.0),
    "energy":    dict(label="Gas & electricity",       std=0.0,  reduced=1.0, duty=None, duty_share=0.0),
    "bills":     dict(label="Water, phone & internet", std=0.55, reduced=0.0, duty=None, duty_share=0.0),
    "fuel":      dict(label="Car fuel",                std=1.0,  reduced=0.0, duty="fuel", duty_share=0.45),
    "transport": dict(label="Other transport",        std=0.45, reduced=0.0, duty=None, duty_share=0.0),
    "alc_tob":   dict(label="Alcohol & tobacco",       std=1.0,  reduced=0.0, duty="alc_tob", duty_share=0.40),
    "goods":     dict(label="Clothes & household goods", std=0.85, reduced=0.0, duty=None, duty_share=0.0),
    "leisure":   dict(label="Leisure, eating out & holidays", std=0.75, reduced=0.0, duty=None, duty_share=0.0),
    "childcare": dict(label="Childcare",               std=0.0,  reduced=0.0, duty=None, duty_share=0.0),
    # VAT has applied to private school fees since January 2025.
    "school":    dict(label="Private school fees",     std=1.0,  reduced=0.0, duty=None, duty_share=0.0),
}


def _vat_rate(p: Policy, cat: dict) -> float:
    return cat["std"] * p.vat_standard + cat["reduced"] * p.vat_reduced


def _duty_scale(p: Policy, cat: dict) -> float:
    return {"fuel": p.fuel_duty_scale, "alc_tob": p.alcohol_tobacco_duty_scale}.get(cat["duty"], 1.0)


def price_spending(p: Policy, key: str, baseline_spend: float, base: Policy | None = None) -> dict:
    """Re-price a category of spending under policy `p`.

    `baseline_spend` is what is spent today (tax included). We hold the basket of
    goods fixed, so if VAT or duty rises the same basket costs more.
    Returns {'total', 'net', 'vat', 'duty'}.
    """
    base = base or Policy()
    cat = SPENDING_CATEGORIES[key]
    pre_vat_base = baseline_spend / (1 + _vat_rate(base, cat))
    duty_base = pre_vat_base * cat["duty_share"]
    net = pre_vat_base - duty_base
    duty = duty_base * _duty_scale(p, cat)
    vat = (net + duty) * _vat_rate(p, cat)
    return {"total": net + duty + vat, "net": net, "vat": vat, "duty": duty}


# ------------------------------------------------------------------- benefits
UC_STANDARD = {1: 4_801.68, 2: 7_537.20}   # single 25+, couple; £/year
UC_CHILD_FIRST, UC_CHILD_OTHER = 4_068.0, 3_513.72
UC_LCWRA = 5_079.24                         # limited capability for work element
UC_WORK_ALLOWANCE = 4_932.0                 # with housing costs; children or LCWRA only
CHILD_BENEFIT_FIRST, CHILD_BENEFIT_OTHER = 1_354.60, 897.00
HICBC_START, HICBC_END = 60_000, 80_000     # high income child benefit charge


def universal_credit(p: Policy, adults: int, children: int, lcwra: bool,
                     housing: float, net_earnings: float, unearned: float) -> float:
    award = UC_STANDARD[min(adults, 2)]
    if children:
        award += UC_CHILD_FIRST + UC_CHILD_OTHER * (children - 1)
    if lcwra:
        award += UC_LCWRA
    award = award * p.uc_scale + housing
    work_allowance = UC_WORK_ALLOWANCE if (children or lcwra) else 0.0
    deduction = p.uc_taper * max(0.0, net_earnings - work_allowance) + unearned
    return max(0.0, award - deduction)


def child_benefit(p: Policy, children: int) -> float:
    if not children:
        return 0.0
    return (CHILD_BENEFIT_FIRST + CHILD_BENEFIT_OTHER * (children - 1)) * p.child_benefit_scale


def child_benefit_charge(benefit: float, highest_income: float) -> float:
    frac = min(1.0, max(0.0, (highest_income - HICBC_START) / (HICBC_END - HICBC_START)))
    return benefit * frac
