"""Annual money in / money out for one household or business, under a Policy.

An :class:`Account` is a list of inflows and outflows that balance. Each flow
carries the part of it that is tax (by tax type), which is what the Sankey
charts and the "where does my tax go" view use.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from . import rules
from .policy import BASELINE, Policy
from .profiles import Business, Household

# Kinds of flow, used for colouring.
INCOME, BENEFIT, UBI, TAX, HOUSING, SPEND, SAVINGS, SHORTFALL, SUPPLIER, PAY, PROFIT = (
    "income", "benefit", "ubi", "tax", "housing", "spend", "savings", "shortfall",
    "supplier", "pay", "profit")


@dataclass
class Flow:
    label: str
    amount: float
    kind: str
    taxes: dict[str, float] = field(default_factory=dict)  # tax type -> £ within amount
    destination: str = ""   # who ends up with the non-tax part

    @property
    def tax(self) -> float:
        return sum(self.taxes.values())


@dataclass
class Account:
    profile: Household | Business
    policy: Policy
    inflows: list[Flow]
    outflows: list[Flow]
    hidden_employer_ni: float = 0.0   # paid by the employer on top of gross pay
    extra: dict = field(default_factory=dict)

    @property
    def total_in(self) -> float:
        return sum(f.amount for f in self.inflows)

    @property
    def gross_income(self) -> float:
        return sum(f.amount for f in self.inflows if f.kind != SHORTFALL)

    def taxes_by_type(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for f in self.outflows:
            for k, v in f.taxes.items():
                out[k] = out.get(k, 0.0) + v
        return out

    @property
    def total_tax(self) -> float:
        return sum(self.taxes_by_type().values())

    @property
    def savings(self) -> float:
        return sum(f.amount for f in self.outflows if f.kind in (SAVINGS, PROFIT)) - \
            sum(f.amount for f in self.inflows if f.kind == SHORTFALL)

    def balance_error(self) -> float:
        return self.total_in - sum(f.amount for f in self.outflows)


# ----------------------------------------------------------------- households
def _person_taxes(p: Policy, a, state_pension: float, ubi_taxable: float) -> dict:
    non_savings = (a.employment + a.self_employment + a.private_pension + a.rental
                   + state_pension + ubi_taxable)
    it = rules.income_tax(p, non_savings, a.dividends)
    taxable = rules.taxable_income(p, non_savings, a.dividends)
    return dict(
        income_tax=it["income_tax"],
        dividend_tax=it["dividend_tax"],
        cgt=rules.capital_gains_tax(p, a.capital_gains, taxable),
        ni=rules.employee_ni(p, a.employment) + rules.class4_ni(p, a.self_employment),
        total_income=non_savings + a.dividends,
    )


def household_account(h: Household, p: Policy = BASELINE, extra_earnings: float = 0.0) -> Account:
    """`extra_earnings` adds £ to the first adult's pay (used for marginal rates)."""
    adults = list(h.adults)
    if extra_earnings:
        a0 = adults[0]
        if a0.self_employment and not a0.employment:
            adults[0] = replace(a0, self_employment=a0.self_employment + extra_earnings)
        else:
            adults[0] = replace(a0, employment=a0.employment + extra_earnings)

    inflows: list[Flow] = []
    taxes = dict(income_tax=0.0, dividend_tax=0.0, cgt=0.0, ni=0.0)
    hidden_employer_ni = 0.0
    net_earnings = 0.0
    unearned_for_uc = 0.0
    incomes_for_hicbc = []

    # --- benefits that depend on the UBI design
    ubi_child_total = p.ubi_child * h.children
    cb = rules.child_benefit(p, h.children)
    if p.ubi_offsets_child_benefit:
        cb_after = max(0.0, cb - ubi_child_total)
        child_ubi_left = max(0.0, ubi_child_total - cb)
    else:
        cb_after, child_ubi_left = cb, ubi_child_total

    for a in adults:
        sp = 0.0
        if a.state_pension:
            sp = p.state_pension
            if p.ubi_offsets_state_pension:
                sp = max(0.0, sp - p.ubi_adult)
        t = _person_taxes(p, a, sp, p.ubi_adult if p.ubi_taxable else 0.0)
        for k in taxes:
            taxes[k] += t[k]
        incomes_for_hicbc.append(t["total_income"])
        hidden_employer_ni += rules.employer_ni(p, a.employment)

        who = f" ({a.name})" if len(adults) > 1 else ""
        for label, amount, kind in [
            ("Salary", a.employment, INCOME), ("Self-employed profit", a.self_employment, INCOME),
            ("Workplace pension", a.private_pension, INCOME), ("Rental profit", a.rental, INCOME),
            ("Dividends", a.dividends, INCOME), ("Capital gains", a.capital_gains, INCOME),
            ("State pension", sp, BENEFIT), ("PIP (disability)", a.pip, BENEFIT),
        ]:
            if amount > 0.5:
                inflows.append(Flow(label + who, amount, kind))

        # Earnings net of the tax on them, for Universal Credit.
        share = a.earnings / t["total_income"] if t["total_income"] else 0.0
        net_earnings += a.earnings - t["ni"] - t["income_tax"] * share
        unearned_for_uc += a.private_pension + a.rental + a.dividends

    ubi_adults = p.ubi_adult * len(adults)
    if p.ubi_offsets_uc:
        unearned_for_uc += ubi_adults + child_ubi_left

    uc = 0.0
    if h.claims_uc:
        uc = rules.universal_credit(p, len(adults), h.children, any(a.lcwra for a in adults),
                                    h.uc_housing, net_earnings, unearned_for_uc)
    hicbc = rules.child_benefit_charge(cb_after, max(incomes_for_hicbc or [0]))

    for label, amount, kind in [("Universal Credit", uc, BENEFIT),
                                ("Child benefit", cb_after, BENEFIT),
                                ("UBI (adults)", ubi_adults, UBI),
                                ("UBI (children)", ubi_child_total, UBI)]:
        if amount > 0.5:
            inflows.append(Flow(label, amount, kind))

    # --- outgoings
    outflows: list[Flow] = []
    gov = "Government"
    for label, key, name in [("Income tax", "income_tax", "Income tax"),
                             ("Dividend tax", "dividend_tax", "Income tax"),
                             ("Capital gains tax", "cgt", "Capital gains tax"),
                             ("National Insurance", "ni", "NI (employee & self-employed)")]:
        if taxes[key] > 0.5:
            outflows.append(Flow(label, taxes[key], TAX, {name: taxes[key]}, gov))
    if hicbc > 0.5:
        outflows.append(Flow("Child benefit charge", hicbc, TAX, {"Income tax": hicbc}, gov))
    ct = h.council_tax * p.council_tax_scale
    if ct > 0.5:
        outflows.append(Flow("Council tax", ct, TAX, {"Council tax": ct}, gov))
    if h.housing > 0:
        dest = "Landlord" if "Rent" in h.housing_label else "Mortgage lender"
        outflows.append(Flow(h.housing_label, h.housing, HOUSING, {}, dest))

    for key, base_amount in h.spending.items():
        priced = rules.price_spending(p, key, base_amount)
        cat = rules.SPENDING_CATEGORIES[key]
        tx = {}
        if priced["vat"] > 0.005:
            tx["VAT"] = priced["vat"]
        if priced["duty"] > 0.005:
            tx["Fuel duty" if cat["duty"] == "fuel" else "Alcohol & tobacco duty"] = priced["duty"]
        outflows.append(Flow(cat["label"], priced["total"], SPEND, tx, "Shops & services"))

    total_in = sum(f.amount for f in inflows)
    total_out = sum(f.amount for f in outflows)
    left = total_in - total_out
    if left >= 0:
        outflows.append(Flow("Savings & pension saving", left, SAVINGS, {}, "Savings"))
    else:
        inflows.append(Flow("Savings drawn / debt", -left, SHORTFALL))

    direct = sum(f.amount for f in outflows if f.kind == TAX)
    return Account(h, p, inflows, outflows, hidden_employer_ni,
                   extra=dict(disposable=total_in - direct, universal_credit=uc))


def marginal_rate(h: Household, p: Policy = BASELINE, step: float = 1_000.0) -> float:
    """Share of an extra £1,000 of the first adult's earnings lost to tax and benefit withdrawal."""
    lo = household_account(h, p).extra["disposable"]
    hi = household_account(h, p, extra_earnings=step).extra["disposable"]
    return 1 - (hi - lo) / step


# ------------------------------------------------------------------ businesses
def business_account(b: Business, p: Policy = BASELINE) -> Account:
    out_vat = b.sales * b.sales_vat_share * p.vat_standard
    in_vat = b.purchases * b.purchases_vat_share * p.vat_standard
    wages = b.employees * b.avg_salary

    staff = rules.income_tax(p, b.avg_salary)["income_tax"]
    staff_ni = rules.employee_ni(p, b.avg_salary)
    paye_it, paye_ni = staff * b.employees, staff_ni * b.employees
    emp_ni = b.employees * rules.employer_ni(p, b.avg_salary)
    if b.small_employer:
        emp_ni = max(0.0, emp_ni - p.employment_allowance)
    rates = rules.business_rates(p, b.rateable_value)
    fuel = b.fuel_duty * p.fuel_duty_scale

    profit = (b.sales - b.purchases - wages - emp_ni - b.premises_rent - rates - fuel
              - b.other_costs - b.profit_shifted)
    ct = rules.corporation_tax(p, profit)
    after_tax = profit - ct
    dividends = max(0.0, after_tax) * b.payout_ratio
    retained = after_tax - dividends

    gov = "Government"
    inflows = [Flow("Sales (ex VAT)", b.sales, INCOME),
               Flow("VAT charged to customers", out_vat, INCOME)]
    outflows = [
        Flow("Suppliers & energy", b.purchases + in_vat, SUPPLIER, {}, "Other businesses"),
        Flow("Staff take-home pay", wages - paye_it - paye_ni, PAY, {}, "Staff households"),
        Flow("Staff income tax (PAYE)", paye_it, TAX, {"Income tax": paye_it}, gov),
        Flow("Staff NI (PAYE)", paye_ni, TAX, {"NI (employee & self-employed)": paye_ni}, gov),
        Flow("Employer NI", emp_ni, TAX, {"NI (employer)": emp_ni}, gov),
        Flow("Premises rent", b.premises_rent, SUPPLIER, {}, "Other businesses"),
        Flow("Business rates", rates, TAX, {"Business rates": rates}, gov),
        Flow("Fuel duty", fuel, TAX, {"Fuel duty": fuel}, gov),
        Flow("Other costs", b.other_costs, SUPPLIER, {}, "Other businesses"),
        Flow("Royalties & interest to group abroad", b.profit_shifted, SUPPLIER, {}, "Overseas group"),
        Flow("Net VAT paid to HMRC", out_vat - in_vat, TAX, {"VAT": out_vat - in_vat}, gov),
        Flow("Corporation tax", ct, TAX, {"Corporation tax": ct}, gov),
        Flow(f"Dividends to {b.owner_label.lower()}", dividends, PROFIT, {}, b.owner_label),
    ]
    if retained >= 0:
        outflows.append(Flow("Retained for investment", retained, PROFIT, {}, "Reinvestment"))
    else:
        inflows.append(Flow("Loss (drawn from reserves)", -retained, SHORTFALL))
    outflows = [f for f in outflows if f.amount > 0.5]
    return Account(b, p, inflows, outflows,
                   extra=dict(profit=profit, gross_wages=wages,
                              input_vat=in_vat, output_vat=out_vat))


def account(profile, p: Policy = BASELINE) -> Account:
    if isinstance(profile, Business):
        return business_account(profile, p)
    return household_account(profile, p)
