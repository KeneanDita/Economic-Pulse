import pandas as pd

from economic_pulse.analysis.events import event_gap, nearest_event


def test_point_and_range_gaps():
    assert event_gap("2010-09-01", pd.Timestamp("2010-11-01")) == 2
    assert event_gap("1979-10-01/1982-12-01", pd.Timestamp("1981-01-01")) == 0
    assert event_gap("1979-10-01/1982-12-01", pd.Timestamp("1983-03-01")) == 3


def test_matching_respects_country_and_frequency_window():
    assert "Birr floated" in nearest_event(pd.Timestamp("2024-01-01"), "ETH", "annual")
    assert nearest_event(pd.Timestamp("2024-01-01"), None, "annual") is None  # Ethiopian event, global series
    assert nearest_event(pd.Timestamp("2024-01-01"), "ETH", "monthly") is None  # 6 months > 3-month window
    assert "COVID" in nearest_event(pd.Timestamp("2020-04-01"), None, "monthly")
