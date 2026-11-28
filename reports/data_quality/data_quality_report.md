# Data coverage and quality report

_Generated 2026-11-28 19:28 UTC by `economic-pulse report`. Re-running on the same data gives the same results. Flagged values are **not** removed; see `data_quality_issues.csv` for every finding._

## Primary forecasting target

Series `et_cpi_index_monthly` (monthly CPI, Ethiopia); target = year-over-year inflation, `100 * (CPI_t / CPI_{t-12} - 1)`.

- CPI coverage: **2000-12 → 2026-08**, 309 monthly observations, 0 gaps.
- Usable YoY inflation months: **297** (longest unbroken run: 297 months).
- YoY range: -7.3% to 64.2%; latest 15.1% (2026-08).

**Verdict: sufficient.** Ten or more years of unbroken monthly history supports chronological train/validation/test splits and 1/3/6-month horizons.

## Coverage by series

| series | source | frequency | unit | start | end | n_obs | n_missing | missing_pct | n_errors | n_flagged |
|---|---|---|---|---|---|---|---|---|---|---|
| et_cpi_inflation_pct | world_bank | annual | % per year | 1966 | 2025 | 60 | 0 | 0.0 | 0 | 0 |
| et_cpi_index_2010 | world_bank | annual | index, 2010=100 | 1965 | 2025 | 61 | 0 | 0.0 | 0 | 0 |
| et_gdp_growth_pct | world_bank | annual | % per year | 1962 | 2025 | 64 | 0 | 0.0 | 0 | 2 |
| et_gdp_per_capita_usd | world_bank | annual | current USD | 1960 | 2025 | 66 | 0 | 0.0 | 0 | 2 |
| et_unemployment_pct | world_bank | annual | % of labour force | 1991 | 2025 | 35 | 0 | 0.0 | 0 | 0 |
| et_exchange_rate_etb_usd | world_bank | annual | ETB per USD | 1960 | 2024 | 65 | 0 | 0.0 | 0 | 16 |
| et_broad_money_pct_gdp | world_bank | annual | % of GDP | 1960 | 2008 | 49 | 0 | 0.0 | 0 | 0 |
| et_govt_debt_pct_gdp | world_bank | annual | % of GDP | 1990 | 2019 | 17 | 13 | 43.3 | 0 | 1 |
| et_current_account_pct_gdp | world_bank | annual | % of GDP | 1977 | 2024 | 48 | 0 | 0.0 | 0 | 0 |
| et_exports_pct_gdp | world_bank | annual | % of GDP | 2011 | 2025 | 15 | 0 | 0.0 | 0 | 1 |
| et_imports_pct_gdp | world_bank | annual | % of GDP | 2011 | 2025 | 15 | 0 | 0.0 | 0 | 0 |
| ke_cpi_inflation_pct | world_bank | annual | % per year | 1960 | 2025 | 66 | 0 | 0.0 | 0 | 1 |
| ng_cpi_inflation_pct | world_bank | annual | % per year | 1960 | 2025 | 66 | 0 | 0.0 | 0 | 3 |
| ssa_cpi_inflation_pct | world_bank | annual | % per year | 1975 | 2025 | 51 | 0 | 0.0 | 0 | 2 |
| world_cpi_inflation_pct | world_bank | annual | % per year | 1981 | 2025 | 45 | 0 | 0.0 | 0 | 0 |
| crude_oil_wti_usd | fred | monthly | USD per barrel | 1986-01 | 2026-11 | 491 | 0 | 0.0 | 0 | 3 |
| wheat_price_usd | fred | monthly | USD per metric ton | 1992-01 | 2026-09 | 417 | 0 | 0.0 | 0 | 0 |
| maize_price_usd | fred | monthly | USD per metric ton | 1992-01 | 2026-09 | 417 | 0 | 0.0 | 0 | 0 |
| food_price_index | fred | monthly | index, 2016=100 | 1992-01 | 2026-09 | 417 | 0 | 0.0 | 0 | 0 |
| usd_broad_index | fred | monthly | index, Jan 2006=100 | 2006-01 | 2026-10 | 250 | 0 | 0.0 | 0 | 0 |
| us_fed_funds_rate | fred | monthly | % per year | 1960-01 | 2026-10 | 802 | 0 | 0.0 | 0 | 34 |
| et_cpi_index_monthly | imf | monthly | index, Dec 2016=100 | 2000-12 | 2026-08 | 309 | 0 | 0.0 | 0 | 3 |
| et_cpi_food_index_monthly | imf | monthly | index, Dec 2016=100 | 2000-12 | 2023-06 | 271 | 0 | 0.0 | 0 | 1 |

## Findings by check

| check | severity | count |
|---|---|---|
| missing_value | warning | 13 |
| stale | info | 3 |
| suspicious_change | warning | 69 |

## Flagged observations (review, do not delete)

| series | date | check | severity | value | detail |
|---|---|---|---|---|---|
| et_gdp_growth_pct | 1986-01-01 | suspicious_change | warning | 9.662 | robust z=6.5 on period-over-period change |
| et_gdp_growth_pct | 1993-01-01 | suspicious_change | warning | 13.143 | robust z=6.8 on period-over-period change |
| et_gdp_per_capita_usd | 1992-01-01 | suspicious_change | warning | 207.406 | robust z=-6.7 on period-over-period change |
| et_gdp_per_capita_usd | 1994-01-01 | suspicious_change | warning | 127.686 | robust z=-6.4 on period-over-period change |
| et_exchange_rate_etb_usd | 1972-01-01 | suspicious_change | warning | 2.3 | robust z=-7.3 on period-over-period change |
| et_exchange_rate_etb_usd | 1973-01-01 | suspicious_change | warning | 2.099 | robust z=-8.3 on period-over-period change |
| et_exchange_rate_etb_usd | 1992-01-01 | suspicious_change | warning | 2.802 | robust z=25.9 on period-over-period change |
| et_exchange_rate_etb_usd | 1993-01-01 | suspicious_change | warning | 5.0 | robust z=49.9 on period-over-period change |
| et_exchange_rate_etb_usd | 1994-01-01 | suspicious_change | warning | 5.465 | robust z=7.4 on period-over-period change |
| et_exchange_rate_etb_usd | 1995-01-01 | suspicious_change | warning | 6.158 | robust z=10.0 on period-over-period change |
| et_exchange_rate_etb_usd | 1999-01-01 | suspicious_change | warning | 7.942 | robust z=9.2 on period-over-period change |
| et_exchange_rate_etb_usd | 2009-01-01 | suspicious_change | warning | 11.778 | robust z=17.4 on period-over-period change |
| et_exchange_rate_etb_usd | 2010-01-01 | suspicious_change | warning | 14.41 | robust z=17.2 on period-over-period change |
| et_exchange_rate_etb_usd | 2011-01-01 | suspicious_change | warning | 16.899 | robust z=13.5 on period-over-period change |
| et_exchange_rate_etb_usd | 2017-01-01 | suspicious_change | warning | 23.866 | robust z=7.8 on period-over-period change |
| et_exchange_rate_etb_usd | 2018-01-01 | suspicious_change | warning | 27.429 | robust z=11.7 on period-over-period change |
| et_exchange_rate_etb_usd | 2020-01-01 | suspicious_change | warning | 34.927 | robust z=15.6 on period-over-period change |
| et_exchange_rate_etb_usd | 2021-01-01 | suspicious_change | warning | 43.734 | robust z=19.2 on period-over-period change |
| et_exchange_rate_etb_usd | 2022-01-01 | suspicious_change | warning | 51.756 | robust z=14.3 on period-over-period change |
| et_exchange_rate_etb_usd | 2024-01-01 | suspicious_change | warning | 82.601 | robust z=35.6 on period-over-period change |
| et_govt_debt_pct_gdp | 2013-01-01 | suspicious_change | warning | 10.733 | robust z=-7.3 on period-over-period change |
| et_exports_pct_gdp | 2025-01-01 | suspicious_change | warning | 13.284 | robust z=7.5 on period-over-period change |
| ke_cpi_inflation_pct | 1995-01-01 | suspicious_change | warning | 1.554 | robust z=-6.4 on period-over-period change |
| ng_cpi_inflation_pct | 1988-01-01 | suspicious_change | warning | 54.511 | robust z=6.1 on period-over-period change |
| ng_cpi_inflation_pct | 1990-01-01 | suspicious_change | warning | 7.364 | robust z=-6.3 on period-over-period change |
| ng_cpi_inflation_pct | 1996-01-01 | suspicious_change | warning | 29.268 | robust z=-6.4 on period-over-period change |
| ssa_cpi_inflation_pct | 1994-01-01 | suspicious_change | warning | 27.448 | robust z=11.7 on period-over-period change |
| ssa_cpi_inflation_pct | 1995-01-01 | suspicious_change | warning | 11.426 | robust z=-10.2 on period-over-period change |
| crude_oil_wti_usd | 2020-03-01 | suspicious_change | warning | 29.21 | robust z=-7.3 on period-over-period change |
| crude_oil_wti_usd | 2020-04-01 | suspicious_change | warning | 16.55 | robust z=-7.6 on period-over-period change |
| crude_oil_wti_usd | 2020-05-01 | suspicious_change | warning | 28.56 | robust z=7.0 on period-over-period change |
| us_fed_funds_rate | 1961-02-01 | suspicious_change | warning | 2.54 | robust z=7.4 on period-over-period change |
| us_fed_funds_rate | 1969-05-01 | suspicious_change | warning | 8.67 | robust z=8.5 on period-over-period change |
| us_fed_funds_rate | 1970-03-01 | suspicious_change | warning | 7.76 | robust z=-8.2 on period-over-period change |
| us_fed_funds_rate | 1973-07-01 | suspicious_change | warning | 10.4 | robust z=12.9 on period-over-period change |
| us_fed_funds_rate | 1974-04-01 | suspicious_change | warning | 10.51 | robust z=7.8 on period-over-period change |
| us_fed_funds_rate | 1974-07-01 | suspicious_change | warning | 12.92 | robust z=6.7 on period-over-period change |
| us_fed_funds_rate | 1974-08-01 | suspicious_change | warning | 12.01 | robust z=-6.1 on period-over-period change |
| us_fed_funds_rate | 1974-10-01 | suspicious_change | warning | 10.06 | robust z=-8.6 on period-over-period change |
| us_fed_funds_rate | 1974-12-01 | suspicious_change | warning | 8.53 | robust z=-6.2 on period-over-period change |
| us_fed_funds_rate | 1975-01-01 | suspicious_change | warning | 7.13 | robust z=-9.4 on period-over-period change |
| us_fed_funds_rate | 1975-02-01 | suspicious_change | warning | 6.24 | robust z=-6.0 on period-over-period change |
| us_fed_funds_rate | 1979-10-01 | suspicious_change | warning | 13.77 | robust z=15.8 on period-over-period change |
| us_fed_funds_rate | 1980-03-01 | suspicious_change | warning | 17.19 | robust z=20.6 on period-over-period change |
| us_fed_funds_rate | 1980-05-01 | suspicious_change | warning | 10.98 | robust z=-44.7 on period-over-period change |
| us_fed_funds_rate | 1980-06-01 | suspicious_change | warning | 9.47 | robust z=-10.2 on period-over-period change |
| us_fed_funds_rate | 1980-09-01 | suspicious_change | warning | 10.87 | robust z=8.5 on period-over-period change |
| us_fed_funds_rate | 1980-10-01 | suspicious_change | warning | 12.81 | robust z=13.1 on period-over-period change |
| us_fed_funds_rate | 1980-11-01 | suspicious_change | warning | 15.85 | robust z=20.5 on period-over-period change |
| us_fed_funds_rate | 1980-12-01 | suspicious_change | warning | 18.9 | robust z=20.6 on period-over-period change |
| us_fed_funds_rate | 1981-02-01 | suspicious_change | warning | 15.93 | robust z=-21.2 on period-over-period change |
| us_fed_funds_rate | 1981-03-01 | suspicious_change | warning | 14.7 | robust z=-8.3 on period-over-period change |
| us_fed_funds_rate | 1981-04-01 | suspicious_change | warning | 15.72 | robust z=6.9 on period-over-period change |
| us_fed_funds_rate | 1981-05-01 | suspicious_change | warning | 18.52 | robust z=18.9 on period-over-period change |
| us_fed_funds_rate | 1981-08-01 | suspicious_change | warning | 17.82 | robust z=-8.2 on period-over-period change |
| us_fed_funds_rate | 1981-09-01 | suspicious_change | warning | 15.87 | robust z=-13.2 on period-over-period change |
| us_fed_funds_rate | 1981-11-01 | suspicious_change | warning | 13.31 | robust z=-11.9 on period-over-period change |
| us_fed_funds_rate | 1981-12-01 | suspicious_change | warning | 12.37 | robust z=-6.3 on period-over-period change |
| us_fed_funds_rate | 1982-02-01 | suspicious_change | warning | 14.78 | robust z=10.5 on period-over-period change |
| us_fed_funds_rate | 1982-07-01 | suspicious_change | warning | 12.59 | robust z=-10.5 on period-over-period change |
| us_fed_funds_rate | 1982-08-01 | suspicious_change | warning | 10.12 | robust z=-16.7 on period-over-period change |
| us_fed_funds_rate | 1984-10-01 | suspicious_change | warning | 9.99 | robust z=-8.8 on period-over-period change |
| us_fed_funds_rate | 1984-12-01 | suspicious_change | warning | 8.38 | robust z=-7.1 on period-over-period change |
| us_fed_funds_rate | 2008-02-01 | suspicious_change | warning | 2.98 | robust z=-6.5 on period-over-period change |
| us_fed_funds_rate | 2020-03-01 | suspicious_change | warning | 0.65 | robust z=-6.3 on period-over-period change |
| et_cpi_index_monthly | 2008-06-01 | suspicious_change | warning | 40.002 | robust z=10.0 on period-over-period change |
| et_cpi_index_monthly | 2008-07-01 | suspicious_change | warning | 43.173 | robust z=6.0 on period-over-period change |
| et_cpi_index_monthly | 2008-12-01 | suspicious_change | warning | 39.583 | robust z=-6.3 on period-over-period change |
| et_cpi_food_index_monthly | 2008-06-01 | suspicious_change | warning | 43.005 | robust z=8.3 on period-over-period change |

## News coverage (GDELT)

- 23 unique articles, 2026-11-03 → 2026-11-28.
- Articles per month: median 23, min 23, max 23.
- Languages: English (17), Serbian (1), Greek (1), Arabic (1), French (1).

## Known limitations

- World Bank indicators are **annual** and lag 1-2 years. They must not be interpolated to monthly, and must be lagged by their publication delay before use as features.
- Values change when sources revise them. Every fetch is archived under `data/raw/`; the tidy tables hold the latest vintage only.
- GDELT coverage leans to English-language international media; Amharic sources are sparse.
- The National Bank of Ethiopia has no API; its exchange rates must be supplied manually (see `docs/data_sources.md`).
