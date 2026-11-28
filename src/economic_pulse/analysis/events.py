"""Documented economic events, used to label anomalies and annotate charts.

Keys are a single date ("YYYY-MM-DD") or a range ("YYYY-MM-DD/YYYY-MM-DD").
An unusual observation that falls near one of these events is *consistent with* a known event.
That is not proof of cause, and anything that matches no event stays "unconfirmed".
"""

from __future__ import annotations

import pandas as pd

ETHIOPIA_EVENTS: dict[str, str] = {
    "1992-10-01": "Birr devalued",
    "2008-06-01": "Food-price peak",
    "2010-09-01": "Birr devalued 17%",
    "2017-10-01": "Birr devalued 15%",
    "2020-11-01": "Northern conflict",
    "2024-07-01": "Birr floated",
}

GLOBAL_EVENTS: dict[str, str] = {
    "1979-10-01/1982-12-01": "Volcker disinflation",
    "2008-09-01": "Global financial crisis",
    "2020-03-01": "COVID-19 shock",
    "2022-02-01": "Russia-Ukraine war",
}

DEVALUATIONS = {k: v for k, v in ETHIOPIA_EVENTS.items() if v.startswith("Birr")}

# How far an observation may be from an event date and still match it.
MATCH_WINDOW_MONTHS = {"annual": 12, "quarterly": 6, "monthly": 3, "daily": 3}


def events_for(country: str | None) -> dict[str, str]:
    """Ethiopian series are matched against Ethiopian and global events; others against global ones."""
    return {**GLOBAL_EVENTS, **ETHIOPIA_EVENTS} if country == "ETH" else dict(GLOBAL_EVENTS)


def _months_between(a: pd.Timestamp, b: pd.Timestamp) -> int:
    return abs((a.year - b.year) * 12 + a.month - b.month)


def event_gap(key: str, when: pd.Timestamp) -> int:
    """Months between ``when`` and an event (0 if inside a range event)."""
    start, _, end = key.partition("/")
    start_ts, end_ts = pd.Timestamp(start), pd.Timestamp(end or start)
    if start_ts <= when <= end_ts:
        return 0
    return min(_months_between(when, start_ts), _months_between(when, end_ts))


def event_start(key: str) -> pd.Timestamp:
    return pd.Timestamp(key.partition("/")[0])


def nearest_event(when: pd.Timestamp, country: str | None, frequency: str) -> str | None:
    window = MATCH_WINDOW_MONTHS.get(frequency, 3)
    best, best_gap = None, None
    for key, label in events_for(country).items():
        gap = event_gap(key, when)
        if gap <= window and (best_gap is None or gap < best_gap):
            best, best_gap = f"{label} ({key[:7]}{'–' + key[11:18] if '/' in key else ''})", gap
    return best
