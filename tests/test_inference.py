"""Every test statistic is checked against an independent implementation (statsmodels or a
textbook formula), and every test is checked to detect an effect that is there and to stay
quiet about one that is not."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from mars_crater_analysis.inference import (
    chi_square_test,
    correlation,
    moderation,
    one_way_anova,
)

sm = pytest.importorskip("statsmodels.api")
smf = pytest.importorskip("statsmodels.formula.api")
from statsmodels.stats.multicomp import pairwise_tukeyhsd  # noqa: E402
from statsmodels.stats.oneway import anova_oneway  # noqa: E402

GROUPS = ["south", "middle", "north"]


def groups_frame(means, sds, sizes, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    parts = [
        pd.DataFrame({"group": name, "value": rng.normal(mean, sd, size)})
        for name, mean, sd, size in zip(GROUPS, means, sds, sizes, strict=True)
    ]
    frame = pd.concat(parts, ignore_index=True)
    frame["group"] = pd.Categorical(frame["group"], categories=GROUPS, ordered=True)
    return frame


def lines_frame(slopes, n=400, noise=0.5, seed=1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    parts = []
    for name, slope in zip(GROUPS, slopes, strict=True):
        x = rng.uniform(0, 10, n)
        parts.append(
            pd.DataFrame({"group": name, "x": x, "y": 1 + slope * x + rng.normal(0, noise, n)})
        )
    frame = pd.concat(parts, ignore_index=True)
    frame["group"] = pd.Categorical(frame["group"], categories=GROUPS, ordered=True)
    return frame


# ---------------------------------------------------------------------------------- ANOVA


def test_anova_matches_statsmodels():
    frame = groups_frame([1.0, 1.4, 1.1], [1.0, 1.0, 1.0], [80, 120, 100])
    result = one_way_anova(frame, "value", "group")

    model = smf.ols("value ~ C(group)", data=frame.astype({"group": str})).fit()
    table = sm.stats.anova_lm(model, typ=1)
    assert result.f_statistic == pytest.approx(table.loc["C(group)", "F"])
    assert result.p_value == pytest.approx(table.loc["C(group)", "PR(>F)"])
    assert (result.df_between, result.df_within) == (2, 297)
    ss_between = table.loc["C(group)", "sum_sq"]
    assert result.eta_squared == pytest.approx(ss_between / table["sum_sq"].sum())


def test_anova_group_table_keeps_the_factor_order():
    frame = groups_frame([1.0, 2.0, 3.0], [1.0, 1.0, 1.0], [30, 40, 50])
    result = one_way_anova(frame, "value", "group")
    assert result.groups.index.tolist() == GROUPS
    assert result.groups["n"].tolist() == [30, 40, 50]


def test_tukey_matches_statsmodels():
    frame = groups_frame([1.0, 1.5, 1.1], [1.0, 1.0, 1.0], [60, 70, 80], seed=3)
    result = one_way_anova(frame, "value", "group")
    reference = pairwise_tukeyhsd(frame["value"], frame["group"].astype(str), alpha=0.05)
    expected = pd.DataFrame(
        reference.summary().data[1:], columns=reference.summary().data[0]
    ).set_index(["group1", "group2"])

    for row in result.pairwise.itertuples():
        key = (row.group_a, row.group_b)
        if key not in expected.index:
            key = (row.group_b, row.group_a)
            sign = -1
        else:
            sign = 1
        assert row.mean_difference == pytest.approx(sign * expected.loc[key, "meandiff"], abs=1e-4)
        assert row.p_adjusted == pytest.approx(expected.loc[key, "p-adj"], abs=1e-3)


def test_tukey_differences_are_second_group_minus_first():
    frame = groups_frame([0.0, 5.0, 10.0], [0.1, 0.1, 0.1], [20, 20, 20])
    pairs = one_way_anova(frame, "value", "group").pairwise.set_index(["group_a", "group_b"])
    assert pairs.loc[("south", "north"), "mean_difference"] == pytest.approx(10, abs=0.1)
    assert pairs.loc[("south", "north"), "ci_low"] < 10 < pairs.loc[("south", "north"), "ci_high"]


def test_welch_anova_matches_statsmodels():
    frame = groups_frame([1.0, 1.3, 1.0], [0.5, 2.0, 1.0], [50, 90, 70], seed=5)
    result = one_way_anova(frame, "value", "group")
    samples = [frame.loc[frame["group"] == name, "value"] for name in GROUPS]
    reference = anova_oneway(samples, use_var="unequal")
    assert result.welch_statistic == pytest.approx(reference.statistic)
    assert result.welch_p == pytest.approx(reference.pvalue)
    assert result.welch_df_within == pytest.approx(reference.df[1])


def test_anova_robustness_checks_match_scipy():
    frame = groups_frame([1.0, 1.3, 1.0], [0.5, 2.0, 1.0], [50, 90, 70], seed=5)
    result = one_way_anova(frame, "value", "group")
    samples = [frame.loc[frame["group"] == name, "value"] for name in GROUPS]
    assert result.levene_p == pytest.approx(stats.levene(*samples, center="median").pvalue)
    assert result.kruskal_p == pytest.approx(stats.kruskal(*samples).pvalue)


def test_anova_finds_a_real_difference_and_ignores_noise():
    real = one_way_anova(groups_frame([0, 0, 1], [1, 1, 1], [200, 200, 200]), "value", "group")
    assert real.p_value < 1e-6
    assert real.pairwise.set_index(["group_a", "group_b"]).loc[("south", "north"), "significant"]

    rejections = sum(
        one_way_anova(groups_frame([0, 0, 0], [1, 1, 1], [50, 50, 50], seed=s), "value", "group")
        .pairwise["significant"]
        .any()
        for s in range(60)
    )
    # Tukey holds the family-wise error rate at 5% (3 of 60 expected); allow for chance.
    assert rejections <= 7


def test_anova_needs_two_groups_with_two_values_each():
    frame = groups_frame([0, 0, 0], [1, 1, 1], [10, 10, 10])
    with pytest.raises(ValueError, match="at least two groups"):
        one_way_anova(frame[frame["group"] == "south"], "value", "group")
    with pytest.raises(ValueError, match="two observations"):
        one_way_anova(frame.drop(index=range(1, 10)), "value", "group")


# ----------------------------------------------------------------------------- Chi-square


def contingency_frame(table: dict[str, tuple[int, int]]) -> pd.DataFrame:
    rows = []
    for group, (shallow, deep) in table.items():
        rows += [{"group": group, "class": "shallow"}] * shallow
        rows += [{"group": group, "class": "deep"}] * deep
    return pd.DataFrame(rows)


def test_chi_square_matches_the_textbook_formula():
    frame = contingency_frame({"a": (90, 10), "b": (70, 30), "c": (80, 20)})
    result = chi_square_test(frame, "class", "group")

    observed = np.array([[10, 30, 20], [90, 70, 80]])
    expected = observed.sum(axis=1, keepdims=True) * observed.sum(axis=0) / observed.sum()
    chi2 = ((observed - expected) ** 2 / expected).sum()
    assert result.chi2 == pytest.approx(chi2)
    assert result.dof == 2
    assert result.p_value == pytest.approx(stats.chi2.sf(chi2, 2))
    assert result.cramers_v == pytest.approx(np.sqrt(chi2 / (300 * 1)))
    assert result.min_expected == pytest.approx(expected.min())
    assert result.column_percent.loc["deep", "b"] == pytest.approx(30)


def test_chi_square_post_hoc_is_bonferroni_adjusted():
    frame = contingency_frame({"a": (90, 10), "b": (70, 30), "c": (88, 12)})
    result = chi_square_test(frame, "class", "group")
    pairs = result.pairwise.set_index(["group_a", "group_b"])
    assert result.comparisons == 3

    raw = stats.chi2_contingency([[90, 10], [70, 30]], correction=False).pvalue
    assert pairs.loc[("a", "b"), "p_value"] == pytest.approx(raw)
    assert pairs.loc[("a", "b"), "p_adjusted"] == pytest.approx(min(1, 3 * raw))
    assert pairs.loc[("a", "b"), "significant"]
    assert not pairs.loc[("a", "c"), "significant"]


def test_chi_square_pair_with_one_outcome_level_cannot_differ():
    frame = contingency_frame({"a": (50, 0), "b": (50, 0), "c": (20, 30)})
    pairs = chi_square_test(frame, "class", "group").pairwise.set_index(["group_a", "group_b"])
    assert pairs.loc[("a", "b"), "chi2"] == 0
    assert pairs.loc[("a", "b"), "p_value"] == 1


def test_chi_square_needs_two_levels_of_each_variable():
    frame = contingency_frame({"a": (50, 0), "b": (60, 0)})
    with pytest.raises(ValueError, match="two levels"):
        chi_square_test(frame, "class", "group")


# ---------------------------------------------------------------------------- Correlation


def test_correlation_matches_numpy_and_the_fisher_interval():
    rng = np.random.default_rng(2)
    x = rng.normal(size=500)
    frame = pd.DataFrame({"x": x, "y": 0.6 * x + rng.normal(size=500)})
    result = correlation(frame, "x", "y")

    r = np.corrcoef(frame["x"], frame["y"])[0, 1]
    half = stats.norm.ppf(0.975) / np.sqrt(500 - 3)
    assert result.pearson_r == pytest.approx(r)
    assert result.ci_low == pytest.approx(np.tanh(np.arctanh(r) - half), abs=1e-6)
    assert result.ci_high == pytest.approx(np.tanh(np.arctanh(r) + half), abs=1e-6)
    assert result.r_squared == pytest.approx(r**2)

    slope, intercept = np.polyfit(frame["x"], frame["y"], 1)
    assert result.slope == pytest.approx(slope)
    assert result.intercept == pytest.approx(intercept)
    fit = smf.ols("y ~ x", data=frame).fit()
    assert result.residual_std == pytest.approx(np.sqrt(fit.scale))
    assert result.slope_stderr == pytest.approx(fit.bse["x"])


def test_correlation_drops_missing_values_and_rejects_constants():
    frame = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0, np.nan], "y": [2.0, 4.1, 5.9, 8.2, 1.0]})
    assert correlation(frame, "x", "y").n == 4
    with pytest.raises(ValueError, match="must both vary"):
        correlation(frame.assign(y=1.0), "x", "y")
    with pytest.raises(ValueError, match="at least 4"):
        correlation(frame.iloc[:3], "x", "y")


# ----------------------------------------------------------------------------- Moderation


def test_equal_slopes_test_matches_the_nested_model_comparison():
    frame = lines_frame([0.3, 0.35, 0.5])
    result = moderation(frame, "x", "y", "group")

    data = frame.astype({"group": str})
    common = smf.ols("y ~ x + C(group)", data=data).fit()
    separate = smf.ols("y ~ x * C(group)", data=data).fit()
    comparison = sm.stats.anova_lm(common, separate)
    assert result.slopes_f == pytest.approx(comparison["F"].iloc[1])
    assert result.slopes_p == pytest.approx(comparison["Pr(>F)"].iloc[1])
    assert result.slopes_df_within == int(separate.df_resid)


def test_equal_correlations_test_matches_the_textbook_formula():
    frame = lines_frame([0.3, 0.6, 0.9], noise=1.5)
    result = moderation(frame, "x", "y", "group")
    z = np.arctanh(result.by_group["pearson_r"].to_numpy())
    w = result.by_group["n"].to_numpy() - 3
    expected = (w * (z - (w * z).sum() / w.sum()) ** 2).sum()
    assert result.correlations_chi2 == pytest.approx(expected)
    assert result.correlations_dof == 2


def test_moderation_detects_different_slopes_and_ignores_equal_ones():
    assert moderation(lines_frame([0.2, 0.5, 0.8]), "x", "y", "group").slopes_p < 1e-6
    same = [moderation(lines_frame([0.5, 0.5, 0.5], seed=s), "x", "y", "group") for s in range(40)]
    assert sum(result.slopes_p < 0.05 for result in same) <= 5


def test_moderation_reports_one_row_per_group():
    result = moderation(lines_frame([0.2, 0.5, 0.8]), "x", "y", "group")
    assert result.by_group.index.tolist() == GROUPS
    assert result.by_group.loc["north", "slope"] == pytest.approx(0.8, abs=0.02)
    assert result.overall.n == 1200


def test_moderation_needs_two_groups():
    frame = lines_frame([0.2, 0.5, 0.8])
    with pytest.raises(ValueError, match="at least two groups"):
        moderation(frame[frame["group"] == "south"], "x", "y", "group")
