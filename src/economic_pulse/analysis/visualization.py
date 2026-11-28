"""Plotting helpers shared by the EDA notebooks and reports.

One style for every figure: recessive grid and axes, thin lines, a fixed categorical
order (colour follows the entity, never its rank), a single-hue sequential ramp, and a
blue/grey/red diverging map for signed values such as correlations. Never two y-axes on
one chart: series on different scales get their own panels or are indexed to a base.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

# Validated categorical order (light surface). Assign in this order; never cycle.
CATEGORICAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
SEQUENTIAL_BLUE = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
DIVERGING = LinearSegmentedColormap.from_list(
    "ep_diverging", ["#1757ac", "#84b9f3", "#efefef", "#f39a9b", "#c22f30"]
)
SEQUENTIAL = LinearSegmentedColormap.from_list("ep_sequential", SEQUENTIAL_BLUE)

TEXT_PRIMARY = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e6e6e6"
AXIS = "#c8c8c8"
MUTED = "#9c9c9c"  # context lines and event markers

# Fixed colour per data source, so a source is always the same hue in every figure.
SOURCE_COLORS = {
    "imf": CATEGORICAL[0],
    "world_bank": CATEGORICAL[1],
    "fred": CATEGORICAL[2],
    "local": CATEGORICAL[3],
}
SOURCE_LABELS = {"imf": "IMF", "world_bank": "World Bank", "fred": "FRED", "local": "Local (NBE)"}

# Documented economic events used to annotate Ethiopian series.
ETHIOPIA_EVENTS: dict[str, str] = {
    "1992-10-01": "Birr devalued",
    "2008-06-01": "Food-price peak",
    "2010-09-01": "Birr devalued 17%",
    "2017-10-01": "Birr devalued 15%",
    "2020-11-01": "Northern conflict",
    "2024-07-01": "Birr floated",
}

DEVALUATIONS = {k: v for k, v in ETHIOPIA_EVENTS.items() if v.startswith("Birr")}

FIG_DIR = Path("reports/figures/eda")


def apply_style() -> None:
    mpl.rcParams.update(
        {
            "figure.figsize": (10, 4.2),
            "figure.dpi": 110,
            "savefig.dpi": 150,
            "savefig.bbox": "tight",
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": AXIS,
            "axes.labelcolor": TEXT_SECONDARY,
            "axes.titlecolor": TEXT_PRIMARY,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.labelsize": 9.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "axes.axisbelow": True,
            "axes.prop_cycle": mpl.cycler(color=CATEGORICAL),
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "xtick.color": TEXT_SECONDARY,
            "ytick.color": TEXT_SECONDARY,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
            "lines.linewidth": 1.6,
            "legend.frameon": False,
            "legend.fontsize": 9,
            "font.size": 10,
        }
    )


def save(fig: plt.Figure, name: str, fig_dir: Path | None = None) -> Path:
    directory = Path(fig_dir or FIG_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.png"
    fig.savefig(path)
    return path


def annotate_events(ax: plt.Axes, events: Mapping[str, str] | None = None, label: bool = True) -> None:
    """Thin vertical markers for known events, labelled in headroom above the data.

    Labels are horizontal and alternate between two rows so neighbours never collide,
    and the y-range is extended so no label sits on top of the data.
    """
    events = ETHIOPIA_EVENTS if events is None else events
    lo, hi = (mpl.dates.num2date(x).replace(tzinfo=None) for x in ax.get_xlim())
    visible = [(pd.Timestamp(w), t) for w, t in sorted(events.items()) if lo <= pd.Timestamp(w) <= hi]
    if not visible:
        return
    if label:
        # Reserve the top ~20% of the axes for labels, in data units appropriate to the scale.
        ymin, ymax = ax.get_ylim()
        if ax.get_yscale() == "log":
            ax.set_ylim(ymin, ymax * (ymax / ymin) ** 0.28)
        else:
            ax.set_ylim(ymin, ymax + 0.28 * (ymax - ymin))
    label_pos = mpl.transforms.blended_transform_factory(ax.transData, ax.transAxes)
    for i, (ts, text) in enumerate(visible):
        ax.axvline(ts, color=MUTED, linewidth=0.8, linestyle=(0, (3, 3)), zorder=0)
        if label:
            ax.text(
                ts,
                0.95 if i % 2 == 0 else 0.87,
                f" {text}",
                transform=label_pos,
                va="center",
                ha="left",
                fontsize=7.5,
                color=TEXT_SECONDARY,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.5},
            )


def coverage_timeline(summary: pd.DataFrame, title: str = "Coverage by series") -> plt.Figure:
    """Horizontal span per series from first to last observation, coloured by source."""
    df = summary.sort_values(["source", "start"], ascending=[True, False]).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(10, 0.32 * len(df) + 1.2))
    for i, row in df.iterrows():
        start, end = pd.Timestamp(row["start"]), pd.Timestamp(row["end"])
        ax.barh(
            i,
            (end - start).days,
            left=start,
            height=0.6,
            color=SOURCE_COLORS[row["source"]],
            edgecolor="white",
            linewidth=1,
        )
        if row.get("is_target"):
            ax.text(end, i, "  target", va="center", fontsize=8, color=TEXT_PRIMARY, fontweight="bold")
    ax.set_yticks(range(len(df)), df["series"])
    ax.xaxis_date()
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    ax.set_title(title)
    handles = [
        mpl.patches.Patch(color=SOURCE_COLORS[s], label=SOURCE_LABELS[s]) for s in df["source"].unique()
    ]
    ax.legend(handles=handles, loc="upper left", ncols=len(handles), bbox_to_anchor=(0, -0.04))
    return fig


def line(
    series: pd.Series | Mapping[str, pd.Series],
    title: str,
    ylabel: str = "",
    events: bool | Mapping[str, str] = False,
    ax: plt.Axes | None = None,
    zero_line: bool = False,
) -> plt.Figure:
    """Line chart; several series share one y-axis, so pass only comparable units."""
    fig, ax = (ax.figure, ax) if ax is not None else plt.subplots()
    items = {series.name or "": series} if isinstance(series, pd.Series) else dict(series)
    for name, s in items.items():
        ax.plot(s.index, s.to_numpy(), label=name)
    if zero_line:
        ax.axhline(0, color=AXIS, linewidth=1)
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    if len(items) > 1:
        ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0))
    if events:
        annotate_events(ax, None if events is True else events)
    return fig


def correlation_heatmap(corr: pd.DataFrame, title: str, annotate: bool = True) -> plt.Figure:
    n = len(corr)
    fig, ax = plt.subplots(figsize=(0.55 * n + 3, 0.5 * n + 1.5))
    im = ax.imshow(corr.to_numpy(), cmap=DIVERGING, vmin=-1, vmax=1)
    ax.set_xticks(range(n), corr.columns, rotation=60, ha="right")
    ax.set_yticks(range(n), corr.index)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    if annotate:
        for i in range(n):
            for j in range(n):
                v = corr.to_numpy()[i, j]
                if np.isfinite(v):
                    ax.text(
                        j,
                        i,
                        f"{v:.2f}",
                        ha="center",
                        va="center",
                        fontsize=7,
                        color="white" if abs(v) > 0.6 else TEXT_PRIMARY,
                    )
    fig.colorbar(im, ax=ax, shrink=0.7, label="correlation")
    ax.set_title(title)
    return fig


def bars(values: pd.Series, title: str, ylabel: str = "", highlight: Iterable | None = None) -> plt.Figure:
    """Vertical bars; ``highlight`` indices take slot-1 blue, the rest a muted step."""
    highlight = set(highlight or [])
    colors = [
        CATEGORICAL[0] if (not highlight or k in highlight) else SEQUENTIAL_BLUE[1] for k in values.index
    ]
    fig, ax = plt.subplots()
    ax.bar(
        [str(k) for k in values.index],
        values.to_numpy(),
        color=colors,
        width=0.7,
        edgecolor="white",
        linewidth=1,
    )
    ax.axhline(0, color=AXIS, linewidth=1)
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    return fig
