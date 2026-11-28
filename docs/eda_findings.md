# EDA findings (Issue #6)

_From the 2026-11-28 ingestion. Full analysis, code and charts are in `notebooks/eda/`, and
the figures are saved in `reports/figures/eda/`. Re-run the notebooks after re-ingesting._

| Notebook | Question |
|---|---|
| [`01_data_quality`](../notebooks/eda/01_data_quality.ipynb) | Is the data fit to model? |
| [`02_target_analysis`](../notebooks/eda/02_target_analysis.ipynb) | How does Ethiopian inflation behave? |
| [`03_feature_analysis`](../notebooks/eda/03_feature_analysis.ipynb) | What leads it, and by how much? |

## What this means for Milestone 3

1. **Model YoY inflation directly.** It is stationary (ADF p = 0.014). The CPI level is not.
2. **Horizons are effectively 3 months longer than they look.** CPI is published about 3 months
   late, so "1/3/6 months ahead" is 4/6/9 steps beyond the last known value. Baselines and
   models must share this convention, which the availability-aligned panel enforces.
3. **The naive baseline will be strong at short horizons.** YoY autocorrelation is 0.97 at
   lag 1, 0.85 at lag 3 and 0.60 at lag 6.
4. **Global food commodities are the most promising external drivers at 6 months.**
   - Wheat, the food price index and maize lead inflation by 4–7 months: correlations up to
     0.68, versus 0.37 for inflation's own history at h = 6.
   - Oil is moderate.
   - The Fed funds rate is negligible.
5. **Relationships shift across regimes.**
   - Commodity links weakened after 2016; recent inflation is more domestically driven.
   - The test period (2022→) averages 23% YoY against 13.8% in training.
   - Rely on rolling-origin evaluation (#13), not one split.
6. **Expect collinearity** (food index/wheat/maize 0.72–0.79). Regularised models and feature
   selection should matter.
7. **Data gaps to close:**
   - NBE monthly exchange rates (manual file).
   - A GDELT news backfill.
   - The food CPI series, which has been stale since Jun 2023.

## Proposed chronological split

| Split | Period | Months | Mean YoY |
|---|---|---|---|
| Train | 2001-12 → 2016-12 | 181 | 13.8% |
| Validation | 2017-01 → 2021-12 | 60 | 17.5% |
| Test (held out) | 2022-01 → 2026-08 | 56 | 23.0% |
