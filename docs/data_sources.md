# Data sources investigation (Issue #2)

_Last reviewed 2026-11-28, from a live ingestion run. Per-series coverage tables are generated:
see [`data_dictionary.md`](data_dictionary.md) and
[`reports/data_quality/data_quality_report.md`](../reports/data_quality/data_quality_report.md)._

## Decision: primary forecasting target

**Target: Ethiopia year-over-year CPI inflation, monthly**, derived from the IMF headline CPI
index (`et_cpi_index_monthly`) as `100 * (CPI_t / CPI_{t-12} - 1)`.

| Evidence | Value |
|---|---|
| CPI coverage | Dec 2000 → Aug 2026, 309 months, no gaps |
| Usable YoY months | 297, in one unbroken run |
| YoY range | −7.3% to 64.2% (includes the 2008 and 2022–23 inflation peaks) |
| Publication lag | about 3 months (Aug 2026 was the latest month on 2026-11-28) |

Why this series and not the others:

| Candidate | Frequency | Usable history | Verdict |
|---|---|---|---|
| IMF CPI index → YoY inflation | monthly | 297 months | **Selected.** Long, gap-free, monthly. |
| World Bank CPI inflation (`FP.CPI.TOTL.ZG`) | annual | 60 years | Only ~60 points: too few for ML, but a useful cross-check. |
| IMF food CPI | monthly | ends Jun 2023 | Stale, so it cannot be a target. Maybe usable as a historical feature. |
| GDP growth | annual | 64 years | Annual and lagging; poorly suited to 1–6 month horizons. |

Forecast frequency: **monthly**. Horizons: **1, 3 and 6 months** (Issue #13).

## Sources

### 1. IMF Data API (SDMX 3.0): usable, primary
- Endpoint: `https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/CPI/+/<key>`, no key needed.
- The legacy `dataservices.imf.org` SDMX 2.1 service used by the first ingestion script no
  longer responds, which is why that script never produced an IMF file.
- Series: headline CPI `ETH.CPI._T.IX.M` and food CPI `ETH.CPI.CP01.IX.M` (base Dec 2016 = 100).
- Limitations: food CPI stops in Jun 2023. The response pads the time axis back to 1900 with
  empty cells, and the parser drops these.

### 2. World Bank Indicators API v2: usable, annual only
- Endpoint: `https://api.worldbank.org/v2`, no key needed. It rate-limits bursts (HTTP 429);
  the client retries with backoff.
- 15 series: Ethiopian macro indicators plus inflation for Kenya, Nigeria, Sub-Saharan Africa
  and the world, for comparison.
- **Revisions:** each snapshot records the API's `lastupdated` date (2026-11-11 on the latest run).
- Limitations, from the quality report:
  - Everything is **annual**, with a 1–2 year publication lag.
  - Central government debt has a 13-year gap (2000–2012) and ends in 2019.
  - Broad money ends in 2008.
  - Exports and imports (% of GDP) only start in 2011.
  - Annual values must **not** be interpolated to monthly.

### 3. FRED: usable, needs `FRED_API_KEY`
- Six monthly series: WTI oil, wheat, maize, the IMF food commodity index, the broad USD index
  and the Fed funds rate. Daily series are averaged to monthly by FRED.
- Coverage: commodities 1992 →; USD index 2006 →; oil 1986 →.
  - A multivariate model using the USD index is limited to 2006 onwards.
- **Revisions:** FRED shows only the latest vintage. ALFRED (`realtime_start`/`realtime_end`)
  could give point-in-time vintages if a revision analysis is needed later.
- Gold (`GOLDAMGBD228NLBM`) was dropped because FRED discontinued the LBMA series.

### 4. GDELT 2.0 DOC API: usable, heavily rate-limited
- Article metadata only (URL, title, first-seen time, domain, language, source country) across
  six Ethiopia economy queries.
- Rate limit: about 1 request per 5 seconds, and HTTP 429 is frequent even at that pace.
  - In the test run, 5 of 6 queries were throttled even after retries.
  - A full backfill from 2017 is about 700 requests, so run it overnight:
    `economic-pulse ingest --source gdelt`.
  - Re-runs are incremental, starting from each query's latest article.
- Limitations:
  - Mostly English-language international media.
  - At most 250 articles per 30-day window per query, so busy months are truncated.
  - Back-coverage before 2017 is not available, and the depth of DOC API history has not been
    verified with a full backfill yet.

### 5. National Bank of Ethiopia: manual only
- No public API, so exchange rates have to be downloaded from nbe.gov.et by hand.
- Save them as `data/external/nbe/nbe_exchange_rates.csv` with columns `date,usd_buy,usd_sell`,
  then run `economic-pulse ingest --source local`.
- Until that file exists, the World Bank annual ETB/USD rate is the fallback.

## Leakage rules for modelling

1. **Lag by publication delay, not just by period.** A feature value may only be used from the
   date it was actually published. Rough lags:
   - IMF CPI: about 3 months.
   - FRED commodities: about 1 month.
   - World Bank: 1–2 years.
2. Keep each series at its native frequency. Align by taking the latest *published* value as of
   each forecast date; never interpolate.
3. For news, use GDELT `published_at` (first-seen time) as the availability time.
