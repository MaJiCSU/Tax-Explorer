"""Tax and benefit policy levers.

Every field of :class:`Policy` is one lever the user can move. The defaults are
the UK (England) rules for the 2025/26 tax year, rounded where noted. Scottish
income tax, the many smaller reliefs and the benefit cap are left out on purpose:
this is an exploration tool, not a tax calculator.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, replace


@dataclass(frozen=True)
class Policy:
    # --- Income tax (non-savings income: wages, pensions, profits, rent) ---
    personal_allowance: float = 12_570
    pa_taper: bool = True               # lose £1 of allowance per £2 over £100k
    basic_band: float = 37_700          # taxable income taxed at the basic rate;
                                        # 40% starts at allowance + band (£50,270 today)
    additional_threshold: float = 125_140  # taxable income where 45% starts
    basic_rate: float = 0.20
    higher_rate: float = 0.40
    additional_rate: float = 0.45
    flat_tax: bool = False              # replace the three bands with one rate
    flat_rate: float = 0.30

    # --- Dividends and capital gains ---
    dividend_allowance: float = 500
    dividend_basic_rate: float = 0.0875
    dividend_higher_rate: float = 0.3375
    dividend_additional_rate: float = 0.3935
    cgt_allowance: float = 3_000
    cgt_basic_rate: float = 0.18
    cgt_higher_rate: float = 0.24

    # --- National Insurance ---
    ni_primary_threshold: float = 12_570
    ni_upper_limit: float = 50_270
    ni_employee_main: float = 0.08
    ni_employee_upper: float = 0.02
    ni_class4_main: float = 0.06        # self-employed
    ni_class4_upper: float = 0.02
    ni_employer_rate: float = 0.15
    ni_employer_threshold: float = 5_000
    employment_allowance: float = 10_500  # employer NI relief for small firms

    # --- Spending taxes ---
    vat_standard: float = 0.20
    vat_reduced: float = 0.05           # domestic energy, children's car seats...
    fuel_duty_scale: float = 1.0        # 1.0 = today's 52.95p/litre
    alcohol_tobacco_duty_scale: float = 1.0

    # --- Property taxes ---
    council_tax_scale: float = 1.0
    business_rates_multiplier: float = 0.499  # small-business multiplier, £ per £ of rateable value
    business_rates_large_supplement: float = 0.056

    # --- Corporation tax ---
    ct_main_rate: float = 0.25          # profits over £250k
    ct_small_rate: float = 0.19         # profits under £50k (marginal relief in between)

    # --- Benefits ---
    state_pension: float = 11_973       # full new state pension, £/year
    uc_scale: float = 1.0               # Universal Credit award levels vs today
    uc_taper: float = 0.55              # UC withdrawn at 55p per £1 of net earnings
    child_benefit_scale: float = 1.0

    # --- Universal Basic Income ---
    ubi_adult: float = 0.0              # £/year to every adult (pensioners included)
    ubi_child: float = 0.0              # £/year per child, paid to the parent
    ubi_taxable: bool = False           # adult UBI counts as taxable income
    ubi_offsets_uc: bool = True         # UBI counted as income for Universal Credit
    ubi_offsets_child_benefit: bool = True
    ubi_offsets_state_pension: bool = False  # pensioners get the larger of UBI or pension

    def with_changes(self, **changes) -> "Policy":
        return replace(self, **changes)

    @classmethod
    def field_names(cls) -> list[str]:
        return [f.name for f in fields(cls)]


BASELINE = Policy()

# Ready-made scenarios. Each is a set of changes from the current system.
PRESETS: dict[str, dict] = {
    "Current UK system (2025/26)": {},
    "Starter UBI: £2,500 a year, personal allowance scrapped": {
        "ubi_adult": 2_500,
        "ubi_child": 1_500,
        "personal_allowance": 0,
    },
    "Fold employee NI into income tax": {
        "ni_employee_main": 0.0,
        "ni_employee_upper": 0.0,
        "ni_class4_main": 0.0,
        "ni_class4_upper": 0.0,
        "basic_rate": 0.28,
        "higher_rate": 0.42,
        "additional_rate": 0.47,
    },
    "Full UBI: £9,000 adult / £4,000 child, 45% flat tax, no allowance": {
        "ubi_adult": 9_000,
        "ubi_child": 4_000,
        "personal_allowance": 0,
        "flat_tax": True,
        "flat_rate": 0.45,
        "ubi_offsets_state_pension": True,
    },
}


def preset_policy(name: str) -> Policy:
    return BASELINE.with_changes(**PRESETS[name])
