from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from mars_crater_analysis.descriptive import (
    bin_edges,
    binned_frequency,
    frequency_table,
    summary_statistics,
)


def test_frequency_table_counts_shares_and_running_totals():
    values = pd.Series([2, 1, 1, 0, 1, 2, None], name="layers")
    table = frequency_table(values)
    assert table.index.tolist() == ["0.0", "1.0", "2.0"]
    assert table["count"].tolist() == [1, 3, 2]
    assert table["percent"].sum() == pytest.approx(100)
    assert table["cumulative_percent"].iloc[-1] == pytest.approx(100)
    assert table.index.name == "layers"


def test_frequency_table_of_integers_keeps_numeric_order():
    table = frequency_table(pd.Series([10, 2, 2, 1], name="n"))
    assert table.index.tolist() == ["1", "2", "10"]


def test_frequency_table_lists_text_by_frequency_and_folds_the_tail():
    values = pd.Series(list("aaaabbbccd"), name="class")
    table = frequency_table(values, top=2)
    assert table.index.tolist() == ["a", "b", "Other"]
    assert table["count"].tolist() == [4, 3, 3]
    assert table["count"].sum() == len(values)


def test_frequency_table_of_only_missing_values_is_empty():
    table = frequency_table(pd.Series([None, None], name="x", dtype=float))
    assert table.empty


def test_bin_edges_do_not_drift():
    edges = bin_edges(0, 3, 0.3)
    assert len(edges) == 11
    assert edges[-1] == 3.0
    assert edges[3] == 0.9
    assert bin_edges(-90, 90, 15).tolist() == list(range(-90, 91, 15))


@pytest.mark.parametrize(("start", "stop", "step"), [(0, 1, 0), (1, 1, 0.5), (0, 1, -1)])
def test_bin_edges_reject_empty_ranges(start, stop, step):
    with pytest.raises(ValueError, match="positive step"):
        bin_edges(start, stop, step)


def test_binned_frequency_includes_the_lowest_edge_and_closes_bins_on_the_right():
    values = pd.Series([0.0, 0.3, 0.31, 0.6, 0.9, 1.5], name="depth")
    table = binned_frequency(values, bin_edges(0, 0.9, 0.3))
    assert table.index.tolist() == ["0 to 0.3", "0.3 to 0.6", "0.6 to 0.9"]
    assert table["count"].tolist() == [2, 2, 1]  # 1.5 is outside the edges
    assert table["lower"].tolist() == [0.0, 0.3, 0.6]
    assert table["percent"].sum() == pytest.approx(100)


def test_binned_frequency_keeps_empty_bins():
    table = binned_frequency(pd.Series([1.0, 1.0], name="x"), [0, 1, 2, 3])
    assert table["count"].tolist() == [2, 0, 0]


def test_summary_statistics_match_numpy():
    rng = np.random.default_rng(0)
    frame = pd.DataFrame({"a": rng.normal(size=101), "b": rng.uniform(size=101)})
    frame.loc[5, "b"] = np.nan
    summary = summary_statistics(frame, ["a", "b"])
    a = frame["a"].to_numpy()
    assert summary.loc["a", "n"] == 101
    assert summary.loc["b", "n"] == 100
    assert summary.loc["a", "mean"] == pytest.approx(a.mean())
    assert summary.loc["a", "std"] == pytest.approx(a.std(ddof=1))
    assert summary.loc["a", "median"] == pytest.approx(np.median(a))
    assert summary.loc["a", "q1"] == pytest.approx(np.quantile(a, 0.25))
