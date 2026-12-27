# UK tax & UBI explorer

A static model of where UK tax comes from and where it goes, built to explore
tax changes and a Universal Basic Income.

`app.py` is **Three taxes and a UBI**. It replaces the UK's many taxes with one tax each on
income, consumption and assets, plus a UBI, and compares the result with today's system.
Income tax is either flat or progressive. The progressive version uses a smooth erfc-shaped
marginal rate (lowest rate, top rate, midpoint, spread) instead of bands. A "Balance the
books" button sets the income-tax rate so that borrowing matches today's.

`app_detailed.py` is the earlier version, with a lever for each of today's taxes and the
features described below.

* **The players**: 10 stereotypical households and 2 businesses. For each one, a Sankey
  diagram shows money in, where it goes, and the tax inside every flow, including the VAT
  and duty in everyday spending.
* **The government**: a ≈2025/26 budget in £bn, with receipts on the left and spending on the right.
* **Policy levers**: income tax (bands or a flat rate), NI, VAT and duties, council tax,
  business rates, corporation tax, dividend and capital gains tax, benefits, and a UBI.
* **Analysis**: who gains and who loses, the impact by income across all adults, and the
  circular flow from households and businesses to the government and back.

It is first-round arithmetic only: nobody changes behaviour when a tax changes.

## Run it

```bash
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt
```

```bash
.venv/bin/streamlit run app.py
```

The notebook `tax_explorer.ipynb` walks through the same model step by step; open it with
the "Python (TaxModels)" kernel. It is generated from `scripts/build_notebook.py`, so to change
the notebook edit that script and run:

```bash
.venv/bin/python scripts/build_notebook.py
```

## Layout

| File | What it holds |
|---|---|
| `taxmodel/policy.py` | `Policy`: every lever, with today's values, plus ready-made scenarios |
| `taxmodel/rules.py` | Tax and benefit rules as functions of a `Policy` |
| `taxmodel/profiles.py` | The 10 households and 2 businesses (edit or add profiles here) |
| `taxmodel/accounts.py` | Each player's money in and out, with the tax in each flow |
| `taxmodel/economy.py` | Government budget, income distribution, calibration, circular-flow splits |
| `taxmodel/analysis.py` | Comparison tables against today's system |
| `taxmodel/simple.py` | The three-tax system: `SimplePolicy`, erfc income schedule, accounts, budget, scenarios |
| `taxmodel/charts.py` | Plotly Sankeys and bar charts |
| `app.py` | Streamlit app: three taxes and a UBI |
| `app_detailed.py` | Streamlit app: today's system, tax by tax |

## How the totals respond

Income tax and NI are computed on a stylised spread of the UK's 54.5m adults by income,
then scaled so that today's rules reproduce today's receipts. Corporation tax is done the
same way on a spread of company profits. VAT, duties, council tax, business rates and CGT
scale with their rates. Benefit spending responds to the benefit levers and to UBI offsets.
All figures are rounded illustrations, not forecasts.

## Data sources

The **Data sources** button in the app links to the official publications and compares the
model's rounded figures with them. The links and published figures live in
`taxmodel/sources.py`.
