"""Catalog of every series the project ingests.

This module is the single source of truth for series metadata (source, unit, frequency,
country). The data dictionary in ``docs/data_dictionary.md`` is generated from it, and the
database ``indicators`` table is populated from it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Frequency = Literal["annual", "quarterly", "monthly", "daily"]
UnitKind = Literal["percent", "index", "price", "rate", "level"]


@dataclass(frozen=True)
class SeriesSpec:
    source: str  # world_bank | fred | imf | local
    code: str  # the source's own identifier
    slug: str  # project-wide unique name, used for files and the DB
    name: str
    unit: str
    unit_kind: UnitKind
    frequency: Frequency
    country: str | None  # ISO3, or None for global series
    description: str = ""
    is_target: bool = False
    # Months between the start of an observation's period and when the value is public.
    # Used to align features to what was actually known at each forecast date.
    publication_lag_months: int = 0


SOURCES: dict[str, dict[str, str]] = {
    "world_bank": {"name": "World Bank Open Data", "base_url": "https://api.worldbank.org/v2"},
    "fred": {
        "name": "FRED, Federal Reserve Bank of St. Louis",
        "base_url": "https://api.stlouisfed.org/fred",
    },
    "imf": {"name": "IMF Data (SDMX 3.0)", "base_url": "https://api.imf.org/external/sdmx/3.0"},
    "gdelt": {"name": "GDELT 2.0 DOC API", "base_url": "https://api.gdeltproject.org/api/v2/doc/doc"},
    "local": {"name": "Locally supplied files (e.g. National Bank of Ethiopia)", "base_url": ""},
}

COUNTRIES: dict[str, str] = {
    "ETH": "Ethiopia",
    "KEN": "Kenya",
    "NGA": "Nigeria",
    "SSF": "Sub-Saharan Africa",
    "WLD": "World",
}


def _wb(code: str, country: str, slug: str, name: str, unit: str, kind: UnitKind) -> SeriesSpec:
    # Year-Y values typically appear mid-year Y+1: 18 months after the period starts.
    return SeriesSpec(
        "world_bank", code, slug, name, unit, kind, "annual", country, publication_lag_months=18
    )


WORLD_BANK: tuple[SeriesSpec, ...] = (
    _wb(
        "FP.CPI.TOTL.ZG", "ETH", "et_cpi_inflation_pct", "Inflation, consumer prices", "% per year", "percent"
    ),
    _wb("FP.CPI.TOTL", "ETH", "et_cpi_index_2010", "Consumer price index", "index, 2010=100", "index"),
    _wb("NY.GDP.MKTP.KD.ZG", "ETH", "et_gdp_growth_pct", "GDP growth", "% per year", "percent"),
    _wb("NY.GDP.PCAP.CD", "ETH", "et_gdp_per_capita_usd", "GDP per capita", "current USD", "level"),
    _wb(
        "SL.UEM.TOTL.ZS",
        "ETH",
        "et_unemployment_pct",
        "Unemployment, total (modelled ILO)",
        "% of labour force",
        "percent",
    ),
    _wb(
        "PA.NUS.FCRF",
        "ETH",
        "et_exchange_rate_etb_usd",
        "Official exchange rate, period average",
        "ETB per USD",
        "rate",
    ),
    _wb("FM.LBL.BMNY.GD.ZS", "ETH", "et_broad_money_pct_gdp", "Broad money", "% of GDP", "percent"),
    _wb("GC.DOD.TOTL.GD.ZS", "ETH", "et_govt_debt_pct_gdp", "Central government debt", "% of GDP", "percent"),
    _wb(
        "BN.CAB.XOKA.GD.ZS",
        "ETH",
        "et_current_account_pct_gdp",
        "Current account balance",
        "% of GDP",
        "percent",
    ),
    _wb(
        "NE.EXP.GNFS.ZS", "ETH", "et_exports_pct_gdp", "Exports of goods and services", "% of GDP", "percent"
    ),
    _wb(
        "NE.IMP.GNFS.ZS", "ETH", "et_imports_pct_gdp", "Imports of goods and services", "% of GDP", "percent"
    ),
    _wb(
        "FP.CPI.TOTL.ZG",
        "KEN",
        "ke_cpi_inflation_pct",
        "Kenya inflation, consumer prices",
        "% per year",
        "percent",
    ),
    _wb(
        "FP.CPI.TOTL.ZG",
        "NGA",
        "ng_cpi_inflation_pct",
        "Nigeria inflation, consumer prices",
        "% per year",
        "percent",
    ),
    _wb(
        "FP.CPI.TOTL.ZG",
        "SSF",
        "ssa_cpi_inflation_pct",
        "Sub-Saharan Africa inflation",
        "% per year",
        "percent",
    ),
    _wb("FP.CPI.TOTL.ZG", "WLD", "world_cpi_inflation_pct", "World inflation", "% per year", "percent"),
)


def _fred(code: str, slug: str, name: str, unit: str, kind: UnitKind, desc: str = "") -> SeriesSpec:
    # Daily FRED series are requested as monthly averages, so everything here is monthly.
    # A monthly average is complete at month end, i.e. one month after the period start.
    return SeriesSpec("fred", code, slug, name, unit, kind, "monthly", None, desc, publication_lag_months=1)


FRED: tuple[SeriesSpec, ...] = (
    _fred(
        "DCOILWTICO",
        "crude_oil_wti_usd",
        "Crude oil, WTI",
        "USD per barrel",
        "price",
        "Daily series, aggregated to monthly mean by FRED.",
    ),
    _fred("PWHEAMTUSDM", "wheat_price_usd", "Global price of wheat", "USD per metric ton", "price"),
    _fred("PMAIZMTUSDM", "maize_price_usd", "Global price of maize", "USD per metric ton", "price"),
    _fred(
        "PFOODINDEXM",
        "food_price_index",
        "Global price index of all food commodities",
        "index, 2016=100",
        "index",
    ),
    _fred(
        "DTWEXBGS",
        "usd_broad_index",
        "Nominal broad U.S. dollar index",
        "index, Jan 2006=100",
        "index",
        "Starts 2006. Daily series, aggregated to monthly mean by FRED.",
    ),
    _fred("FEDFUNDS", "us_fed_funds_rate", "Federal funds effective rate", "% per year", "percent"),
)


IMF: tuple[SeriesSpec, ...] = (
    SeriesSpec(
        "imf",
        "IMF.STA/CPI/ETH.CPI._T.IX.M",
        "et_cpi_index_monthly",
        "Ethiopia CPI, all items (monthly)",
        "index, Dec 2016=100",
        "index",
        "monthly",
        "ETH",
        "Headline CPI from the IMF CPI dataset. Year-over-year inflation derived from this is "
        "the primary forecasting target.",
        is_target=True,
        publication_lag_months=3,
    ),
    SeriesSpec(
        "imf",
        "IMF.STA/CPI/ETH.CPI.CP01.IX.M",
        "et_cpi_food_index_monthly",
        "Ethiopia CPI, food and non-alcoholic beverages (monthly)",
        "index, Dec 2016=100",
        "index",
        "monthly",
        "ETH",
        publication_lag_months=3,
    ),
)


LOCAL: tuple[SeriesSpec, ...] = (
    SeriesSpec(
        "local",
        "nbe_usd_mid",
        "et_nbe_usd_rate",
        "NBE indicative ETB/USD rate (mid)",
        "ETB per USD",
        "rate",
        "daily",
        "ETH",
        "National Bank of Ethiopia has no public API. Place a CSV with columns "
        "date,usd_buy,usd_sell at data/external/nbe/nbe_exchange_rates.csv.",
    ),
)

ALL_SERIES: tuple[SeriesSpec, ...] = WORLD_BANK + FRED + IMF + LOCAL


def by_source(source: str) -> tuple[SeriesSpec, ...]:
    return tuple(s for s in ALL_SERIES if s.source == source)


def get(slug: str) -> SeriesSpec:
    for spec in ALL_SERIES:
        if spec.slug == slug:
            return spec
    raise KeyError(slug)


def target() -> SeriesSpec:
    return next(s for s in ALL_SERIES if s.is_target)


def _check_unique_slugs() -> None:
    slugs = [s.slug for s in ALL_SERIES]
    dupes = {s for s in slugs if slugs.count(s) > 1}
    if dupes:
        raise ValueError(f"Duplicate series slugs in catalog: {sorted(dupes)}")


_check_unique_slugs()
