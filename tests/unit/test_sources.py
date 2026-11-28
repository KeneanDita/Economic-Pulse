import itertools
import math

import pandas as pd
import pytest

from economic_pulse.ingestion import catalog
from economic_pulse.ingestion.http import FetchError, RawResponse, redact
from economic_pulse.ingestion.sources import fred, gdelt, imf, world_bank
from tests.conftest import FakeClient, fred_payload, imf_payload, wb_payload


def test_redact_hides_secrets_only():
    assert redact({"api_key": "s3cret", "series_id": "X"}) == {"api_key": "***", "series_id": "X"}


def test_world_bank_follows_pagination_and_keeps_missing_as_nan():
    spec = catalog.get("et_cpi_inflation_pct")
    pages = {1: wb_payload({2020: 20.4, 2021: None}, pages=2), 2: wb_payload({2019: 15.8}, pages=2)}
    client = FakeClient(lambda url, params: pages[params["page"]])

    responses = world_bank.fetch(spec, client)
    df = world_bank.parse(spec, responses)

    assert len(client.calls) == 2
    assert client.calls[0][0].endswith("/country/ETH/indicator/FP.CPI.TOTL.ZG")
    assert sorted(df["date"].dt.year) == [2019, 2020, 2021]
    assert math.isnan(df.loc[df["date"].dt.year == 2021, "value"].iloc[0])
    assert world_bank.last_updated(responses) == "2026-10-01"


def test_world_bank_api_error_raises():
    spec = catalog.get("et_cpi_inflation_pct")
    client = FakeClient(lambda *_: [{"message": [{"id": "120", "value": "Invalid value"}]}])
    with pytest.raises(FetchError, match="Invalid value"):
        world_bank.fetch(spec, client)


def test_fred_dot_is_missing_and_key_is_redacted_in_response():
    spec = catalog.get("us_fed_funds_rate")
    client = FakeClient(lambda *_: fred_payload({"2024-01-01": "5.33", "2024-02-01": "."}))
    responses = fred.fetch(spec, client, api_key="s3cret")
    df = fred.parse(spec, responses)

    assert responses[0].params["api_key"] == "***"
    assert df["value"].tolist()[0] == "5.33"
    assert pd.isna(df["value"].tolist()[1])


def test_fred_error_message_raises():
    spec = catalog.get("us_fed_funds_rate")
    client = FakeClient(lambda *_: {"error_code": 400, "error_message": "Bad API key"})
    with pytest.raises(FetchError, match="Bad API key"):
        fred.fetch(spec, client, api_key="bad")


@pytest.mark.parametrize(
    ("period", "expected"),
    [
        ("2016-M12", "2016-12-01"),
        ("2016M03", "2016-03-01"),
        ("2016-Q2", "2016-04-01"),
        ("2016", "2016-01-01"),
    ],
)
def test_imf_period_parsing(period, expected):
    assert imf.parse_period(period) == pd.Timestamp(expected)


def test_imf_parse_skips_padding_nulls():
    spec = catalog.target()
    client = FakeClient(lambda *_: imf_payload({"2000-M12": None, "2001-M01": "15.5", "2001-M02": "15.9"}))
    df = imf.parse(spec, imf.fetch(spec, client))
    assert df["date"].tolist() == [pd.Timestamp("2001-01-01"), pd.Timestamp("2001-02-01")]
    assert client.calls[0][0].endswith("/IMF.STA/CPI/+/ETH.CPI._T.IX.M")


def test_gdelt_parses_articles_and_rejects_text_errors():
    body = {
        "articles": [
            {
                "url": "https://a",
                "title": "T",
                "seendate": "20240105T101500Z",
                "domain": "a.com",
                "language": "English",
                "sourcecountry": "Ethiopia",
            }
        ]
    }
    client = FakeClient(lambda *_: body)
    start = pd.Timestamp("2024-01-01", tz="UTC").to_pydatetime()
    end = pd.Timestamp("2024-01-20", tz="UTC").to_pydatetime()
    df = gdelt.parse("eth_inflation", gdelt.fetch(client, "eth_inflation", start, end))
    assert df.loc[0, "published_at"] == pd.Timestamp("2024-01-05 10:15", tz="UTC")

    bad = FakeClient(lambda *_: b"Please limit requests to one every 5 seconds")
    with pytest.raises(FetchError):
        gdelt.fetch(bad, "eth_inflation", start, end)


def test_gdelt_windows_cover_range_without_overlap():
    start = pd.Timestamp("2024-01-01", tz="UTC").to_pydatetime()
    end = pd.Timestamp("2024-03-15", tz="UTC").to_pydatetime()
    w = gdelt.windows(start, end, days=30)
    assert w[0][0] == start and w[-1][1] == end
    assert all(a[1] == b[0] for a, b in itertools.pairwise(w))


def test_raw_response_invalid_json_raises():
    with pytest.raises(FetchError):
        RawResponse(url="u", params={}, status=200, content=b"<html>").json()


def test_catalog_has_exactly_one_target_and_unique_slugs():
    assert sum(s.is_target for s in catalog.ALL_SERIES) == 1
    assert len({s.slug for s in catalog.ALL_SERIES}) == len(catalog.ALL_SERIES)
