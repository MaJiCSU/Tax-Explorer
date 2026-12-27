"""Where to check the model's figures.

The model holds rounded figures typed into economy.py, policy.py and simple.py. Nothing
is downloaded. OFFICIAL_* are the published 2025-26 figures for the same lines, read from:

* OBR, Economic and fiscal outlook, March 2026: Tables A.5 (receipts), 4.6 (welfare), A.7
* HM Treasury, PESA 2026: Table 5.2 (spending by function, first outturn)

Links last checked 27 December 2026.
"""
from __future__ import annotations

from .economy import BASE_RECEIPTS, BASE_SPENDING

CHECKED = "27 December 2026"
OBR, PESA = "OBR", "PESA"

OBR_URL = "https://obr.uk/efo/economic-and-fiscal-outlook-march-2026/"
PESA_URL = ("https://www.gov.uk/government/statistics/public-spending-statistics-release-july-2026/"
            "public-spending-statistics-july-2026")

# model line(s) -> (£bn, source table)
OFFICIAL_RECEIPTS = {
    ("Income tax",): (331.4, "OBR A.5"),
    ("NI (employee & self-employed)", "NI (employer)"): (204.0, "OBR A.5"),
    ("VAT",): (180.9, "OBR A.5"),
    ("Corporation tax",): (98.8, "OBR A.5"),
    ("Council tax",): (50.9, "OBR A.5"),
    ("Business rates",): (33.7, "OBR A.5"),
    ("Fuel duty",): (24.2, "OBR A.5"),
    ("Alcohol & tobacco duty",): (12.3 + 7.7, "OBR A.5"),
    ("Capital gains tax",): (21.8, "OBR A.5"),
    ("Stamp duties",): (16.9 + 4.6, "OBR A.5"),
    ("Inheritance tax",): (8.7, "OBR A.5"),
}
OFFICIAL_SPENDING = {
    ("State pension & pensioner benefits",): (161.2, "OBR 4.6"),
    ("Universal Credit & working-age benefits",): (91.9, "OBR 4.6"),
    ("Disability & incapacity benefits",): (45.4, "OBR 4.6"),
    ("Child benefit",): (13.4, "OBR 4.6"),
    ("Health (NHS)",): (257.5, "PESA 5.2"),
    ("Education",): (125.7, "PESA 5.2"),
    ("Debt interest",): (109.7, "OBR A.7"),
    ("Defence",): (65.4, "PESA 5.2"),
    ("Police, courts & prisons",): (55.7, "PESA 5.2"),
    ("Transport",): (48.9, "PESA 5.2"),
    ("Social care",): (56.1, "PESA 5.2"),
    ("Housing & environment",): (22.5 + 19.2, "PESA 5.2"),
    ("Industry, farming & jobs",): (94.0 - 48.9, "PESA 5.2"),
    ("Government admin & international",): (165.5 - 130.3, "PESA 5.2"),
    ("Culture, sport & other",): (15.1, "PESA 5.2"),
}
OFFICIAL_TOTAL_RECEIPTS, OFFICIAL_TOTAL_SPENDING = 1_235.0, 1_368.0   # OBR A.5, A.7


def comparison(which: str) -> list[dict]:
    """Model against published figure, line by line; `which` is 'receipts' or 'spending'."""
    base, official, total = (
        (BASE_RECEIPTS, OFFICIAL_RECEIPTS, OFFICIAL_TOTAL_RECEIPTS) if which == "receipts" else
        (BASE_SPENDING, OFFICIAL_SPENDING, OFFICIAL_TOTAL_SPENDING))
    rows = [(" + ".join(k), sum(base[x] for x in k), v, src) for k, (v, src) in official.items()]
    rows.append(("Everything else", sum(base.values()) - sum(r[1] for r in rows),
                 total - sum(r[2] for r in rows), "remainder"))
    rows.append(("Total", sum(base.values()), total, "OBR A.5" if which == "receipts" else "OBR A.7"))
    return [{"Line": n, "Model": float(m), "Published": o, "Difference": m - o, "Table": s}
            for n, m, o, s in rows]


_G = "https://www.gov.uk/"
_O = "https://www.ons.gov.uk/"
# (heading, how the model uses it, [(link text, url)])
LINKS = [
    ("Tax receipts and benefit spending",
     "Rounded totals for each tax and for benefits.",
     [("OBR: Economic and fiscal outlook, March 2026", OBR_URL),
      ("OBR: brief guide to the public finances",
       "https://obr.uk/forecasts-in-depth/brief-guides-and-explainers/public-finances/"),
      ("HMRC: tax receipts, monthly bulletin",
       _G + "government/statistics/hmrc-tax-and-nics-receipts-for-the-uk"),
      ("DWP: benefit expenditure and caseload tables 2026",
       _G + "government/publications/benefit-expenditure-and-caseload-tables-2026")]),
    ("Public spending",
     "Rounded totals for health, education, defence and so on.",
     [("HM Treasury: public spending statistics, July 2026", PESA_URL),
      ("HM Treasury: PESA, all years",
       _G + "government/collections/public-expenditure-statistical-analyses-pesa")]),
    ("Tax rates and thresholds",
     "The 2025/26 rules for England, used to work out each player's tax today.",
     [("Income tax",
       _G + "government/publications/rates-and-allowances-income-tax/income-tax-rates-and-allowances-current-and-past"),
      ("National Insurance",
       _G + "government/publications/rates-and-allowances-national-insurance-contributions/rates-and-allowances-national-insurance-contributions"),
      ("Employers, 2025 to 2026", _G + "guidance/rates-and-thresholds-for-employers-2025-to-2026"),
      ("Corporation tax",
       _G + "government/publications/rates-and-allowances-corporation-tax/rates-and-allowances-corporation-tax"),
      ("Capital gains tax", _G + "guidance/capital-gains-tax-rates-and-allowances"),
      ("Dividends", _G + "tax-on-dividends"),
      ("VAT", _G + "vat-rates"),
      ("Fuel duty",
       _G + "government/publications/rates-and-allowances-excise-duty-hydrocarbon-oils/excise-duty-hydrocarbon-oils-rates"),
      ("Council tax statistics", _G + "government/collections/council-tax-statistics"),
      ("Business rates", _G + "estimate-your-business-rates")]),
    ("Benefit rates",
     "State pension, Universal Credit, child benefit and PIP amounts for 2025/26.",
     [("DWP: benefit and pension rates 2025 to 2026",
       _G + "government/publications/benefit-and-pension-rates-2025-to-2026/benefit-and-pension-rates-2025-to-2026")]),
    ("Population and the spread of incomes",
     "54.5m adults and 14.3m children. The income bands are a stylised spread, scaled so "
     "that today's rules raise today's receipts; they are not copied from a table.",
     [("ONS: population estimates",
       _O + "peoplepopulationandcommunity/populationandmigration/populationestimates/bulletins/annualmidyearpopulationestimates/latest"),
      ("HMRC: personal incomes statistics", _G + "government/collections/personal-incomes-statistics"),
      ("HMRC: income percentiles",
       _G + "government/statistics/percentile-points-from-1-to-99-for-total-income-before-and-after-tax")]),
    ("Wealth, property and companies",
     "Stylised. £8tn of homes and lettings, £1.6tn of mortgages, £3.5tn of savings and "
     "shares, £1.2tn of business premises, and a three-band spread of company profits.",
     [("ONS: household wealth in Great Britain",
       _O + "peoplepopulationandcommunity/personalandhouseholdfinances/incomeandwealth/bulletins/totalwealthingreatbritain/april2020tomarch2022"),
      ("VOA: stock of business properties",
       _G + "government/collections/non-domestic-rating-stock-of-properties-collection"),
      ("HMRC: corporation tax statistics",
       _G + "government/collections/analyses-of-corporation-tax-receipts-and-liabilities")]),
    ("Household spending",
     "The players' budgets are invented, typical-looking examples, not survey averages. The "
     "£1,080bn consumption base is not a published figure: it is set so that a 20% rate "
     "raises what VAT and the duties raise in the model.",
     [("ONS: family spending in the UK",
       _O + "peoplepopulationandcommunity/personalandhouseholdfinances/expenditure/bulletins/familyspendingintheuk/april2024tomarch2025"),
      ("ONS: consumer trends",
       _O + "economy/nationalaccounts/satelliteaccounts/bulletins/consumertrends/latest")]),
]
