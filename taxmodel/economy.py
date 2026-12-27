"""Whole-economy government budget: where tax comes from and where it goes.

Baseline figures are rounded, illustrative 2025/26 numbers in £bn, in the
spirit of the OBR's Economic and Fiscal Outlook and HM Treasury's PESA tables.

How the levers move the totals (all *static*: nobody changes behaviour):
* Income tax and NI are computed on a stylised distribution of the UK's 54.5m
  adults by income, then scaled so today's rules reproduce today's receipts.
  Moving a rate or threshold therefore changes revenue roughly the way the
  real distribution would.
* Corporation tax is computed the same way on a stylised spread of company profits.
* VAT, duties, council tax, business rates and CGT scale with their rates.
* Benefit spending responds to the benefit levers and to UBI offsets;
  everything else is held fixed.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import rules
from .policy import BASELINE, Policy

ADULTS_M = 54.5        # adults, millions
CHILDREN_M = 14.3

# --------------------------------------------------------------- baseline data
BASE_RECEIPTS = {      # £bn
    "Income tax": 330,
    "NI (employee & self-employed)": 67,
    "NI (employer)": 128,
    "VAT": 171,
    "Corporation tax": 94,
    "Council tax": 49,
    "Business rates": 35,
    "Fuel duty": 24,
    "Alcohol & tobacco duty": 21,
    "Capital gains tax": 17,
    "Stamp duties": 19,
    "Inheritance tax": 9,
    "Other taxes & receipts": 187,
}

BASE_SPENDING = {      # £bn
    "State pension & pensioner benefits": 160,
    "Universal Credit & working-age benefits": 95,
    "Disability & incapacity benefits": 40,
    "Child benefit": 13,
    "Health (NHS)": 230,
    "Education": 125,
    "Debt interest": 105,
    "Defence": 65,
    "Police, courts & prisons": 55,
    "Transport": 55,
    "Social care": 45,
    "Housing & environment": 48,
    "Industry, farming & jobs": 40,
    "Government admin & international": 50,
    "Culture, sport & other": 25,
    "Public sector pensions & other": 120,
}

BENEFIT_LINES = ["State pension & pensioner benefits", "Universal Credit & working-age benefits",
                 "Disability & incapacity benefits", "Child benefit", "Universal Basic Income"]

# Adults by income: (mean income £, millions of adults, share from employment,
# share from self-employment, share from dividends). The rest is pensions,
# rent and other income. Stylised from HMRC Survey of Personal Incomes.
INCOME_BANDS = [
    (0,         6.00, 0.00, 0.00, 0.00),
    (2_500,     5.00, 0.50, 0.05, 0.00),
    (8_500,     7.05, 0.35, 0.05, 0.02),
    (13_800,    3.00, 0.45, 0.07, 0.02),
    (17_500,    4.60, 0.55, 0.08, 0.01),
    (25_000,    8.00, 0.70, 0.08, 0.01),
    (35_000,    6.40, 0.78, 0.07, 0.01),
    (45_000,    4.60, 0.80, 0.06, 0.02),
    (59_000,    4.90, 0.80, 0.06, 0.03),
    (82_000,    2.80, 0.78, 0.07, 0.05),
    (120_000,   1.25, 0.72, 0.08, 0.08),
    (170_000,   0.40, 0.65, 0.10, 0.12),
    (240_000,   0.27, 0.60, 0.10, 0.15),
    (380_000,   0.14, 0.50, 0.12, 0.22),
    (700_000,   0.065, 0.42, 0.12, 0.30),
    (2_500_000, 0.028, 0.30, 0.10, 0.45),
]

# Companies by taxable profit: (mean profit £, thousands of companies)
COMPANY_BANDS = [(18_000, 1_000), (110_000, 250), (6_400_000, 50)]

# Universal Credit, stylised: maximum awards, the taper's bite, claimant households.
UC_MAX_BN, UC_TAPER_BN, UC_HOUSEHOLDS_M = 112.0, 17.0, 7.0
UC_ADULTS_PER_HH, UC_CHILDREN_PER_HH = 1.25, 0.9
STATE_PENSION_BN = 146.0         # of the pensions line; the rest is pension credit etc.
CHILD_BENEFIT_PER_CHILD = 1_080.0


# -------------------------------------------------------------- micro-models
def _person_totals(p: Policy, extra_income: float = 0.0) -> dict[str, float]:
    """Income tax and NI summed over the income distribution, £bn (unscaled)."""
    it = ee = er = 0.0
    for mean, n, e, s, d in INCOME_BANDS:
        emp, se, div = mean * e, mean * s, mean * d
        other = mean - emp - se - div
        t = rules.income_tax(p, emp + se + other + extra_income, div)
        it += n * (t["income_tax"] + t["dividend_tax"])
        ee += n * (rules.employee_ni(p, emp) + rules.class4_ni(p, se))
        er += n * rules.employer_ni(p, emp)
    k = 1e6 / 1e9
    return {"it": it * k, "ee": ee * k, "er": er * k}


def _corporation_tax(p: Policy) -> float:
    return sum(n * 1e3 * rules.corporation_tax(p, profit) for profit, n in COMPANY_BANDS) / 1e9


_BASE_PERSON = _person_totals(BASELINE)
K_IT = BASE_RECEIPTS["Income tax"] / _BASE_PERSON["it"]
K_EE = BASE_RECEIPTS["NI (employee & self-employed)"] / _BASE_PERSON["ee"]
K_ER = BASE_RECEIPTS["NI (employer)"] / _BASE_PERSON["er"]
K_CT = BASE_RECEIPTS["Corporation tax"] / _corporation_tax(BASELINE)


def _uniform_min(mean_award: float, ubi: float) -> float:
    """E[min(A, ubi)] for awards A spread evenly from 0 to twice their mean."""
    if mean_award <= 0:
        return 0.0
    if ubi >= 2 * mean_award:
        return mean_award
    return ubi - ubi * ubi / (4 * mean_award)


# ---------------------------------------------------------------- the budget
@dataclass
class Budget:
    policy: Policy
    receipts: dict[str, float]
    spending: dict[str, float]
    ubi: dict[str, float] = field(default_factory=dict)

    @property
    def total_receipts(self) -> float:
        return sum(self.receipts.values())

    @property
    def total_spending(self) -> float:
        return sum(self.spending.values())

    @property
    def borrowing(self) -> float:
        return self.total_spending - self.total_receipts


def budget(p: Policy = BASELINE) -> Budget:
    ubi_taxable = p.ubi_adult if p.ubi_taxable else 0.0
    person = _person_totals(p, ubi_taxable)
    person_no_ubi = _person_totals(p) if ubi_taxable else person

    base_cgt = 0.15 * BASELINE.cgt_basic_rate + 0.85 * BASELINE.cgt_higher_rate
    br_small = p.business_rates_multiplier / BASELINE.business_rates_multiplier
    br_large = ((p.business_rates_multiplier + p.business_rates_large_supplement)
                / (BASELINE.business_rates_multiplier + BASELINE.business_rates_large_supplement))

    r = dict(BASE_RECEIPTS)
    r["Income tax"] = K_IT * person["it"]
    r["NI (employee & self-employed)"] = K_EE * person["ee"]
    r["NI (employer)"] = K_ER * person["er"]
    r["VAT"] = BASE_RECEIPTS["VAT"] * (0.97 * p.vat_standard / BASELINE.vat_standard
                                       + 0.03 * p.vat_reduced / BASELINE.vat_reduced)
    r["Corporation tax"] = K_CT * _corporation_tax(p)
    r["Council tax"] = BASE_RECEIPTS["Council tax"] * p.council_tax_scale
    r["Business rates"] = BASE_RECEIPTS["Business rates"] * (0.35 * br_small + 0.65 * br_large)
    r["Fuel duty"] = BASE_RECEIPTS["Fuel duty"] * p.fuel_duty_scale
    r["Alcohol & tobacco duty"] = BASE_RECEIPTS["Alcohol & tobacco duty"] * p.alcohol_tobacco_duty_scale
    r["Capital gains tax"] = BASE_RECEIPTS["Capital gains tax"] * (
        0.15 * p.cgt_basic_rate + 0.85 * p.cgt_higher_rate) / base_cgt

    # --- spending
    s = dict(BASE_SPENDING)
    ua, uc_ = p.ubi_adult, p.ubi_child

    sp_level = max(0.0, p.state_pension - (ua if p.ubi_offsets_state_pension else 0.0))
    pension_saving = STATE_PENSION_BN * (p.state_pension - sp_level) / BASELINE.state_pension
    s["State pension & pensioner benefits"] = (BASE_SPENDING["State pension & pensioner benefits"]
                                               - STATE_PENSION_BN
                                               + STATE_PENSION_BN * sp_level / BASELINE.state_pension)

    cb_per_child = CHILD_BENEFIT_PER_CHILD * p.child_benefit_scale
    cb_full = BASE_SPENDING["Child benefit"] * p.child_benefit_scale
    if p.ubi_offsets_child_benefit and cb_per_child > 0:
        s["Child benefit"] = cb_full * max(0.0, cb_per_child - uc_) / cb_per_child
        child_left = max(0.0, uc_ - cb_per_child)
    else:
        s["Child benefit"] = cb_full
        child_left = uc_
    cb_saving = cb_full - s["Child benefit"]

    uc_before = max(0.0, UC_MAX_BN * p.uc_scale - UC_TAPER_BN * p.uc_taper / BASELINE.uc_taper)
    uc_saving = 0.0
    if p.ubi_offsets_uc:
        mean_award = uc_before * 1e9 / (UC_HOUSEHOLDS_M * 1e6)
        ubi_hh = UC_ADULTS_PER_HH * ua + UC_CHILDREN_PER_HH * child_left
        uc_saving = UC_HOUSEHOLDS_M * 1e6 * _uniform_min(mean_award, ubi_hh) / 1e9
    s["Universal Credit & working-age benefits"] = uc_before - uc_saving

    gross_ubi = (ADULTS_M * ua + CHILDREN_M * uc_) * 1e6 / 1e9
    if gross_ubi > 0:
        s["Universal Basic Income"] = gross_ubi
    clawback = K_IT * (person["it"] - person_no_ubi["it"])
    ubi = dict(gross=gross_ubi, uc_saving=uc_saving, cb_saving=cb_saving,
               pension_saving=pension_saving, tax_clawback=clawback,
               net=gross_ubi - uc_saving - cb_saving - pension_saving - clawback)
    return Budget(p, r, s, ubi)


# ------------------------------------------------------- the circular flow
# Who hands each tax to the government, in the economic sense. VAT is collected
# by businesses but mostly paid for by households in the prices they pay.
PAYER_SPLIT = {
    "Income tax": {"Households": 1.0},
    "NI (employee & self-employed)": {"Households": 1.0},
    "NI (employer)": {"Businesses": 1.0},
    "VAT": {"Households": 0.8, "Businesses": 0.2},
    "Corporation tax": {"Businesses": 1.0},
    "Council tax": {"Households": 1.0},
    "Business rates": {"Businesses": 1.0},
    "Fuel duty": {"Households": 0.6, "Businesses": 0.4},
    "Alcohol & tobacco duty": {"Households": 1.0},
    "Capital gains tax": {"Households": 1.0},
    "Stamp duties": {"Households": 0.75, "Businesses": 0.25},
    "Inheritance tax": {"Households": 1.0},
    "Other taxes & receipts": {"Households": 0.5, "Businesses": 0.5},
}

# Where each £ of spending lands: cash to households, public-sector pay,
# purchases from businesses, interest to lenders.
CASH, WAGES, PROCURE, LENDERS = ("Households: cash benefits", "Households: public sector pay",
                                 "Businesses: contracts & supplies", "Lenders: debt interest")
RECIPIENT_SPLIT = {
    "State pension & pensioner benefits": {CASH: 1.0},
    "Universal Credit & working-age benefits": {CASH: 1.0},
    "Disability & incapacity benefits": {CASH: 1.0},
    "Child benefit": {CASH: 1.0},
    "Universal Basic Income": {CASH: 1.0},
    "Health (NHS)": {WAGES: 0.5, PROCURE: 0.5},
    "Education": {WAGES: 0.65, PROCURE: 0.35},
    "Debt interest": {LENDERS: 1.0},
    "Defence": {WAGES: 0.3, PROCURE: 0.7},
    "Police, courts & prisons": {WAGES: 0.65, PROCURE: 0.35},
    "Transport": {WAGES: 0.15, PROCURE: 0.85},
    "Social care": {WAGES: 0.25, PROCURE: 0.75},
    "Housing & environment": {WAGES: 0.25, PROCURE: 0.75},
    "Industry, farming & jobs": {WAGES: 0.2, PROCURE: 0.8},
    "Government admin & international": {WAGES: 0.4, PROCURE: 0.6},
    "Culture, sport & other": {WAGES: 0.4, PROCURE: 0.6},
    "Public sector pensions & other": {CASH: 0.6, PROCURE: 0.4},
}


def recipients(b: Budget) -> dict[str, float]:
    out: dict[str, float] = {}
    for line, amount in b.spending.items():
        for who, share in RECIPIENT_SPLIT[line].items():
            out[who] = out.get(who, 0.0) + amount * share
    return out


def band_impacts(p: Policy, base: Policy = BASELINE) -> list[dict]:
    """Per-adult change in income tax, NI and UBI across the income distribution.

    Direct effects only: benefit withdrawal (UC, pension offsets) and spending
    taxes are not included here; the household profiles show those.
    """
    rows = []
    for mean, n, e, s, d in INCOME_BANDS:
        emp, se, div = mean * e, mean * s, mean * d
        other = mean - emp - se - div

        def direct(pol: Policy, extra: float) -> float:
            t = rules.income_tax(pol, emp + se + other + extra, div)
            return (t["income_tax"] + t["dividend_tax"] + rules.employee_ni(pol, emp)
                    + rules.class4_ni(pol, se))

        before = direct(base, base.ubi_adult if base.ubi_taxable else 0.0)
        after = direct(p, p.ubi_adult if p.ubi_taxable else 0.0)
        ubi = p.ubi_adult - base.ubi_adult
        rows.append(dict(income=mean, adults_m=n, tax_before=before, tax_after=after,
                         tax_change=after - before, ubi=ubi, net_gain=ubi - (after - before)))
    return rows
