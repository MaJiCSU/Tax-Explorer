"""A static model of the UK tax base, for exploring tax changes and a UBI."""
from .policy import BASELINE, PRESETS, Policy, preset_policy
from .profiles import ALL_PROFILES, BUSINESSES, HOUSEHOLDS
from .accounts import account, household_account, business_account, marginal_rate
from .economy import budget, recipients
