"""Stereotypical players in the UK economy.

All money is £ per year, at 2025/26 prices. Spending figures are what the
household pays today, tax included. They are illustrative, loosely based on
ONS Family Spending, not measured households.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Adult:
    name: str
    employment: float = 0.0        # gross salary
    self_employment: float = 0.0   # trading profit
    private_pension: float = 0.0
    rental: float = 0.0            # rental profit
    dividends: float = 0.0
    capital_gains: float = 0.0     # realised gains
    state_pension: bool = False
    pip: float = 0.0               # Personal Independence Payment (not means tested)
    lcwra: bool = False            # too ill to work: extra UC element

    @property
    def earnings(self) -> float:
        return self.employment + self.self_employment


@dataclass(frozen=True)
class Household:
    key: str
    name: str
    icon: str
    description: str
    adults: tuple[Adult, ...]
    children: int = 0
    housing_label: str = "Rent"
    housing: float = 0.0           # rent or mortgage payments (no VAT)
    council_tax: float = 0.0       # today's bill
    spending: dict = field(default_factory=dict)  # category key -> £ today
    claims_uc: bool = False
    uc_housing: float = 0.0        # rent counted by UC's housing element
    # Assets, for the asset tax in the simplified system. Renters own no property:
    # their landlord does (and is shown in the landlord's own profile, if any).
    property_value: float = 0.0    # all property owned (home plus any lettings)
    mortgage_debt: float = 0.0
    financial_wealth: float = 0.0  # savings, shares, business equity (not pensions)
    kind: str = "household"


@dataclass(frozen=True)
class Business:
    key: str
    name: str
    icon: str
    description: str
    sales: float                   # ex VAT
    sales_vat_share: float         # share of sales at standard rate
    purchases: float               # supplies & energy, ex VAT
    purchases_vat_share: float
    employees: int
    avg_salary: float
    small_employer: bool           # gets the Employment Allowance
    premises_rent: float
    rateable_value: float
    fuel_duty: float               # duty paid today on vans/lorries (not reclaimable)
    other_costs: float             # depreciation, interest, fees
    profit_shifted: float = 0.0    # royalties/interest paid to overseas group companies
    payout_ratio: float = 0.8
    owner_label: str = "Owner"
    unit: str = "£"
    owned_property: float = 0.0    # value of premises it owns (rented premises: landlord pays)
    kind: str = "business"


HOUSEHOLDS: list[Household] = [
    Household(
        "shared_house", "Twenty-something in a shared house", "🧑",
        "Single, 26, junior office job on £28k, renting a room in a four-bed house.",
        (Adult("Alex", employment=28_000),),
        housing_label="Rent (room)", housing=8_400, council_tax=650,
        spending=dict(food=2_600, energy=600, bills=700, transport=1_500, alc_tob=900,
                      goods=1_200, leisure=3_200),
        financial_wealth=8_000),
    Household(
        "young_couple", "Young couple renting a flat", "👫",
        "Two professionals on £38k and £33k, renting a one-bed flat, saving for a deposit.",
        (Adult("Sam", employment=38_000), Adult("Priya", employment=33_000)),
        housing_label="Rent", housing=16_800, council_tax=1_900,
        spending=dict(food=5_200, energy=1_500, bills=1_100, fuel=1_400, transport=1_800,
                      alc_tob=1_200, goods=3_000, leisure=8_000),
        financial_wealth=25_000),
    Household(
        "single_parent", "Single parent, two children", "👩‍👧‍👦",
        "Works 22 hours a week on the minimum wage, renting privately, claims Universal Credit.",
        (Adult("Jo", employment=14_000),), children=2,
        housing_label="Rent", housing=10_800, council_tax=1_100,
        spending=dict(food=6_000, energy=1_500, bills=900, fuel=900, transport=600,
                      alc_tob=400, goods=3_200, leisure=2_500, childcare=2_400),
        claims_uc=True, uc_housing=9_000,
        financial_wealth=1_000),
    Household(
        "family", "Middle-aged couple, two children", "👨‍👩‍👧‍👦",
        "Earners on £48k and £26k (part-time), mortgage on a three-bed semi. The 'typical family'.",
        (Adult("Chris", employment=48_000), Adult("Dana", employment=26_000)), children=2,
        housing_label="Mortgage", housing=15_600, council_tax=2_280,
        spending=dict(food=8_500, energy=2_200, bills=1_500, fuel=2_600, transport=1_800,
                      alc_tob=1_100, goods=4_500, leisure=7_500, childcare=2_000),
        property_value=320_000, mortgage_debt=180_000, financial_wealth=30_000),
    Household(
        "tradesperson", "Self-employed plumber and family", "🔧",
        "Self-employed on £42k profit, partner works part-time on £16k, one child.",
        (Adult("Lee", self_employment=42_000), Adult("Kim", employment=16_000)), children=1,
        housing_label="Mortgage", housing=11_000, council_tax=2_000,
        spending=dict(food=6_500, energy=2_000, bills=1_300, fuel=3_000, transport=900,
                      alc_tob=1_300, goods=3_200, leisure=5_500, childcare=1_500),
        property_value=260_000, mortgage_debt=120_000, financial_wealth=20_000),
    Household(
        "professional", "Higher-rate professional family", "🩺",
        "Hospital consultant on £95k and a teacher on £32k, two children, large mortgage.",
        (Adult("Ravi", employment=95_000), Adult("Ellen", employment=32_000)), children=2,
        housing_label="Mortgage", housing=26_400, council_tax=3_300,
        spending=dict(food=10_500, energy=2_800, bills=1_900, fuel=2_600, transport=3_000,
                      alc_tob=1_400, goods=7_000, leisure=15_000, childcare=4_000),
        property_value=750_000, mortgage_debt=450_000, financial_wealth=120_000),
    Household(
        "long_term_sick", "Out of work, long-term sick", "🩼",
        "Single, unable to work through illness. Universal Credit (with the health element) "
        "and PIP, living in social housing.",
        (Adult("Pat", pip=5_361, lcwra=True),),
        housing_label="Rent (social)", housing=6_500, council_tax=400,
        spending=dict(food=3_800, energy=1_600, bills=700, transport=1_800, alc_tob=600,
                      goods=2_200, leisure=1_800),
        claims_uc=True, uc_housing=6_500,
        financial_wealth=500),
    Household(
        "pensioners", "Retired couple", "👵",
        "Both on the full new state pension, plus a modest workplace pension. Mortgage paid off.",
        (Adult("Bill", private_pension=9_000, state_pension=True),
         Adult("Maggie", private_pension=3_000, state_pension=True)),
        housing_label="Housing (owned outright)", housing=0, council_tax=2_280,
        spending=dict(food=6_000, energy=2_200, bills=1_200, fuel=1_500, transport=600,
                      alc_tob=900, goods=3_500, leisure=8_000),
        property_value=350_000, financial_wealth=80_000),
    Household(
        "wealthy_retiree", "Wealthy retired landlord", "🏘️",
        "Widowed; final-salary pension, three buy-to-let flats, a share portfolio.",
        (Adult("Hugh", private_pension=30_000, rental=35_000, dividends=20_000,
               capital_gains=25_000, state_pension=True),),
        housing_label="Housing (owned outright)", housing=0, council_tax=3_800,
        spending=dict(food=6_000, energy=3_000, bills=1_500, fuel=2_000, transport=2_500,
                      alc_tob=1_500, goods=5_000, leisure=25_000),
        property_value=1_650_000, mortgage_debt=200_000, financial_wealth=600_000),
    Household(
        "ceo", "CEO of a large company", "💼",
        "FTSE-250 chief executive: £2.4m pay and bonus, dividends and share sales. "
        "Partner at home, two children at private school.",
        (Adult("Victoria", employment=2_400_000, dividends=350_000, capital_gains=1_500_000),
         Adult("James")), children=2,
        housing_label="Housing (owned outright)", housing=0, council_tax=4_600,
        spending=dict(food=25_000, energy=8_000, bills=4_000, fuel=5_000, transport=20_000,
                      alc_tob=8_000, goods=60_000, leisure=150_000, school=50_000,
                      childcare=45_000),
        property_value=6_000_000, financial_wealth=15_000_000),
]

BUSINESSES: list[Business] = [
    Business(
        "cafe", "Small local café", "☕",
        "Independent café with 7 staff (mostly part-time). The owner takes most profit as dividends.",
        sales=380_000, sales_vat_share=0.85, purchases=130_000, purchases_vat_share=0.35,
        employees=7, avg_salary=19_000, small_employer=True, premises_rent=28_000,
        rateable_value=22_000, fuel_duty=600, other_costs=20_000, payout_ratio=0.8,
        owner_label="Owner"),
    Business(
        "multinational", "Multinational: UK operations", "🏢",
        "UK arm of a global consumer-goods group: 40,000 staff, £12bn of UK sales. "
        "Pays royalties and interest to group companies abroad.",
        sales=12e9, sales_vat_share=0.6, purchases=6.5e9, purchases_vat_share=0.7,
        employees=40_000, avg_salary=42_000, small_employer=False, premises_rent=400e6,
        rateable_value=250e6, fuel_duty=30e6, other_costs=600e6, profit_shifted=800e6,
        payout_ratio=0.5, owner_label="Shareholders", owned_property=3e9),
]

ALL_PROFILES = {p.key: p for p in [*HOUSEHOLDS, *BUSINESSES]}
