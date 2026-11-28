"""Plotly figure builders for the dashboard.

Same visual system as the EDA figures (``analysis.visualization``): the validated
categorical order, thin lines, recessive grid, one y-axis per chart. Interactive hover is
on for every chart (a unified crosshair on time series). Forecasts are always visually
distinct from history: dashed line, hollow markers, shaded intervals, and a labelled
"forecast origin" divider.
"""

from __future__ import annotations

from collections.abc import Mapping

import pandas as pd
import plotly.graph_objects as go

from economic_pulse.analysis.visualization import CATEGORICAL, GRID, MUTED, TEXT_PRIMARY, TEXT_SECONDARY

FONT = "Inter, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
INTERVAL_FILL = {80: "rgba(244,114,48,0.28)", 95: "rgba(244,114,48,0.13)"}  # slot-2 orange at two strengths
SPLIT_FILL = {"validation": "rgba(37,125,224,0.06)", "test": "rgba(102,102,102,0.07)"}


def _layout(fig: go.Figure, title: str = "", ytitle: str = "", height: int = 380) -> go.Figure:
    fig.update_layout(
        title={"text": title, "x": 0, "xanchor": "left", "font": {"size": 15, "color": TEXT_PRIMARY}},
        height=height,
        margin={"l": 10, "r": 10, "t": 50 if title else 20, "b": 10},
        paper_bgcolor="white",
        plot_bgcolor="white",
        font={"family": FONT, "size": 12, "color": TEXT_SECONDARY},
        hovermode="x unified",
        hoverlabel={"bgcolor": "white", "font": {"color": TEXT_PRIMARY}},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.0, "x": 0, "title": None},
    )
    fig.update_xaxes(showgrid=False, linecolor="#c8c8c8", ticks="outside", tickcolor="#c8c8c8")
    fig.update_yaxes(gridcolor=GRID, zerolinecolor="#c8c8c8", title=ytitle)
    return fig


def _points_frame(points: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(points)
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
    return df


def line_chart(
    series: Mapping[str, list[dict]], title: str, ytitle: str = "", zero_line: bool = False
) -> go.Figure:
    """Several series on one shared y-axis (pass comparable units only)."""
    fig = go.Figure()
    for i, (name, pts) in enumerate(series.items()):
        df = _points_frame(pts)
        if df.empty:
            continue
        fig.add_scatter(
            x=df["date"],
            y=df["value"],
            name=name,
            mode="lines",
            line={"color": CATEGORICAL[i], "width": 2},
            hovertemplate="%{y:.2f}",
        )
    if zero_line:
        fig.add_hline(y=0, line={"color": "#c8c8c8", "width": 1})
    fig.update_layout(showlegend=len(series) > 1)
    return _layout(fig, title, ytitle)


def forecast_chart(history: list[dict], forecast: dict, title: str, show_splits: bool = False) -> go.Figure:
    """History (solid) plus forecast (dashed, hollow markers) with 80% / 95% intervals."""
    hist = _points_frame(history)
    pts = pd.DataFrame(forecast["points"])
    pts["period"] = pd.to_datetime(pts["period"])
    last_date = pd.Timestamp(forecast["last_observed_period"])
    origin = pd.Timestamp(forecast["origin"])

    fig = go.Figure()
    if show_splits and "split" in hist:
        for split, fill in SPLIT_FILL.items():
            part = hist[hist["split"] == split]
            if not part.empty:
                fig.add_vrect(
                    x0=part["date"].min(),
                    x1=part["date"].max(),
                    fillcolor=fill,
                    line_width=0,
                    annotation_text=split,
                    annotation_position="top left",
                    annotation_font={"size": 10, "color": TEXT_SECONDARY},
                )

    # Bridge the bands from the last observation so the fan visibly starts from known data.
    anchor = {"period": last_date, "forecast": forecast["last_observed_value"]}
    for level in (95, 80):
        lo, hi = f"lower_{level}", f"upper_{level}"
        if lo in pts and pts[lo].notna().all():
            band = pd.concat(
                [pd.DataFrame([{**anchor, lo: anchor["forecast"], hi: anchor["forecast"]}]), pts]
            )
            fig.add_scatter(
                x=band["period"],
                y=band[hi],
                mode="lines",
                line={"width": 0},
                showlegend=False,
                hoverinfo="skip",
            )
            fig.add_scatter(
                x=band["period"],
                y=band[lo],
                mode="lines",
                line={"width": 0},
                fill="tonexty",
                fillcolor=INTERVAL_FILL[level],
                name=f"{level}% interval",
                hoverinfo="skip",
            )

    fig.add_scatter(
        x=hist["date"],
        y=hist["value"],
        name="Observed",
        mode="lines",
        line={"color": CATEGORICAL[0], "width": 2},
        hovertemplate="%{y:.1f}%",
    )
    path = pd.concat([pd.DataFrame([anchor]), pts[["period", "forecast"]]])
    custom = pts[[c for c in ("lower_80", "upper_80") if c in pts]].to_numpy() if "lower_80" in pts else None
    fig.add_scatter(
        x=path["period"],
        y=path["forecast"],
        name="Forecast",
        mode="lines",
        line={"color": CATEGORICAL[1], "width": 2, "dash": "dash"},
        hoverinfo="skip",
        showlegend=False,
    )
    fig.add_scatter(
        x=pts["period"],
        y=pts["forecast"],
        name="Forecast",
        mode="markers",
        marker={"color": "white", "size": 9, "line": {"color": CATEGORICAL[1], "width": 2}},
        customdata=custom,
        hovertemplate="forecast %{y:.1f}%"
        + (" (80%: %{customdata[0]:.1f} to %{customdata[1]:.1f})" if custom is not None else ""),
    )
    fig.add_vline(x=origin, line={"color": MUTED, "width": 1, "dash": "dot"})
    fig.add_annotation(
        x=origin,
        y=1,
        yref="paper",
        text="forecast origin",
        showarrow=False,
        xanchor="left",
        yanchor="top",
        font={"size": 10, "color": TEXT_SECONDARY},
    )
    fig.add_hline(y=0, line={"color": "#c8c8c8", "width": 1})
    return _layout(fig, title, "% year over year", height=420)


def flagged_chart(points: list[dict], anomalies: list[dict], title: str, ytitle: str) -> go.Figure:
    """A series with its flagged observations; status shown by colour *and* marker shape."""
    df = _points_frame(points)
    fig = go.Figure()
    fig.add_scatter(
        x=df["date"],
        y=df["value"],
        name="value",
        mode="lines",
        line={"color": CATEGORICAL[0], "width": 2},
        hovertemplate="%{y:.2f}",
    )
    styles = {
        "consistent with known event": (CATEGORICAL[2], "diamond"),
        "unconfirmed": (CATEGORICAL[7], "circle"),
    }
    an = pd.DataFrame(anomalies)
    if not an.empty:
        an["date"] = pd.to_datetime(an["date"])
        for status, (color, symbol) in styles.items():
            part = an[an["status"] == status]
            if part.empty:
                continue
            fig.add_scatter(
                x=part["date"],
                y=part["value"],
                name=status,
                mode="markers",
                marker={"color": color, "symbol": symbol, "size": 11, "line": {"color": "white", "width": 2}},
                customdata=part[["known_event", "score"]].fillna("none").to_numpy(),
                hovertemplate="%{y:.2f} · z=%{customdata[1]} · event: %{customdata[0]}<extra>"
                + status
                + "</extra>",
            )
    return _layout(fig, title, ytitle)


def score_bars(scores: list[dict], metric: str = "MAE") -> go.Figure:
    df = pd.DataFrame(scores)
    fig = go.Figure()
    for i, (model, g) in enumerate(df.groupby("model", sort=False)):
        fig.add_bar(
            x=[f"{h} mo" for h in g["horizon"]],
            y=g[metric],
            name=model,
            marker={"color": CATEGORICAL[i], "line": {"color": "white", "width": 2}},
            hovertemplate=f"{model}: %{{y:.2f}}<extra></extra>",
        )
    fig.update_layout(barmode="group", bargap=0.25)
    unit = "percentage points" if metric != "MASE" else "relative to in-sample naive (below 1 is better)"
    return _layout(fig, f"{metric} by forecast horizon (validation)", unit, height=340)


def backtest_chart(rows: list[dict], model: str, horizon: int, label: str | None = None) -> go.Figure:
    label = label or model
    df = pd.DataFrame([r for r in rows if r["model"] == model and r["horizon"] == horizon])
    df["period"] = pd.to_datetime(df["period"])
    fig = go.Figure()
    fig.add_scatter(
        x=df["period"],
        y=df["actual"],
        name="Actual",
        mode="lines",
        line={"color": CATEGORICAL[0], "width": 2},
        hovertemplate="%{y:.1f}%",
    )
    fig.add_scatter(
        x=df["period"],
        y=df["forecast"],
        name=f"{label}, {horizon}-month forecast",
        mode="lines",
        line={"color": CATEGORICAL[1], "width": 2, "dash": "dash"},
        hovertemplate="%{y:.1f}%",
    )
    return _layout(
        fig, f"Backtest: what {label} would have forecast {horizon} months ahead", "% year over year"
    )


def bars(points: list[dict], title: str, ytitle: str) -> go.Figure:
    df = _points_frame(points)
    fig = go.Figure(
        go.Bar(
            x=df["date"],
            y=df["value"],
            marker={"color": CATEGORICAL[0]},
            hovertemplate="%{x|%b %Y}: %{y:.0f}<extra></extra>",
        )
    )
    fig.update_layout(hovermode="closest")
    return _layout(fig, title, ytitle, height=300)


def coverage_chart(series: list[dict], labels: Mapping[str, str] | None = None) -> go.Figure:
    df = pd.DataFrame(series).dropna(subset=["start", "end"])
    source_order = ["imf", "world_bank", "fred", "local"]
    colors = {s: CATEGORICAL[i] for i, s in enumerate(source_order)}
    df = df.sort_values(["source", "start"], ascending=[True, False])
    fig = go.Figure()
    for src, g in df.groupby("source", sort=False):
        fig.add_bar(
            y=g["series"],
            x=(pd.to_datetime(g["end"]) - pd.to_datetime(g["start"])).dt.days * 86_400_000,
            base=pd.to_datetime(g["start"]),
            orientation="h",
            name=(labels or {}).get(src, src),
            marker={"color": colors.get(src, MUTED)},
            customdata=g[["start", "end"]].to_numpy(),
            hovertemplate="%{y}: %{customdata[0]} to %{customdata[1]}<extra>" + src + "</extra>",
        )
    fig.update_xaxes(type="date")
    fig.update_layout(hovermode="closest", barmode="overlay")
    return _layout(fig, "Coverage by series", "", height=max(320, 22 * len(df) + 80))
