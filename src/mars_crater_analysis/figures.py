"""Figures for the README and the report, drawn with Matplotlib.

The charts share one restrained style: a white surface, hairline grids, one blue ramp for
density and magnitude, and one orange accent for fitted lines. Every value a chart shows is also
written to a table, so no number is available only as a picture.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from matplotlib.figure import Figure

from mars_crater_analysis.inference import AnovaResult, CorrelationResult
from mars_crater_analysis.study import StudySpec, format_latitude

SURFACE = "#ffffff"
INK = "#191919"
INK_MUTED = "#666666"
GRID = "#e7e7e7"
BASELINE = "#c2c2c2"
ACCENT = "#257de0"
FIT_LINE = "#f47230"

#: Light-to-dark blue ramp used for every density and magnitude encoding.
DENSITY = LinearSegmentedColormap.from_list(
    "crater_density",
    ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"],
)

DPI = 150

_STYLE = {
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "font.family": "sans-serif",
    "font.sans-serif": ["Inter", "Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 9,
    "text.color": INK,
    "axes.labelcolor": INK_MUTED,
    "axes.titlecolor": INK,
    "axes.titlesize": 10,
    "axes.titleweight": "semibold",
    "axes.titlelocation": "left",
    "axes.titlepad": 8,
    "axes.edgecolor": BASELINE,
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "grid.linestyle": "-",
    "xtick.color": INK_MUTED,
    "ytick.color": INK_MUTED,
    "xtick.labelcolor": INK_MUTED,
    "ytick.labelcolor": INK_MUTED,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "xtick.major.pad": 5,
    "ytick.major.pad": 5,
    "legend.frameon": False,
}


@contextmanager
def _style() -> Iterator[None]:
    with plt.rc_context(_STYLE):
        yield


def _save(figure: Figure, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=DPI, bbox_inches="tight", pad_inches=0.15)
    plt.close(figure)
    return path


def _caption(figure: Figure, text: str) -> None:
    figure.text(0.01, -0.01, text, ha="left", va="top", color=INK_MUTED, fontsize=8)


def _colorbar(figure: Figure, artist, ax, label: str) -> None:
    bar = figure.colorbar(artist, ax=ax, pad=0.015, fraction=0.035, aspect=30)
    bar.outline.set_visible(False)
    bar.ax.tick_params(length=0, labelsize=8, labelcolor=INK_MUTED)
    bar.set_label(label, color=INK_MUTED, fontsize=8)


def _latitude_ticks(ax) -> None:
    ticks = np.arange(-90, 91, 45)
    ax.set_yticks(ticks, [format_latitude(tick) for tick in ticks])


def _longitude_ticks(ax) -> None:
    ticks = np.arange(-180, 181, 60)
    labels = ["0°" if tick == 0 else f"{abs(tick)}°{'E' if tick > 0 else 'W'}" for tick in ticks]
    ax.set_xticks(ticks, labels)


def crater_maps(catalogue: pd.DataFrame, sample: pd.DataFrame, spec: StudySpec, path: Path) -> Path:
    """Where the craters are: the whole catalogue above, the study sample below."""
    with _style():
        figure, axes = plt.subplots(2, 1, figsize=(9.2, 8.6), constrained_layout=True)
        panels = [
            (catalogue, f"All {len(catalogue):,} craters in the catalogue", 180),
            (
                sample,
                f"Study sample: {len(sample):,} layered-ejecta craters with a measured depth",
                90,
            ),
        ]
        for ax, (frame, title, grid) in zip(axes, panels, strict=True):
            artist = ax.hexbin(
                frame["longitude"],
                frame["latitude"],
                gridsize=(grid, grid // 3),
                extent=(-180, 180, -90, 90),
                cmap=DENSITY,
                norm=LogNorm(),
                mincnt=1,
                linewidths=0,
            )
            for edge in spec.band_edges[1:-1]:
                ax.axhline(edge, color=INK_MUTED, linewidth=0.8, alpha=0.6, zorder=3)
            ax.set(xlim=(-180, 180), ylim=(-90, 90), title=title)
            ax.set_aspect("equal")
            ax.grid(False)
            _latitude_ticks(ax)
            _longitude_ticks(ax)
            _colorbar(figure, artist, ax, "Craters per cell")
        _caption(
            figure,
            "Planetocentric latitude and east longitude. Horizontal lines mark the latitude bands"
            " used in the tests. Data: Robbins & Hynek (2012).",
        )
        return _save(figure, path)


def depth_vs_diameter(sample: pd.DataFrame, fit: CorrelationResult, path: Path) -> Path:
    """Depth against diameter for every crater in the sample, with the least-squares line."""
    with _style():
        figure, ax = plt.subplots(figsize=(8.6, 5.2), constrained_layout=True)
        artist = ax.hexbin(
            sample["diameter_km"],
            sample["depth_km"],
            gridsize=(70, 42),
            extent=(0, sample["diameter_km"].max(), 0, sample["depth_km"].max()),
            cmap=DENSITY,
            norm=LogNorm(),
            mincnt=1,
            linewidths=0,
        )
        x_end = float(sample["diameter_km"].max())
        y_top = float(sample["depth_km"].max()) * 1.05
        xs = np.array([0.0, x_end])
        ax.plot(xs, fit.intercept + fit.slope * xs, color=FIT_LINE, linewidth=2, zorder=4)
        anchor = 0.45 * x_end
        ax.annotate(
            f"Least-squares line\ndepth = {fit.intercept:.3f} + {fit.slope:.4f} × diameter\n"
            f"r = {fit.pearson_r:.2f}, r² = {fit.r_squared:.2f}",
            xy=(anchor, fit.intercept + fit.slope * anchor),
            xytext=(0.03 * x_end, 0.80 * y_top),
            color=INK,
            fontsize=8.5,
            arrowprops={"arrowstyle": "-", "color": INK_MUTED, "linewidth": 0.8},
        )
        ax.set(
            xlim=(0, x_end * 1.01),
            ylim=(0, y_top),
            xlabel="Rim diameter (km)",
            ylabel="Rim-to-floor depth (km)",
            title=f"Wider craters are deeper: {fit.n:,} craters",
        )
        _colorbar(figure, artist, ax, "Craters per cell")
        return _save(figure, path)


def latitude_bands(anova: AnovaResult, deep_share: pd.Series, spec: StudySpec, path: Path) -> Path:
    """Mean depth (with a 95% interval) and share of deep craters in each latitude band."""
    groups = anova.groups.loc[list(deep_share.index)]
    positions = np.arange(len(groups))
    sem = groups["std"] / np.sqrt(groups["n"])
    half_width = 1.96 * sem

    with _style():
        figure, (left, right) = plt.subplots(
            1, 2, figsize=(9.2, 3.6), sharey=True, constrained_layout=True
        )

        left.errorbar(
            groups["mean"],
            positions,
            xerr=half_width,
            fmt="none",
            ecolor=ACCENT,
            elinewidth=2,
            capsize=0,
            zorder=3,
        )
        left.scatter(
            groups["mean"], positions, s=64, color=ACCENT, edgecolor=SURFACE, linewidth=2, zorder=4
        )
        for y, (mean, width, n) in enumerate(
            zip(groups["mean"], half_width, groups["n"], strict=True)
        ):
            left.annotate(
                f"{mean:.2f} ± {width:.2f} km  (n = {n:,})",
                xy=(mean + width, y),
                xytext=(8, 0),
                textcoords="offset points",
                va="center",
                color=INK,
                fontsize=8.5,
            )
        left.set(
            xlim=(0, max(groups["mean"] + half_width) * 1.75),
            xlabel="Mean rim-to-floor depth (km) ± 95% confidence interval",
            title="Mean depth",
        )
        left.grid(axis="y", visible=False)

        shares = 100 * deep_share.to_numpy()
        right.barh(positions, shares, height=0.42, color=ACCENT, zorder=3)
        for y, share in enumerate(shares):
            right.annotate(
                f"{share:.1f}%",
                xy=(share, y),
                xytext=(6, 0),
                textcoords="offset points",
                va="center",
                color=INK,
                fontsize=8.5,
            )
        right.set(
            xlim=(0, max(shares) * 1.25),
            xlabel=f"Craters deeper than {spec.deep_threshold_km:g} km (%)",
            title=f"Share deeper than {spec.deep_threshold_km:g} km",
        )
        right.grid(axis="y", visible=False)

        left.set_yticks(positions, groups.index)
        left.set_ylabel("Latitude band")
        figure.suptitle(
            "Craters near the equator are deeper than craters near the poles",
            x=0.01,
            ha="left",
            fontsize=11,
            fontweight="semibold",
        )
        return _save(figure, path)


def moderation_panels(sample: pd.DataFrame, by_group: pd.DataFrame, path: Path) -> Path:
    """One depth-against-diameter panel per latitude band, north at the top."""
    bands = list(by_group.index)[::-1]
    x_max = float(sample["diameter_km"].max())
    y_max = float(sample["depth_km"].max())

    with _style():
        figure, axes = plt.subplots(
            2, 2, figsize=(9.2, 6.6), sharex=True, sharey=True, constrained_layout=True
        )
        for ax, band in zip(axes.ravel(), bands, strict=True):
            subset = sample[sample["latitude_band"] == band]
            row = by_group.loc[band]
            artist = ax.hexbin(
                subset["diameter_km"],
                subset["depth_km"],
                gridsize=(40, 24),
                extent=(0, x_max, 0, y_max),
                cmap=DENSITY,
                norm=LogNorm(vmin=1, vmax=400),
                mincnt=1,
                linewidths=0,
            )
            xs = np.array([0.0, x_max])
            ax.plot(xs, row["intercept"] + row["slope"] * xs, color=FIT_LINE, linewidth=2)
            ax.set_title(f"{band}   r = {row['pearson_r']:.2f}, slope = {row['slope']:.3f}")
            ax.text(
                0.98,
                0.04,
                f"n = {int(row['n']):,}",
                transform=ax.transAxes,
                ha="right",
                color=INK_MUTED,
                fontsize=8,
            )
            ax.set(xlim=(0, x_max), ylim=(0, y_max))
        for ax in axes[-1]:
            ax.set_xlabel("Rim diameter (km)")
        for ax in axes[:, 0]:
            ax.set_ylabel("Depth (km)")
        _colorbar(figure, artist, axes, "Craters per cell")
        figure.suptitle(
            "Depth against diameter in each latitude band (orange: least-squares line)",
            x=0.01,
            ha="left",
            fontsize=11,
            fontweight="semibold",
        )
        return _save(figure, path)


def distributions(diameter_bins: pd.DataFrame, depth_bins: pd.DataFrame, path: Path) -> Path:
    """Histograms of diameter and depth in the study sample, from the binned frequency tables."""
    panels = [
        (diameter_bins, "Rim diameter (km)", "Diameter"),
        (depth_bins, "Rim-to-floor depth (km)", "Depth"),
    ]
    with _style():
        figure, axes = plt.subplots(1, 2, figsize=(9.2, 3.6), constrained_layout=True)
        for ax, (table, xlabel, title) in zip(axes, panels, strict=True):
            widths = table["upper"] - table["lower"]
            ax.bar(
                table["lower"],
                table["percent"],
                width=widths * 0.72,
                align="edge",
                color=ACCENT,
                zorder=3,
            )
            peak = table["percent"].idxmax()
            ax.annotate(
                f"{table.loc[peak, 'percent']:.1f}%",
                xy=(table.loc[peak, "lower"], table.loc[peak, "percent"]),
                xytext=(0, 4),
                textcoords="offset points",
                ha="left",
                color=INK,
                fontsize=8.5,
            )
            # Stop one bin after the last non-empty one rather than at the sample's hard limit.
            filled = table.index[table["count"] > 0]
            last = table.index.get_loc(filled[-1])
            right_edge = table["upper"].iloc[min(last + 1, len(table) - 1)]
            ax.set(
                xlim=(table["lower"].iloc[0], right_edge),
                ylim=(0, table["percent"].max() * 1.15),
                xlabel=xlabel,
                ylabel="Share of craters (%)",
                title=title,
            )
            ax.grid(axis="x", visible=False)
        figure.suptitle(
            "Most craters in the sample are under 10 km wide and under 1 km deep",
            x=0.01,
            ha="left",
            fontsize=11,
            fontweight="semibold",
        )
        return _save(figure, path)
