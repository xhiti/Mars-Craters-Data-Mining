"""Descriptive statistics: frequency tables and five-number summaries."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise

import numpy as np
import pandas as pd


def _with_shares(counts: pd.Series) -> pd.DataFrame:
    table = counts.rename("count").to_frame()
    total = table["count"].sum()
    table["percent"] = 100 * table["count"] / total if total else 0.0
    table["cumulative_percent"] = table["percent"].cumsum()
    return table


def frequency_table(values: pd.Series, *, top: int | None = None) -> pd.DataFrame:
    """Count how often each value occurs, with percentages and running totals.

    Missing values are left out, so the percentages describe the craters that have a value.
    Numeric values are listed in ascending order; text values from most to least frequent. With
    ``top``, only the most frequent values are listed and the rest are folded into ``Other``.
    """
    present = values.dropna()
    counts = present.value_counts()
    if pd.api.types.is_numeric_dtype(present):
        counts = counts.sort_index()

    if top is not None and len(counts) > top:
        head = counts.sort_values(ascending=False, kind="stable").iloc[:top]
        other = pd.Series({"Other": counts.sum() - head.sum()})
        counts = pd.concat([head, other])

    counts.index = counts.index.astype(str)
    counts.index.name = values.name
    return _with_shares(counts)


def bin_edges(start: float, stop: float, step: float) -> np.ndarray:
    """Evenly spaced bin edges that cover ``[start, stop]`` without floating-point drift."""
    if step <= 0 or stop <= start:
        raise ValueError("bins need a positive step and stop > start")
    count = int(np.ceil(round((stop - start) / step, 9)))
    return np.round(start + step * np.arange(count + 1), 9)


def binned_frequency(values: pd.Series, edges: Sequence[float]) -> pd.DataFrame:
    """Count values in consecutive bins ``(lower, upper]``; the first bin includes its lower edge.

    Values outside the edges are not counted.
    """
    edges = np.asarray(edges, dtype=float)
    labels = [f"{lower:g} to {upper:g}" for lower, upper in pairwise(edges)]
    binned = pd.cut(values, bins=edges, labels=labels, include_lowest=True)
    counts = binned.value_counts(sort=False)
    counts.index = counts.index.astype(str)
    counts.index.name = values.name
    table = _with_shares(counts)
    table.insert(0, "lower", edges[:-1])
    table.insert(1, "upper", edges[1:])
    return table


def summary_statistics(frame: pd.DataFrame, columns: Sequence[str]) -> pd.DataFrame:
    """Location and spread of each numeric column, one row per column."""
    rows = {}
    for column in columns:
        values = frame[column].dropna()
        quartiles = values.quantile([0.25, 0.5, 0.75])
        rows[column] = {
            "n": len(values),
            "mean": values.mean(),
            "std": values.std(ddof=1),
            "min": values.min(),
            "q1": quartiles.loc[0.25],
            "median": quartiles.loc[0.5],
            "q3": quartiles.loc[0.75],
            "max": values.max(),
        }
    summary = pd.DataFrame.from_dict(rows, orient="index")
    summary.index.name = "variable"
    return summary.astype({"n": "int64"})
