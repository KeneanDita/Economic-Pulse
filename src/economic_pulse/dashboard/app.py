"""EconomicPulse dashboard (Issue #20).

Run (with the API running):
    uv run uvicorn economic_pulse.api.main:app
    uv run streamlit run src/economic_pulse/dashboard/app.py
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from economic_pulse.dashboard import charts, client
from economic_pulse.dashboard.client import ApiError

st.set_page_config(page_title="EconomicPulse", page_icon="📈", layout="wide")


# ── data access ────────────────────────────────────────────────────────────
@st.cache_data(ttl=60, show_spinner=False)
def _cached_get(path: str, params_key: tuple) -> object:
    params = {k: list(v) if isinstance(v, tuple) else v for k, v in params_key}
    return client.get(path, params or None)


def fetch(path: str, params: dict | None = None, stop: bool = True):
    """GET from the API. On failure show a readable error and stop the page (or return None)."""
    key = tuple(sorted((k, tuple(v) if isinstance(v, list) else v) for k, v in (params or {}).items()))
    try:
        return _cached_get(path, key)
    except ApiError as exc:
        st.error(str(exc), icon="⚠️")
        if stop:
            st.stop()
        return None


MODEL_LABELS = {"naive": "Naive", "seasonal_naive": "Seasonal naive", "historical_mean": "Historical mean"}
SOURCE_LABELS = {"world_bank": "World Bank", "fred": "FRED", "imf": "IMF", "local": "Local (NBE)"}


def month(d: str | date) -> str:
    return pd.Timestamp(d).strftime("%b %Y")


def pp(v: float) -> str:
    return f"{v:+.1f} pp"


# ── pages ──────────────────────────────────────────────────────────────────
def overview() -> None:
    st.title("Ethiopian inflation at a glance")
    target = fetch("/api/v1/target")
    fc = fetch("/api/v1/forecasts", {"model": "naive", "horizons": [1, 3, 6]})
    ev = fetch("/api/v1/evaluation", stop=False)

    pts = target["points"]
    latest, prev = pts[-1], pts[-4] if len(pts) > 3 else pts[0]
    by_h = {p["horizon"]: p for p in fc["points"]}

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        f"Inflation, {month(latest['date'])}",
        f"{latest['value']:.1f}%",
        delta=f"{pp(latest['value'] - prev['value'])} vs {month(prev['date'])}",
        delta_color="inverse",
        help="Year-over-year change in the consumer price index (IMF).",
    )
    for col, h in ((c2, 1), (c3, 6)):
        p = by_h[h]
        rng = (
            f"80% range {p['lower_80']:.0f}% to {p['upper_80']:.0f}%" if p.get("lower_80") is not None else ""
        )
        col.metric(
            f"Forecast for {month(p['period'])}", f"{p['forecast']:.1f}%", help="Naive baseline forecast."
        )
        col.caption(rng)
    if ev:
        mae1 = next(s["MAE"] for s in ev["scores"] if s["model"] == "naive" and s["horizon"] == 1)
        c4.metric(
            "Typical 1-month error",
            f"±{mae1:.1f} pp",
            help="Validation MAE of the naive baseline, 2017-2021.",
        )

    history = [p for p in pts if p["date"] >= "2015-01-01"]
    st.plotly_chart(
        charts.forecast_chart(history, fc, "Year-over-year inflation: observed and forecast"),
        width="stretch",
    )
    st.caption(
        f"CPI is published about {target['publication_lag_months']} months late: the latest figure is for "
        f"**{month(fc['last_observed_period'])}**, so forecasts are made from **{month(fc['origin'])}**. "
        "Forecasts come from the naive baseline (the last published value), the benchmark every later model "
        "must beat. Shaded bands show how wrong it has actually been in the past."
    )

    st.subheader("Recent unusual movements")
    recent = fetch("/api/v1/anomalies", {"since": "2020-01-01"}, stop=False)
    if recent:
        st.dataframe(
            pd.DataFrame(recent)[["date", "series_name", "value", "status", "known_event"]],
            hide_index=True,
            width="stretch",
            column_config={
                "date": st.column_config.DateColumn("Date", format="MMM YYYY"),
                "series_name": "Indicator",
                "value": st.column_config.NumberColumn("Value", format="%.2f"),
                "status": "Status",
                "known_event": "Nearby known event",
            },
        )
    elif recent == []:
        st.info("No unusual movements flagged since 2020.")


def forecasts_page() -> None:
    st.title("Forecasts")
    models = fetch("/api/v1/models")
    c1, c2, c3 = st.columns([1.2, 2, 1.2])
    model = c1.selectbox("Model", [m["name"] for m in models], format_func=lambda m: MODEL_LABELS.get(m, m))
    horizons = c2.multiselect("Horizons (months ahead of the origin)", list(range(1, 13)), default=[1, 3, 6])
    window = c3.segmented_control("History shown", ["5 years", "10 years", "All"], default="10 years")
    if not horizons:
        st.info("Choose at least one horizon.")
        return

    target = fetch("/api/v1/target")
    fc = fetch("/api/v1/forecasts", {"model": model, "horizons": sorted(horizons)})
    years = {"5 years": 5, "10 years": 10}.get(window or "All")
    cutoff = f"{pd.Timestamp(fc['last_observed_period']).year - years}-01-01" if years else "0000"
    history = [p for p in target["points"] if p["date"] >= cutoff]

    st.plotly_chart(
        charts.forecast_chart(history, fc, f"{MODEL_LABELS.get(model, model)} forecast", show_splits=True),
        width="stretch",
    )
    st.caption(next(m["description"] for m in models if m["name"] == model) + " " + fc["interval_method"])

    table = pd.DataFrame(fc["points"])
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            "horizon": "Horizon (months)",
            "period": st.column_config.DateColumn("For", format="MMM YYYY"),
            "steps_beyond_last_observation": "Months past last data",
            "forecast": st.column_config.NumberColumn("Forecast %", format="%.1f"),
            **{
                c: st.column_config.NumberColumn(c.replace("_", " ") + " %", format="%.1f")
                for c in ("lower_80", "upper_80", "lower_95", "upper_95")
            },
        },
    )
    with st.expander("How to read this"):
        st.markdown(
            f"- **Origin {month(fc['origin'])}** is when the latest CPI "
            f"({month(fc['last_observed_period'])}) became available. A 1-month forecast is "
            "therefore 4 months past the last real data point.\n"
            "- Solid line: published data. Dashed line, hollow markers, and shading: forecasts.\n"
            "- Shaded backgrounds mark the validation (2017-2021) and held-out test (2022 onward) periods.\n"
            "- These are **baselines**. Machine-learning models (Milestone 3) are judged by whether "
            "they beat them."
        )


def indicators_page() -> None:
    st.title("Indicators")
    indicators = fetch("/api/v1/indicators")
    available = [i for i in indicators if i["n_obs"] > 0]
    sources = sorted({i["source_name"] for i in available})
    c1, c2 = st.columns([1, 2])
    source = c1.selectbox("Source", ["All sources", *sources])
    options = [i for i in available if source == "All sources" or i["source_name"] == source]
    ind = c2.selectbox(
        "Indicator", options, format_func=lambda i: f"{i['name']} ({i['country'] or 'global'})"
    )

    c3, c4, c5 = st.columns(3)
    monthly = ind["frequency"] == "monthly"
    transform = c3.radio(
        "Show",
        ["level", "yoy", "mom"] if monthly else ["level"],
        horizontal=True,
        format_func={"level": "Level", "yoy": "Year-over-year %", "mom": "Month-over-month %"}.get,
        help=None if monthly else "Percent-change views need a monthly series.",
    )
    first = pd.Timestamp(ind["start"]).year
    start_year = c4.number_input(
        "From year", min_value=first, max_value=pd.Timestamp(ind["end"]).year, value=max(first, 2000)
    )
    c5.caption(f"Published about **{ind['publication_lag_months']} months** after the period it describes.")

    data = fetch(
        f"/api/v1/indicators/{ind['slug']}", {"transform": transform, "start": f"{start_year}-01-01"}
    )
    st.plotly_chart(
        charts.line_chart(
            {ind["name"]: data["points"]}, ind["name"], data["unit"], zero_line=transform != "level"
        ),
        width="stretch",
    )
    fmt = (lambda d: str(pd.Timestamp(d).year)) if ind["frequency"] == "annual" else month
    meta = (
        f"**Source:** {ind['source_name']} · **Unit:** {ind['unit']} · **Frequency:** {ind['frequency']} · "
        f"**Coverage:** {fmt(ind['start'])} to {fmt(ind['end'])} ({ind['n_obs']} observations)"
    )
    st.markdown(meta)
    if ind["description"]:
        st.caption(ind["description"])
    df = pd.DataFrame(data["points"])
    st.download_button("Download CSV", df.to_csv(index=False), f"{ind['slug']}_{transform}.csv", "text/csv")


def anomalies_page() -> None:
    st.title("Unusual movements")
    st.markdown(
        "Observations whose period-over-period change is extreme for that series (robust z-score above 6). "
        "A flag is a **statistical signal, not a confirmed event**. Flags within a few months of a "
        "documented event are marked *consistent with known event*; the rest stay *unconfirmed* "
        "until someone investigates."
    )
    everything = fetch("/api/v1/anomalies")
    if not everything:
        st.info("No unusual movements flagged.")
        return
    df = pd.DataFrame(everything)
    c1, c2 = st.columns([2, 1])
    names = df.drop_duplicates("series").set_index("series")["series_name"].to_dict()
    series = c1.selectbox(
        "Indicator", [None, *names], format_func=lambda s: "All indicators" if s is None else names[s]
    )
    status = c2.selectbox(
        "Status",
        [None, "consistent with known event", "unconfirmed"],
        format_func=lambda s: "Any status" if s is None else s.capitalize(),
    )
    if series:
        df = df[df["series"] == series]
    if status:
        df = df[df["status"] == status]

    m1, m2, m3 = st.columns(3)
    m1.metric("Flags shown", len(df))
    m2.metric("Consistent with known event", int((df["status"] == "consistent with known event").sum()))
    m3.metric("Unconfirmed", int((df["status"] == "unconfirmed").sum()))

    if series:
        pts = fetch(f"/api/v1/indicators/{series}")
        st.plotly_chart(
            charts.flagged_chart(pts["points"], df.to_dict("records"), names[series], pts["unit"]),
            width="stretch",
        )
    st.dataframe(
        df[["date", "series_name", "value", "score", "status", "known_event"]],
        hide_index=True,
        width="stretch",
        column_config={
            "date": st.column_config.DateColumn("Date", format="MMM YYYY"),
            "series_name": "Indicator",
            "value": st.column_config.NumberColumn("Value", format="%.2f"),
            "score": st.column_config.NumberColumn("Robust z", format="%.1f"),
            "status": "Status",
            "known_event": "Nearby known event",
        },
    )


def evaluation_page() -> None:
    st.title("Model evaluation")
    ev = fetch("/api/v1/evaluation", {"include_backtest": True})
    st.markdown(
        f"Rolling-origin backtest over the validation window **{ev['evaluation_window'][0]} to "
        f"{ev['evaluation_window'][1]}**. Each forecast only used data published by its origin. "
        "The 2022+ test period is held out and not shown."
    )
    metric = st.segmented_control("Metric", ["MAE", "RMSE", "MASE"], default="MAE") or "MAE"
    scores = [{**r, "model": MODEL_LABELS.get(r["model"], r["model"])} for r in ev["scores"]]
    st.plotly_chart(charts.score_bars(scores, metric), width="stretch")
    best = ", ".join(
        f"{h} mo: **{MODEL_LABELS.get(m, m)}**"
        for h, m in sorted(ev["best_by_horizon"].items(), key=lambda x: int(x[0]))
    )
    st.markdown(f"Best by horizon (lowest MAE): {best}")
    st.dataframe(
        pd.DataFrame(scores),
        hide_index=True,
        width="stretch",
        column_config={
            "model": "Model",
            "horizon": "Horizon (months)",
            "n_forecasts": "Forecasts",
            **{m: st.column_config.NumberColumn(m, format="%.2f") for m in ("MAE", "RMSE", "MASE")},
        },
    )

    st.subheader("Backtest detail")
    c1, c2 = st.columns(2)
    model = c1.selectbox(
        "Model", sorted({s["model"] for s in ev["scores"]}), format_func=lambda m: MODEL_LABELS.get(m, m)
    )
    horizon = c2.selectbox("Horizon (months)", sorted({s["horizon"] for s in ev["scores"]}))
    st.plotly_chart(
        charts.backtest_chart(ev["backtest"], model, horizon, MODEL_LABELS.get(model, model)),
        width="stretch",
    )


def quality_page() -> None:
    st.title("Data quality")
    q = fetch("/api/v1/quality")
    cols = st.columns(4)
    labels = {
        "missing_value": "Missing values",
        "suspicious_change": "Flagged changes",
        "stale": "Stale series",
    }
    for col, (k, label) in zip(cols, labels.items(), strict=False):
        col.metric(label, q["checks"].get(k, 0))
    errors = sum(s["n_errors"] for s in q["series"])
    cols[3].metric(
        "Structural errors", errors, help="Duplicates, invalid or future dates, impossible values."
    )
    st.plotly_chart(charts.coverage_chart(q["series"], SOURCE_LABELS), width="stretch")
    table = pd.DataFrame(q["series"])
    table["source"] = table["source"].map(SOURCE_LABELS)
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            "series": "Series",
            "source": "Source",
            "frequency": "Frequency",
            "n_obs": "Observations",
            "n_missing": "Missing",
            "n_errors": "Errors",
            "n_flagged": "Flagged",
            "start": st.column_config.DateColumn("Start", format="YYYY-MM"),
            "end": st.column_config.DateColumn("End", format="YYYY-MM"),
            "missing_pct": st.column_config.NumberColumn("Missing %", format="%.1f"),
        },
    )


def news_page() -> None:
    st.title("News coverage")
    news = fetch("/api/v1/news/summary")
    st.info(news["note"], icon="ℹ️")
    if news["n_articles"] == 0:
        st.warning(
            "No articles ingested yet. Run `uv run economic-pulse ingest --source gdelt` "
            "(slow: about 5 s per request)."
        )
        return
    c1, c2, c3 = st.columns(3)
    c1.metric("Articles", news["n_articles"])
    c2.metric("First seen", month(news["first"]))
    c3.metric("Latest", month(news["last"]))
    st.plotly_chart(charts.bars(news["by_month"], "Articles per month", "articles"), width="stretch")
    a, b = st.columns(2)
    a.dataframe(pd.Series(news["by_query"], name="articles").rename_axis("query"), width="stretch")
    b.dataframe(pd.Series(news["by_language"], name="articles").rename_axis("language"), width="stretch")


# ── shell ──────────────────────────────────────────────────────────────────
def sidebar() -> None:
    with st.sidebar:
        st.markdown("### EconomicPulse")
        st.caption("Ethiopian macroeconomic monitoring")
        try:
            health = client.get("/health", timeout=5)
        except ApiError as exc:
            # The page body shows the full message; keep the sidebar short.
            st.error("API offline" if exc.code == "unreachable" else f"API error: {exc.code}", icon="⚠️")
            st.caption(f"API: `{client.base_url()}`")
            return
        if health["data_loaded"]:
            st.success(f"API online · {health['n_series']} series", icon="✅")
        else:
            st.warning("API online, but no data is loaded.", icon="⚠️")
        st.caption(f"API: `{client.base_url()}`  \nData version: `{health['data_version']}`")
        if st.button("Refresh data"):
            st.cache_data.clear()
            st.rerun()


PAGES = [
    st.Page(overview, title="Overview", icon="🏠", url_path="overview", default=True),
    st.Page(forecasts_page, title="Forecasts", icon="📈", url_path="forecasts"),
    st.Page(indicators_page, title="Indicators", icon="📊", url_path="indicators"),
    st.Page(anomalies_page, title="Unusual movements", icon="🔎", url_path="anomalies"),
    st.Page(evaluation_page, title="Model evaluation", icon="🎯", url_path="evaluation"),
    st.Page(quality_page, title="Data quality", icon="🧪", url_path="quality"),
    st.Page(news_page, title="News", icon="📰", url_path="news"),
]

sidebar()
st.navigation(PAGES).run()
