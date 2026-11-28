"""Hypothesis tests, each reported with an effect size.

With tens of thousands of craters nearly every difference is statistically significant, so a
p-value alone says little. Each function here returns the test statistic *and* a measure of how
large the effect is (eta squared, Cramér's V, r squared), plus the robustness checks that tell
whether the textbook test can be trusted on this data.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats


@dataclass(frozen=True)
class AnovaResult:
    """One-way analysis of variance of ``response`` across the levels of ``factor``."""

    response: str
    factor: str
    alpha: float
    groups: pd.DataFrame
    f_statistic: float
    df_between: int
    df_within: int
    p_value: float
    eta_squared: float
    levene_statistic: float
    levene_p: float
    welch_statistic: float
    welch_df_between: float
    welch_df_within: float
    welch_p: float
    kruskal_statistic: float
    kruskal_p: float
    pairwise: pd.DataFrame


@dataclass(frozen=True)
class ChiSquareResult:
    """Chi-square test of independence between ``outcome`` and ``factor``."""

    outcome: str
    factor: str
    alpha: float
    observed: pd.DataFrame
    column_percent: pd.DataFrame
    chi2: float
    dof: int
    p_value: float
    cramers_v: float
    min_expected: float
    comparisons: int
    pairwise: pd.DataFrame


@dataclass(frozen=True)
class CorrelationResult:
    """Linear association between ``x`` and ``y`` and the least-squares line ``y = a + b x``."""

    x: str
    y: str
    alpha: float
    n: int
    pearson_r: float
    pearson_p: float
    ci_low: float
    ci_high: float
    r_squared: float
    spearman_rho: float
    spearman_p: float
    slope: float
    intercept: float
    slope_stderr: float
    intercept_stderr: float
    residual_std: float


@dataclass(frozen=True)
class ModerationResult:
    """Whether the ``x``-``y`` relationship differs between the levels of ``moderator``."""

    x: str
    y: str
    moderator: str
    alpha: float
    overall: CorrelationResult
    by_group: pd.DataFrame
    slopes_f: float
    slopes_df_between: int
    slopes_df_within: int
    slopes_p: float
    correlations_chi2: float
    correlations_dof: int
    correlations_p: float


def _samples(frame: pd.DataFrame, response: str, factor: str) -> dict[str, np.ndarray]:
    """Split ``response`` by ``factor`` in the factor's own order, dropping empty levels."""
    data = frame[[response, factor]].dropna()
    grouped = data.groupby(factor, observed=True, sort=True)[response]
    return {str(level): values.to_numpy(dtype=float) for level, values in grouped}


def _welch_anova(samples: list[np.ndarray]) -> tuple[float, float, float, float]:
    """Welch's one-way ANOVA, which does not assume equal variances (Welch, 1951)."""
    k = len(samples)
    sizes = np.array([len(sample) for sample in samples], dtype=float)
    means = np.array([sample.mean() for sample in samples])
    variances = np.array([sample.var(ddof=1) for sample in samples])

    weights = sizes / variances
    total_weight = weights.sum()
    weighted_mean = (weights * means).sum() / total_weight
    lam = (((1 - weights / total_weight) ** 2) / (sizes - 1)).sum()

    numerator = (weights * (means - weighted_mean) ** 2).sum() / (k - 1)
    denominator = 1 + 2 * (k - 2) * lam / (k**2 - 1)
    statistic = numerator / denominator
    df_between = k - 1
    df_within = (k**2 - 1) / (3 * lam)
    p_value = stats.f.sf(statistic, df_between, df_within)
    return float(statistic), float(df_between), float(df_within), float(p_value)


def one_way_anova(
    frame: pd.DataFrame, response: str, factor: str, *, alpha: float = 0.05
) -> AnovaResult:
    """Compare the mean of ``response`` across groups, then find which pairs of groups differ.

    The omnibus F test is followed by Tukey's HSD, which keeps the family-wise error rate at
    ``alpha`` across all pairs. Levene's test (median-centred) checks the equal-variance
    assumption; Welch's ANOVA and the Kruskal-Wallis test show whether the conclusion survives
    without it and without normality.
    """
    samples = _samples(frame, response, factor)
    if len(samples) < 2:
        raise ValueError(f"ANOVA needs at least two groups of {factor!r}; found {len(samples)}")
    if min(len(values) for values in samples.values()) < 2:
        raise ValueError("ANOVA needs at least two observations in every group")

    labels = list(samples)
    arrays = list(samples.values())
    n = sum(len(values) for values in arrays)
    df_between, df_within = len(arrays) - 1, n - len(arrays)

    f_statistic, p_value = stats.f_oneway(*arrays)
    eta_squared = f_statistic * df_between / (f_statistic * df_between + df_within)
    levene = stats.levene(*arrays, center="median")
    welch = _welch_anova(arrays)
    kruskal = stats.kruskal(*arrays)

    groups = pd.DataFrame(
        {
            "n": [len(values) for values in arrays],
            "mean": [values.mean() for values in arrays],
            "std": [values.std(ddof=1) for values in arrays],
            "median": [np.median(values) for values in arrays],
        },
        index=pd.Index(labels, name=factor),
    )

    tukey = stats.tukey_hsd(*arrays)
    interval = tukey.confidence_interval(confidence_level=1 - alpha)
    rows = []
    for i, j in combinations(range(len(arrays)), 2):
        # scipy reports mean(i) - mean(j); the [j, i] entries give "second minus first".
        rows.append(
            {
                "group_a": labels[i],
                "group_b": labels[j],
                "mean_difference": float(tukey.statistic[j, i]),
                "ci_low": float(interval.low[j, i]),
                "ci_high": float(interval.high[j, i]),
                "p_adjusted": float(tukey.pvalue[j, i]),
                "significant": bool(tukey.pvalue[j, i] < alpha),
            }
        )

    return AnovaResult(
        response=response,
        factor=factor,
        alpha=alpha,
        groups=groups,
        f_statistic=float(f_statistic),
        df_between=df_between,
        df_within=df_within,
        p_value=float(p_value),
        eta_squared=float(eta_squared),
        levene_statistic=float(levene.statistic),
        levene_p=float(levene.pvalue),
        welch_statistic=welch[0],
        welch_df_between=welch[1],
        welch_df_within=welch[2],
        welch_p=welch[3],
        kruskal_statistic=float(kruskal.statistic),
        kruskal_p=float(kruskal.pvalue),
        pairwise=pd.DataFrame(rows),
    )


def _chi2(table: np.ndarray) -> tuple[float, float, int, float]:
    """Pearson chi-square on a contingency table, ignoring rows and columns that are all zero."""
    table = table[table.sum(axis=1) > 0][:, table.sum(axis=0) > 0]
    if min(table.shape) < 2:
        # Every observation falls in one row (or one column): the groups cannot differ.
        return 0.0, 1.0, 0, float("nan")
    result = stats.chi2_contingency(table, correction=False)
    return (
        float(result.statistic),
        float(result.pvalue),
        int(result.dof),
        float(result.expected_freq.min()),
    )


def chi_square_test(
    frame: pd.DataFrame, outcome: str, factor: str, *, alpha: float = 0.05
) -> ChiSquareResult:
    """Test whether the distribution of ``outcome`` is the same in every group of ``factor``.

    The omnibus test is followed by a chi-square test for every pair of groups. Those p-values
    are Bonferroni-adjusted (multiplied by the number of pairs), so ``significant`` holds the
    family-wise error rate at ``alpha``. No continuity correction is applied, for consistency
    between the omnibus and the pairwise tests.
    """
    data = frame[[outcome, factor]].dropna()
    observed = pd.crosstab(data[outcome], data[factor])
    observed = observed.loc[:, observed.sum(axis=0) > 0]
    observed.index = observed.index.astype(str)
    observed.columns = observed.columns.astype(str)
    if observed.shape[0] < 2 or observed.shape[1] < 2:
        raise ValueError(
            f"The chi-square test needs at least two levels of {outcome!r} and of {factor!r}"
        )

    chi2, p_value, dof, min_expected = _chi2(observed.to_numpy())
    n = int(observed.to_numpy().sum())
    cramers_v = float(np.sqrt(chi2 / (n * (min(observed.shape) - 1))))

    pairs = list(combinations(observed.columns, 2))
    rows = []
    for group_a, group_b in pairs:
        pair_chi2, pair_p, _, _ = _chi2(observed[[group_a, group_b]].to_numpy())
        adjusted = min(1.0, pair_p * len(pairs))
        rows.append(
            {
                "group_a": group_a,
                "group_b": group_b,
                "chi2": pair_chi2,
                "p_value": pair_p,
                "p_adjusted": adjusted,
                "significant": bool(adjusted < alpha),
            }
        )

    return ChiSquareResult(
        outcome=outcome,
        factor=factor,
        alpha=alpha,
        observed=observed,
        column_percent=100 * observed / observed.sum(axis=0),
        chi2=chi2,
        dof=dof,
        p_value=p_value,
        cramers_v=cramers_v,
        min_expected=min_expected,
        comparisons=len(pairs),
        pairwise=pd.DataFrame(rows),
    )


def correlation(frame: pd.DataFrame, x: str, y: str, *, alpha: float = 0.05) -> CorrelationResult:
    """Pearson and Spearman correlation of ``x`` and ``y``, with the least-squares line.

    The confidence interval for Pearson's r uses the Fisher z-transformation. Spearman's rho is
    reported alongside because it does not assume the relationship is a straight line.
    """
    data = frame[[x, y]].dropna()
    n = len(data)
    if n < 4:
        raise ValueError("A correlation with a confidence interval needs at least 4 observations")
    x_values = data[x].to_numpy(dtype=float)
    y_values = data[y].to_numpy(dtype=float)
    if np.ptp(x_values) == 0 or np.ptp(y_values) == 0:
        raise ValueError(f"{x!r} and {y!r} must both vary to be correlated")

    pearson = stats.pearsonr(x_values, y_values)
    interval = pearson.confidence_interval(confidence_level=1 - alpha)
    spearman = stats.spearmanr(x_values, y_values)
    line = stats.linregress(x_values, y_values)
    residuals = y_values - (line.intercept + line.slope * x_values)

    return CorrelationResult(
        x=x,
        y=y,
        alpha=alpha,
        n=n,
        pearson_r=float(pearson.statistic),
        pearson_p=float(pearson.pvalue),
        ci_low=float(interval.low),
        ci_high=float(interval.high),
        r_squared=float(pearson.statistic**2),
        spearman_rho=float(spearman.statistic),
        spearman_p=float(spearman.pvalue),
        slope=float(line.slope),
        intercept=float(line.intercept),
        slope_stderr=float(line.stderr),
        intercept_stderr=float(line.intercept_stderr),
        residual_std=float(np.sqrt((residuals**2).sum() / (n - 2))),
    )


def moderation(
    frame: pd.DataFrame, x: str, y: str, moderator: str, *, alpha: float = 0.05
) -> ModerationResult:
    """Test whether the relationship between ``x`` and ``y`` depends on ``moderator``.

    Two questions are answered. *Do the regression slopes differ?* An F test compares a model
    with one common slope and a separate intercept per group against a model with a separate
    line per group (the interaction test of an analysis of covariance). *Do the correlations
    differ?* A chi-square test on the Fisher-transformed correlations checks whether the
    relationship is equally tight in every group.
    """
    data = frame[[x, y, moderator]].dropna()
    overall = correlation(data, x, y, alpha=alpha)

    rows = []
    sxx_total = sxy_total = syy_total = sse_separate = 0.0
    for level, group in data.groupby(moderator, observed=True, sort=True):
        fit = correlation(group, x, y, alpha=alpha)
        rows.append(
            {
                moderator: str(level),
                "n": fit.n,
                "pearson_r": fit.pearson_r,
                "ci_low": fit.ci_low,
                "ci_high": fit.ci_high,
                "slope": fit.slope,
                "slope_stderr": fit.slope_stderr,
                "intercept": fit.intercept,
            }
        )
        x_values = group[x].to_numpy(dtype=float)
        y_values = group[y].to_numpy(dtype=float)
        sxx = ((x_values - x_values.mean()) ** 2).sum()
        sxy = ((x_values - x_values.mean()) * (y_values - y_values.mean())).sum()
        syy = ((y_values - y_values.mean()) ** 2).sum()
        sxx_total += sxx
        sxy_total += sxy
        syy_total += syy
        sse_separate += syy - sxy**2 / sxx

    by_group = pd.DataFrame(rows).set_index(moderator)
    k = len(by_group)
    if k < 2:
        raise ValueError(f"Moderation needs at least two groups of {moderator!r}; found {k}")

    # Homogeneity of slopes: common slope (k + 1 parameters) against separate lines (2k).
    sse_common = syy_total - sxy_total**2 / sxx_total
    df_between, df_within = k - 1, overall.n - 2 * k
    slopes_f = ((sse_common - sse_separate) / df_between) / (sse_separate / df_within)
    slopes_p = stats.f.sf(slopes_f, df_between, df_within)

    # Equality of correlations: weighted spread of the Fisher z values.
    z = np.arctanh(by_group["pearson_r"].to_numpy())
    weights = by_group["n"].to_numpy() - 3
    correlations_chi2 = (weights * (z - (weights * z).sum() / weights.sum()) ** 2).sum()
    correlations_p = stats.chi2.sf(correlations_chi2, k - 1)

    return ModerationResult(
        x=x,
        y=y,
        moderator=moderator,
        alpha=alpha,
        overall=overall,
        by_group=by_group,
        slopes_f=float(slopes_f),
        slopes_df_between=df_between,
        slopes_df_within=df_within,
        slopes_p=float(slopes_p),
        correlations_chi2=float(correlations_chi2),
        correlations_dof=k - 1,
        correlations_p=float(correlations_p),
    )
