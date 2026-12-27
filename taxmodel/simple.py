"""A simplified tax system with three taxes: on income, on consumption and on assets.

Today's detailed rules (``rules.py``, ``policy.py``) stay as the yardstick. This
module describes the alternative and compares it with them.

* **Income**: one tax on all of a person's income. That includes wages, self-
  employed profit, pensions, rent and capital gains, and also company profits.
  Employee and employer NI are folded in. Employer NI is assumed to go into pay,
  as economists expect it mostly does in the end, so each salary rises by the
  employer NI paid on it today. Dividends come out of profits that were already
  taxed in the company, so they are not taxed again.
  The rate can be *flat* (one marginal rate on every £) or *progressive*. In the
  progressive version the marginal rate rises smoothly from a lowest rate to a
  top rate, following an erfc (S-shaped) curve:

      marginal(y) = low + (top − low) · ½·erfc((mid − y) / spread)

* **Consumption**: one rate on all spending except rent and mortgage payments.
  It replaces VAT, fuel duty and alcohol and tobacco duty. Businesses collect it
  and reclaim what they pay on their own purchases, as with VAT today.
* **Assets**: an annual percentage of the value of what someone owns. It
  replaces council tax, business rates, stamp duty and inheritance tax. The base
  is either *property* (gross value, owner pays) or *net wealth* (property less
  mortgages, plus savings and shares; pensions are excluded). An optional
  tax-free allowance applies per household.
* **UBI**: a payment to every adult and child. Child benefit is abolished (the child
  UBI replaces it). The state pension is kept as a top-up over the UBI. UBI counts
  against Universal Credit £ for £.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, replace
from math import erf, exp, pi, sqrt

from . import economy, rules
from .accounts import (BENEFIT, HOUSING, INCOME, PAY, PROFIT, SAVINGS, SHORTFALL, SPEND,
                       SUPPLIER, TAX, UBI, Account, Flow)
from .economy import Budget
from .policy import BASELINE
from .profiles import Business, Household

# ------------------------------------------------------------------ buckets
INCOME_B, CONSUMPTION_B, ASSETS_B, OTHER_B = (
    "Taxes on income", "Taxes on consumption", "Taxes on assets", "Other receipts")
BUCKETS = [INCOME_B, CONSUMPTION_B, ASSETS_B, OTHER_B]

# Every tax, today's and the simplified system's, belongs to one bucket.
BUCKET_OF = {
    # today
    "Income tax": INCOME_B, "NI (employee & self-employed)": INCOME_B,
    "NI (employer)": INCOME_B, "Corporation tax": INCOME_B, "Capital gains tax": INCOME_B,
    "VAT": CONSUMPTION_B, "Fuel duty": CONSUMPTION_B, "Alcohol & tobacco duty": CONSUMPTION_B,
    "Council tax": ASSETS_B, "Business rates": ASSETS_B, "Stamp duties": ASSETS_B,
    "Inheritance tax": ASSETS_B,
    "Other taxes & receipts": OTHER_B,
    # simplified
    "Income tax: people": INCOME_B, "Income tax: company profits": INCOME_B,
    "Consumption tax": CONSUMPTION_B,
    "Asset tax: households": ASSETS_B, "Asset tax: business property": ASSETS_B,
    "Other receipts (not modelled)": OTHER_B,
}
# Names used in the player accounts of the simplified system.
T_INCOME, T_CONSUMPTION, T_ASSETS = "Income tax", "Consumption tax", "Asset tax"
BUCKET_OF.setdefault(T_CONSUMPTION, CONSUMPTION_B)
BUCKET_OF.setdefault(T_ASSETS, ASSETS_B)


# ------------------------------------------------------------------- policy
@dataclass(frozen=True)
class SimplePolicy:
    # --- income
    progressive: bool = False
    flat_rate: float = 0.30           # marginal = average rate in flat mode
    low_rate: float = 0.0             # progressive: marginal rate on the first £
    top_rate: float = 0.50            # progressive: marginal rate on very high incomes
    midpoint: float = 40_000          # income where the marginal rate is halfway up
    spread: float = 30_000            # how gradually it rises
    # --- consumption
    consumption_rate: float = 0.20    # on the pre-tax price
    # --- assets
    asset_rate: float = 0.012         # per year, of the base
    asset_base: str = "property"      # "property" or "wealth"
    asset_allowance: float = 0.0      # per household
    # --- UBI
    ubi_adult: float = 0.0
    ubi_child: float = 0.0

    def with_changes(self, **kw) -> "SimplePolicy":
        return replace(self, **kw)

    @classmethod
    def field_names(cls) -> list[str]:
        return [f.name for f in fields(cls)]


# ---------------------------------------------------------- income schedule
def _F(s: float) -> float:
    """Antiderivative of ½(1 + erf(s)) = ½·erfc(−s)."""
    return 0.5 * (s + s * erf(s) + exp(-s * s) / sqrt(pi))


def marginal_rate_at(p: SimplePolicy, y: float) -> float:
    if not p.progressive:
        return p.flat_rate
    w = max(p.spread, 1.0)
    return p.low_rate + (p.top_rate - p.low_rate) * 0.5 * (1 + erf((y - p.midpoint) / w))


def income_tax(p: SimplePolicy, y: float) -> float:
    """Tax on income y: the integral of the marginal rate from 0 to y."""
    y = max(0.0, y)
    if not p.progressive:
        return p.flat_rate * y
    w = max(p.spread, 1.0)
    return p.low_rate * y + (p.top_rate - p.low_rate) * w * (
        _F((y - p.midpoint) / w) - _F(-p.midpoint / w))


# ----------------------------------------------------------- today's rates
def today_employee_rates(salaries) -> list[dict]:
    """Today's income tax + all NI, measured against the full cost of a job.

    Comparable with the simplified schedule, where employer NI is folded into pay.
    """
    out = []
    for s in salaries:
        eni = rules.employer_ni(BASELINE, s)
        tax = (rules.income_tax(BASELINE, s)["income_tax"] + rules.employee_ni(BASELINE, s) + eni)
        out.append(dict(salary=s, cost=s + eni, tax=tax))
    return out


# ---------------------------------------------------------- helpers: people
def _pay(a) -> float:
    """Salary plus the employer NI paid on it today."""
    return a.employment + rules.employer_ni(BASELINE, a.employment)


def _asset_base(p: SimplePolicy, h: Household) -> float:
    if p.asset_base == "wealth":
        return h.property_value - h.mortgage_debt + h.financial_wealth
    return h.property_value


def asset_tax(p: SimplePolicy, base: float) -> float:
    return max(0.0, base - p.asset_allowance) * p.asset_rate


def price(p: SimplePolicy, key: str, baseline_spend: float) -> dict:
    """A spending line re-priced: today's pre-tax cost plus the consumption tax."""
    net = rules.price_spending(BASELINE, key, baseline_spend)["net"]
    tax = net * p.consumption_rate
    return {"total": net + tax, "net": net, "tax": tax}


# ---------------------------------------------------------------- households
def household_account(h: Household, p: SimplePolicy, extra_earnings: float = 0.0) -> Account:
    adults = list(h.adults)
    if extra_earnings:
        a0 = adults[0]
        if a0.self_employment and not a0.employment:
            adults[0] = replace(a0, self_employment=a0.self_employment + extra_earnings)
        else:
            adults[0] = replace(a0, employment=a0.employment + extra_earnings)

    inflows: list[Flow] = []
    it_total = 0.0
    net_earnings = unearned = earned = 0.0
    for a in adults:
        sp = max(0.0, BASELINE.state_pension - p.ubi_adult) if a.state_pension else 0.0
        pay = _pay(a)
        taxable = pay + a.self_employment + a.private_pension + a.rental + a.capital_gains + sp
        it = income_tax(p, taxable)
        it_total += it
        who = f" ({a.name})" if len(adults) > 1 else ""
        for label, amount, kind in [
            ("Pay", pay, INCOME),
            ("Self-employed profit", a.self_employment, INCOME),
            ("Workplace pension", a.private_pension, INCOME), ("Rental profit", a.rental, INCOME),
            ("Dividends", a.dividends, INCOME),
            ("Capital gains", a.capital_gains, INCOME),
            ("State pension top-up" if p.ubi_adult else "State pension", sp, BENEFIT),
            ("PIP (disability)", a.pip, BENEFIT),
        ]:
            if amount > 0.5:
                inflows.append(Flow(label + who, amount, kind))
        earn = pay + a.self_employment
        earned += earn
        net_earnings += earn - (it * earn / taxable if taxable else 0.0)
        unearned += a.private_pension + a.rental + a.dividends

    # No child benefit: the child UBI is the simplified system's child benefit.
    child_ubi = p.ubi_child * h.children
    ubi_adults = p.ubi_adult * len(adults)
    uc = 0.0
    if h.claims_uc:
        unearned_uc = unearned + ubi_adults + child_ubi
        uc = rules.universal_credit(BASELINE, len(adults), h.children,
                                    any(a.lcwra for a in adults), h.uc_housing,
                                    net_earnings, unearned_uc)
    for label, amount, kind in [("Universal Credit", uc, BENEFIT),
                                ("UBI (adults)", ubi_adults, UBI),
                                ("UBI (children)", child_ubi, UBI)]:
        if amount > 0.5:
            inflows.append(Flow(label, amount, kind))

    outflows: list[Flow] = []
    gov = "Government"
    if it_total > 0.5:
        outflows.append(Flow("Income tax", it_total, TAX, {T_INCOME: it_total}, gov))
    at = asset_tax(p, _asset_base(p, h))
    if at > 0.5:
        outflows.append(Flow("Asset tax", at, TAX, {T_ASSETS: at}, gov))
    if h.housing > 0:
        dest = "Landlord" if "Rent" in h.housing_label else "Mortgage lender"
        outflows.append(Flow(h.housing_label, h.housing, HOUSING, {}, dest))
    for key, amount in h.spending.items():
        pr = price(p, key, amount)
        tx = {T_CONSUMPTION: pr["tax"]} if pr["tax"] > 0.005 else {}
        outflows.append(Flow(rules.SPENDING_CATEGORIES[key]["label"], pr["total"], SPEND, tx,
                             "Shops & services"))

    total_in = sum(f.amount for f in inflows)
    left = total_in - sum(f.amount for f in outflows)
    if left >= 0:
        outflows.append(Flow("Savings & pension saving", left, SAVINGS, {}, "Savings"))
    else:
        inflows.append(Flow("Savings drawn / debt", -left, SHORTFALL))
    direct = sum(f.amount for f in outflows if f.kind == TAX)
    return Account(h, p, inflows, outflows,
                   extra=dict(disposable=total_in - direct, universal_credit=uc, earned=earned))


def household_marginal_rate(h: Household, p: SimplePolicy, step: float = 1_000.0) -> float:
    """Share of an extra £1,000 of salary (and the pay that replaces employer NI on it)
    lost to tax and benefit withdrawal."""
    lo = household_account(h, p).extra
    hi = household_account(h, p, extra_earnings=step).extra
    return 1 - (hi["disposable"] - lo["disposable"]) / (hi["earned"] - lo["earned"])


# ---------------------------------------------------------------- businesses
def _today_wage_cost(b: Business) -> float:
    wages = b.employees * b.avg_salary
    eni = b.employees * rules.employer_ni(BASELINE, b.avg_salary)
    if b.small_employer:
        eni = max(0.0, eni - BASELINE.employment_allowance)
    return wages + eni


def business_account(b: Business, p: SimplePolicy) -> Account:
    t = p.consumption_rate
    out_tax, in_tax = b.sales * t, b.purchases * t
    pay = _today_wage_cost(b)                   # same cost to the firm as today
    staff_tax = b.employees * income_tax(p, pay / b.employees)
    at = b.owned_property * p.asset_rate
    profit = b.sales - b.purchases - pay - b.premises_rent - at - b.other_costs - b.profit_shifted
    profit_tax = income_tax(p, profit) if profit > 0 else 0.0
    after = profit - profit_tax
    dividends = max(0.0, after) * b.payout_ratio
    retained = after - dividends

    gov = "Government"
    inflows = [Flow("Sales (before tax)", b.sales, INCOME),
               Flow("Consumption tax charged to customers", out_tax, INCOME)]
    outflows = [
        Flow("Suppliers & energy", b.purchases + in_tax, SUPPLIER, {}, "Other businesses"),
        Flow("Staff take-home pay", pay - staff_tax, PAY, {}, "Staff households"),
        Flow("Staff income tax (PAYE)", staff_tax, TAX, {T_INCOME: staff_tax}, gov),
        Flow("Premises rent", b.premises_rent, SUPPLIER, {}, "Other businesses"),
        Flow("Asset tax on property", at, TAX, {T_ASSETS: at}, gov),
        Flow("Other costs", b.other_costs, SUPPLIER, {}, "Other businesses"),
        Flow("Royalties & interest to group abroad", b.profit_shifted, SUPPLIER, {}, "Overseas group"),
        Flow("Net consumption tax paid", out_tax - in_tax, TAX, {T_CONSUMPTION: out_tax - in_tax}, gov),
        Flow("Income tax on profits", profit_tax, TAX, {T_INCOME: profit_tax}, gov),
        Flow(f"Dividends to {b.owner_label.lower()}", dividends, PROFIT, {}, b.owner_label),
    ]
    if retained >= 0:
        outflows.append(Flow("Retained for investment", retained, PROFIT, {}, "Reinvestment"))
    else:
        inflows.append(Flow("Loss (drawn from reserves)", -retained, SHORTFALL))
    outflows = [f for f in outflows if f.amount > 0.5]
    return Account(b, p, inflows, outflows, extra=dict(profit=profit))


def account(profile, p: SimplePolicy) -> Account:
    if isinstance(profile, Business):
        return business_account(profile, p)
    return household_account(profile, p)


def today_account(profile) -> Account:
    """Today's account, with employer NI shown as part of pay so it compares like for like."""
    from .accounts import account as today
    acc = today(profile, BASELINE)
    if acc.hidden_employer_ni > 0.5:
        acc.inflows.insert(0, Flow("Employer NI on pay", acc.hidden_employer_ni,
                                   INCOME))
        acc.outflows.insert(0, Flow("Employer NI", acc.hidden_employer_ni, TAX,
                                    {"NI (employer)": acc.hidden_employer_ni}, "Government"))
    return acc


# ---------------------------------------------------------- whole economy
# Capital gains by income band (share of band income), scaled to ≈£75bn a year.
_GAIN_SHARE = {120_000: 0.02, 170_000: 0.04, 240_000: 0.07, 380_000: 0.12,
               700_000: 0.20, 2_500_000: 0.35}
_raw_gains = sum(n * m * _GAIN_SHARE.get(m, 0.0) for m, n, *_ in economy.INCOME_BANDS) * 1e6
GAINS_SCALE = 75e9 / economy.K_IT / _raw_gains

# Households by non-pension wealth: (millions of households, gross property value,
# mortgage debt, financial wealth). Deciles of 2.8m, top decile split 9% / 1%.
# Stylised from the ONS Wealth and Assets Survey: ≈£8tn of property,
# £1.6tn of mortgages, £3.5tn of savings and shares.
WEALTH_BANDS = [
    (2.80, 0, 0, 1_000), (2.80, 0, 0, 5_000), (2.80, 30_000, 10_000, 10_000),
    (2.80, 100_000, 60_000, 15_000), (2.80, 180_000, 90_000, 25_000),
    (2.80, 240_000, 100_000, 40_000), (2.80, 300_000, 90_000, 60_000),
    (2.80, 380_000, 80_000, 100_000), (2.80, 520_000, 70_000, 180_000),
    (2.52, 900_000, 90_000, 400_000), (0.28, 2_900_000, 0, 4_400_000),
]
COMMERCIAL_PROPERTY_BN = 1_200.0      # premises owned by businesses
CONSUMPTION_BASE_BN = 1_080.0         # spending (excl. housing) before tax; 20% = today's £216bn
OTHER_RECEIPTS_BN = economy.BASE_RECEIPTS["Other taxes & receipts"]
# Business profits change when rates and duties go and the asset tax arrives.
_BASE_PROFITS_BN = economy.K_CT * sum(n * 1e3 * pr for pr, n in economy.COMPANY_BANDS) / 1e9
BUSINESS_FUEL_DUTY_BN = 0.4 * economy.BASE_RECEIPTS["Fuel duty"]


def _band_income(mean: float, e: float, d: float) -> dict:
    emp = mean * e
    div = mean * d
    eni = rules.employer_ni(BASELINE, emp)
    gains = mean * _GAIN_SHARE.get(mean, 0.0) * GAINS_SCALE
    return dict(taxable=mean - div + eni + gains, eni=eni, gains=gains, emp=emp, div=div)


def receipts(p: SimplePolicy) -> dict[str, float]:
    people = sum(n * income_tax(p, _band_income(m, e, d)["taxable"])
                 for m, n, e, s, d in economy.INCOME_BANDS) * 1e6 / 1e9 * economy.K_IT

    biz_assets = COMMERCIAL_PROPERTY_BN * p.asset_rate
    delta = (economy.BASE_RECEIPTS["Business rates"] + BUSINESS_FUEL_DUTY_BN - biz_assets)
    scale = 1 + delta / _BASE_PROFITS_BN
    companies = economy.K_CT * sum(n * 1e3 * income_tax(p, pr * scale)
                                   for pr, n in economy.COMPANY_BANDS) / 1e9

    hh_assets = 0.0
    for n, prop, mort, fin in WEALTH_BANDS:
        base = prop - mort + fin if p.asset_base == "wealth" else prop
        hh_assets += n * 1e6 * asset_tax(p, base)
    return {
        "Income tax: people": people,
        "Income tax: company profits": companies,
        "Consumption tax": CONSUMPTION_BASE_BN * p.consumption_rate,
        "Asset tax: households": hh_assets / 1e9,
        "Asset tax: business property": biz_assets,
        "Other receipts (not modelled)": OTHER_RECEIPTS_BN,
    }


def budget(p: SimplePolicy) -> Budget:
    # Benefit spending and the UBI's cost come from the detailed model, using its
    # UBI offsets: tops up the state pension, counted against UC. Child benefit is
    # abolished outright (the child UBI takes its place), so all of it is saved.
    old = BASELINE.with_changes(ubi_adult=p.ubi_adult, ubi_child=p.ubi_child, ubi_taxable=False,
                                ubi_offsets_uc=True, ubi_offsets_child_benefit=True,
                                ubi_offsets_state_pension=True, child_benefit_scale=0.0)
    detailed = economy.budget(old)
    spending = {k: v for k, v in detailed.spending.items() if k != "Child benefit"}
    ubi = dict(detailed.ubi)
    ubi["cb_saving"] = economy.BASE_SPENDING["Child benefit"]
    ubi["tax_clawback"] = 0.0
    ubi["net"] = ubi["gross"] - ubi["uc_saving"] - ubi["cb_saving"] - ubi["pension_saving"]
    return Budget(p, receipts(p), spending, ubi)


def by_bucket(receipts_: dict[str, float]) -> dict[str, float]:
    out = {b: 0.0 for b in BUCKETS}
    for k, v in receipts_.items():
        out[BUCKET_OF[k]] += v
    return out


TODAY = economy.budget(BASELINE)


def balance(p: SimplePolicy, target: float | None = None) -> SimplePolicy:
    """Set the income-tax rate (flat rate, or top rate if progressive) so that
    borrowing matches `target` (default: today's)."""
    target = TODAY.borrowing if target is None else target
    field = "top_rate" if p.progressive else "flat_rate"
    lo, hi = 0.0, 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        if budget(p.with_changes(**{field: mid})).borrowing > target:
            lo = mid
        else:
            hi = mid
    return p.with_changes(**{field: round(hi, 3)})


# ------------------------------------------------------------------ presets
def _presets() -> dict[str, SimplePolicy]:
    flat = SimplePolicy()
    prog = SimplePolicy(progressive=True, low_rate=0.0, midpoint=45_000, spread=35_000)
    ubi5 = dict(ubi_adult=5_000, ubi_child=2_500)
    ubi10 = dict(ubi_adult=10_000, ubi_child=5_000)
    return {
        "Same revenue as today: flat income tax": balance(flat),
        "Same revenue as today: progressive income tax": balance(prog),
        "UBI £5,000 (child £2,500), flat tax": balance(flat.with_changes(**ubi5)),
        "UBI £5,000 (child £2,500), progressive tax": balance(prog.with_changes(**ubi5)),
        "UBI £10,000 (child £5,000), flat tax": balance(flat.with_changes(**ubi10)),
        "UBI £5,000, wealth tax 1% over £500k, flat tax": balance(flat.with_changes(
            **ubi5, asset_base="wealth", asset_allowance=500_000, asset_rate=0.01)),
    }


SIMPLE_PRESETS = _presets()
DEFAULT = next(iter(SIMPLE_PRESETS.values()))


# Who pays each simplified tax, for the circular-flow chart.
economy.PAYER_SPLIT.update({
    "Income tax: people": {"Households": 1.0},
    "Income tax: company profits": {"Businesses": 1.0},
    "Consumption tax": {"Households": 0.8, "Businesses": 0.2},
    "Asset tax: households": {"Households": 1.0},
    "Asset tax: business property": {"Businesses": 1.0},
    "Other receipts (not modelled)": {"Households": 0.5, "Businesses": 0.5},
})
