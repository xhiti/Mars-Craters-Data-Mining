"""Run the whole study and write its tables, figures and summary."""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, fields, is_dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from mars_crater_analysis import __version__, figures
from mars_crater_analysis.catalogue import profile_catalogue
from mars_crater_analysis.descriptive import (
    bin_edges,
    binned_frequency,
    frequency_table,
    summary_statistics,
)
from mars_crater_analysis.inference import (
    AnovaResult,
    ChiSquareResult,
    CorrelationResult,
    ModerationResult,
    chi_square_test,
    correlation,
    moderation,
    one_way_anova,
)
from mars_crater_analysis.study import StudySpec, select_sample, selection_steps

FIGURE_NAMES = (
    "crater-maps.png",
    "depth-vs-diameter.png",
    "latitude-bands.png",
    "moderation-by-band.png",
    "distributions.png",
)


@dataclass(frozen=True)
class StudyResults:
    """Everything one run of the study produces, before anything is written to disk."""

    spec: StudySpec
    profile: dict[str, Any]
    selection: pd.DataFrame
    sample: pd.DataFrame
    summary: pd.DataFrame
    frequencies: dict[str, pd.DataFrame]
    correlation: CorrelationResult
    anova: AnovaResult
    chi_square: ChiSquareResult
    moderation: ModerationResult
    deep_share: pd.Series


def run_study(catalogue: pd.DataFrame, spec: StudySpec | None = None) -> StudyResults:
    """Select the sample and run every analysis on it."""
    spec = spec or StudySpec()
    sample = select_sample(catalogue, spec)
    if len(sample) < 10:
        raise ValueError(
            f"Only {len(sample)} craters meet the sample definition; widen it to run the study."
        )

    frequencies = {
        "layers": frequency_table(catalogue["layers"]),
        "ejecta-1": frequency_table(catalogue["ejecta_1"], top=15),
        "ejecta-2": frequency_table(catalogue["ejecta_2"], top=15),
        "ejecta-3": frequency_table(catalogue["ejecta_3"], top=15),
        "sample-depth-bins": binned_frequency(
            sample["depth_km"], bin_edges(0, spec.max_depth_km, 0.3)
        ),
        "sample-diameter-bins": binned_frequency(
            sample["diameter_km"], bin_edges(0, spec.max_diameter_km, 5)
        ),
        "sample-latitude-bins": binned_frequency(sample["latitude"], bin_edges(-90, 90, 15)),
    }

    deep = spec.depth_classes[1]
    deep_share = (
        (sample["depth_class"] == deep)
        .groupby(sample["latitude_band"], observed=True)
        .mean()
        .rename("deep_share")
    )

    return StudyResults(
        spec=spec,
        profile=profile_catalogue(catalogue),
        selection=selection_steps(catalogue, spec),
        sample=sample,
        summary=summary_statistics(sample, ["diameter_km", "depth_km", "latitude", "longitude"]),
        frequencies=frequencies,
        correlation=correlation(sample, "diameter_km", "depth_km", alpha=spec.alpha),
        anova=one_way_anova(sample, "depth_km", "latitude_band", alpha=spec.alpha),
        chi_square=chi_square_test(sample, "depth_class", "latitude_band", alpha=spec.alpha),
        moderation=moderation(sample, "diameter_km", "depth_km", "latitude_band", alpha=spec.alpha),
        deep_share=deep_share,
    )


# --------------------------------------------------------------------------------------------
# Formatting


def format_p(p: float) -> str:
    """Write a p-value the way it is reported in text: ``p = 0.032`` or ``p < 0.001``."""
    if math.isnan(p):
        return "p = n/a"
    if p < 0.001:
        return "p < 0.001"
    return f"p = {p:.3f}"


def _with_formatted_p(frame: pd.DataFrame) -> pd.DataFrame:
    """Replace p-value columns by text, so a tiny p-value is shown as ``< 0.001``, not ``0.000``."""
    table = frame.copy()
    for column in table.columns:
        if str(column).startswith("p"):
            table[column] = [
                format_p(value).removeprefix("p = ").removeprefix("p ") for value in table[column]
            ]
    return table


def _markdown_table(frame: pd.DataFrame, *, index: bool = True, digits: int = 3) -> str:
    table = frame.reset_index() if index else frame.copy()
    header = [str(column) for column in table.columns]
    numeric = [pd.api.types.is_numeric_dtype(table[column]) for column in table.columns]

    def cell(value: Any) -> str:
        if isinstance(value, bool):
            return "yes" if value else "no"
        if isinstance(value, int):
            return f"{value:,}"
        if isinstance(value, float):
            if value.is_integer() and abs(value) >= 1000:
                return f"{int(value):,}"
            return f"{value:,.{digits}f}"
        return str(value)

    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---:" if is_number else "---" for is_number in numeric) + " |",
    ]
    for row in table.itertuples(index=False):
        lines.append("| " + " | ".join(cell(value) for value in row) + " |")
    return "\n".join(lines)


def _interpretation(results: StudyResults) -> list[str]:
    fit, anova, chi, mod = (
        results.correlation,
        results.anova,
        results.chi_square,
        results.moderation,
    )
    groups = anova.groups
    deepest, shallowest = groups["mean"].idxmax(), groups["mean"].idxmin()
    ratio = groups.loc[deepest, "mean"] / groups.loc[shallowest, "mean"]
    tight, loose = mod.by_group["pearson_r"].idxmax(), mod.by_group["pearson_r"].idxmin()
    significant_pairs = int(chi.pairwise["significant"].sum())
    return [
        f"- **Diameter and depth** are strongly and positively correlated: r = {fit.pearson_r:.2f}"
        f" (95% CI {fit.ci_low:.2f} to {fit.ci_high:.2f}), {format_p(fit.pearson_p)}. Diameter"
        f" accounts for {100 * fit.r_squared:.0f}% of the variance in depth; each extra"
        f" kilometre of diameter adds about {1000 * fit.slope:.0f} m of depth on average.",
        f"- **Depth differs between latitude bands**: F({anova.df_between}, {anova.df_within}) ="
        f" {anova.f_statistic:,.1f}, {format_p(anova.p_value)}, η² = {anova.eta_squared:.2f}."
        f" Craters in {deepest} are on average {ratio:.1f} times as deep as craters in"
        f" {shallowest}. Variances are unequal (Levene {format_p(anova.levene_p)}), but Welch's"
        f" ANOVA ({format_p(anova.welch_p)}) and the Kruskal-Wallis test"
        f" ({format_p(anova.kruskal_p)}) agree.",
        f"- **Deep craters are not spread evenly**: χ²({chi.dof}) = {chi.chi2:,.1f},"
        f" {format_p(chi.p_value)}, Cramér's V = {chi.cramers_v:.2f} (a small effect)."
        f" {significant_pairs} of {chi.comparisons} pairs of bands differ after the Bonferroni"
        f" adjustment.",
        f"- **Latitude moderates the diameter-depth relationship**: the slopes differ between bands"
        f" (F({mod.slopes_df_between}, {mod.slopes_df_within}) = {mod.slopes_f:,.1f},"
        f" {format_p(mod.slopes_p)}) and so do the correlations (χ²({mod.correlations_dof}) ="
        f" {mod.correlations_chi2:,.1f}, {format_p(mod.correlations_p)}). The relationship is"
        f" tightest in {tight} (r = {mod.by_group.loc[tight, 'pearson_r']:.2f}) and loosest in"
        f" {loose} (r = {mod.by_group.loc[loose, 'pearson_r']:.2f}).",
    ]


def render_summary(results: StudyResults) -> str:
    """The run's findings as a Markdown document."""
    spec, fit, anova, chi, mod = (
        results.spec,
        results.correlation,
        results.anova,
        results.chi_square,
        results.moderation,
    )
    profile = results.profile

    anova_pairs = _with_formatted_p(anova.pairwise.rename(columns={"p_adjusted": "p (Tukey)"}))
    chi_pairs = _with_formatted_p(
        chi.pairwise.rename(columns={"p_value": "p", "p_adjusted": "p (Bonferroni)"})
    )
    shares = chi.column_percent.T.join(chi.observed.sum(axis=0).rename("n"))

    sections = [
        "# Mars crater analysis: results",
        "",
        f"Generated by `mars-crater-analysis` {__version__} from"
        f" {profile['craters']:,} craters in the Robbins & Hynek (2012) catalogue."
        f" Significance level α = {spec.alpha:g}.",
        "",
        "## Findings",
        "",
        *_interpretation(results),
        "",
        "## Sample",
        "",
        "Inclusion rules are applied in order:",
        "",
        _markdown_table(results.selection, digits=0),
        "",
        _markdown_table(results.summary),
        "",
        "## Correlation of diameter and depth",
        "",
        f"- n = {fit.n:,}",
        f"- Pearson r = {fit.pearson_r:.4f} (95% CI {fit.ci_low:.4f} to {fit.ci_high:.4f}),"
        f" {format_p(fit.pearson_p)}; r² = {fit.r_squared:.4f}",
        f"- Spearman ρ = {fit.spearman_rho:.4f}, {format_p(fit.spearman_p)}",
        f"- Least-squares line: depth = {fit.intercept:.4f} (± {fit.intercept_stderr:.4f})"
        f" + {fit.slope:.5f} (± {fit.slope_stderr:.5f}) × diameter;"
        f" residual standard deviation {fit.residual_std:.3f} km",
        "",
        "## Depth by latitude band (one-way ANOVA)",
        "",
        _markdown_table(anova.groups),
        "",
        f"- F({anova.df_between}, {anova.df_within}) = {anova.f_statistic:.2f},"
        f" {format_p(anova.p_value)}, η² = {anova.eta_squared:.4f}",
        f"- Levene (median-centred) W = {anova.levene_statistic:.2f}, {format_p(anova.levene_p)}",
        f"- Welch F({anova.welch_df_between:.0f}, {anova.welch_df_within:.1f}) ="
        f" {anova.welch_statistic:.2f}, {format_p(anova.welch_p)}",
        f"- Kruskal-Wallis H = {anova.kruskal_statistic:.2f}, {format_p(anova.kruskal_p)}",
        "",
        f"Tukey HSD, mean difference = second band minus first, {100 * (1 - spec.alpha):g}%"
        " family-wise confidence intervals:",
        "",
        _markdown_table(anova_pairs, index=False),
        "",
        f"## Deep craters by latitude band (chi-square, deep = deeper than"
        f" {spec.deep_threshold_km:g} km)",
        "",
        "Column percentages:",
        "",
        _markdown_table(shares, digits=1),
        "",
        f"- χ²({chi.dof}) = {chi.chi2:.2f}, {format_p(chi.p_value)},"
        f" Cramér's V = {chi.cramers_v:.4f}; smallest expected count {chi.min_expected:.1f}",
        "",
        f"Pairwise tests, Bonferroni-adjusted for {chi.comparisons} comparisons:",
        "",
        _markdown_table(chi_pairs, index=False),
        "",
        "## Diameter-depth relationship within each band (moderation)",
        "",
        _markdown_table(mod.by_group, digits=4),
        "",
        f"- Equal slopes: F({mod.slopes_df_between}, {mod.slopes_df_within}) ="
        f" {mod.slopes_f:.2f}, {format_p(mod.slopes_p)}",
        f"- Equal correlations: χ²({mod.correlations_dof}) = {mod.correlations_chi2:.2f},"
        f" {format_p(mod.correlations_p)}",
        "",
        "## Catalogue",
        "",
        f"- {profile['craters']:,} craters in {profile['quadrangles']} quadrangles;"
        f" {profile['named_craters']:,} have a name",
        f"- Depth measured for {profile['depth']['measured']:,} craters"
        f" ({100 * profile['depth']['measured_share_from_3_km']:.0f}% of those 3 km or wider,"
        f" {100 * profile['depth']['measured_share_below_3_km']:.0f}% of the smaller ones);"
        f" {profile['depth']['not_measured']:,} have depth 0, {profile['depth']['negative']}"
        " have a negative depth",
        f"- {profile['with_layered_ejecta']:,} craters have layered ejecta;"
        f" {profile['with_ejecta_class']:,} have an ejecta morphology class",
        "",
        "Number of ejecta layers:",
        "",
        _markdown_table(results.frequencies["layers"], digits=2),
        "",
    ]
    return "\n".join(sections)


def _to_jsonable(value: Any) -> Any:
    if isinstance(value, pd.DataFrame):
        return json.loads(value.reset_index().to_json(orient="records", double_precision=15))
    if isinstance(value, pd.Series):
        return {str(key): _to_jsonable(item) for key, item in value.items()}
    if is_dataclass(value) and not isinstance(value, type):
        return {field.name: _to_jsonable(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, dict):
        return {str(key): _to_jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_to_jsonable(item) for item in value]
    if hasattr(value, "item"):
        return value.item()
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def results_document(results: StudyResults) -> dict[str, Any]:
    """The run's numbers in a JSON-friendly structure."""
    return {
        "version": __version__,
        "spec": asdict(results.spec),
        "profile": results.profile,
        "selection": _to_jsonable(results.selection),
        "summary": _to_jsonable(results.summary),
        "correlation": _to_jsonable(results.correlation),
        "anova": _to_jsonable(results.anova),
        "chi_square": _to_jsonable(results.chi_square),
        "moderation": _to_jsonable(results.moderation),
        "deep_share": _to_jsonable(results.deep_share),
    }


def _tables(results: StudyResults) -> dict[str, pd.DataFrame]:
    tables = {
        "selection": results.selection,
        "sample-summary": results.summary,
        "anova-groups": results.anova.groups,
        "anova-tukey": results.anova.pairwise.set_index(["group_a", "group_b"]),
        "chi-square-observed": results.chi_square.observed,
        "chi-square-column-percent": results.chi_square.column_percent,
        "chi-square-pairwise": results.chi_square.pairwise.set_index(["group_a", "group_b"]),
        "moderation-by-band": results.moderation.by_group,
    }
    tables.update({f"frequency-{name}": table for name, table in results.frequencies.items()})
    return tables


def write_outputs(
    results: StudyResults,
    catalogue: pd.DataFrame,
    output: str | Path,
    *,
    make_figures: bool = True,
    excel: bool = False,
) -> list[Path]:
    """Write tables (CSV), numbers (JSON), the summary (Markdown) and figures (PNG)."""
    output = Path(output)
    (output / "tables").mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    tables = _tables(results)
    for name, table in tables.items():
        path = output / "tables" / f"{name}.csv"
        table.to_csv(path, float_format="%.6g")
        written.append(path)

    path = output / "results.json"
    path.write_text(
        json.dumps(results_document(results), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    written.append(path)

    path = output / "summary.md"
    path.write_text(render_summary(results), encoding="utf-8")
    written.append(path)

    if excel:
        written.append(_write_workbook(tables, output / "tables.xlsx"))

    if make_figures:
        written.extend(_write_figures(results, catalogue, output / "figures"))
    return written


def _write_workbook(tables: dict[str, pd.DataFrame], path: Path) -> Path:
    try:
        import openpyxl  # noqa: F401
    except ImportError as error:  # pragma: no cover - depends on the environment
        raise RuntimeError(
            "Writing Excel needs openpyxl: pip install 'mars-crater-analysis[excel]'"
        ) from error
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, table in tables.items():
            table.to_excel(writer, sheet_name=name[:31])
    return path


def _write_figures(results: StudyResults, catalogue: pd.DataFrame, folder: Path) -> list[Path]:
    keys = ("maps", "scatter", "bands", "moderation", "histograms")
    names = dict(zip(keys, FIGURE_NAMES, strict=True))
    return [
        figures.crater_maps(catalogue, results.sample, results.spec, folder / names["maps"]),
        figures.depth_vs_diameter(results.sample, results.correlation, folder / names["scatter"]),
        figures.latitude_bands(
            results.anova, results.deep_share, results.spec, folder / names["bands"]
        ),
        figures.moderation_panels(
            results.sample, results.moderation.by_group, folder / names["moderation"]
        ),
        figures.distributions(
            results.frequencies["sample-diameter-bins"],
            results.frequencies["sample-depth-bins"],
            folder / names["histograms"],
        ),
    ]
