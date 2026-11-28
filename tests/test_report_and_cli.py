from __future__ import annotations

import json

import pytest

from mars_crater_analysis import __version__
from mars_crater_analysis.cli import main
from mars_crater_analysis.report import (
    FIGURE_NAMES,
    format_p,
    render_summary,
    results_document,
    run_study,
    write_outputs,
)
from mars_crater_analysis.study import StudySpec


@pytest.fixture
def results(catalogue):
    return run_study(catalogue)


def test_run_study_uses_the_selected_sample(results, catalogue):
    assert results.correlation.n == len(results.sample)
    assert results.anova.groups["n"].sum() == len(results.sample)
    assert results.chi_square.observed.to_numpy().sum() == len(results.sample)
    assert results.profile["craters"] == len(catalogue)
    assert results.deep_share.index.tolist() == list(results.anova.groups.index)


def test_synthetic_structure_is_recovered(results):
    assert results.correlation.pearson_r > 0.5
    groups = results.anova.groups["mean"]
    assert groups["45°S–0°"] > groups["90°S–45°S"]
    assert groups["0°–45°N"] > groups["45°N–90°N"]


def test_run_study_refuses_a_sample_that_is_too_small(catalogue):
    with pytest.raises(ValueError, match="widen it"):
        run_study(catalogue, StudySpec(min_layers=50))


@pytest.mark.parametrize(
    ("p", "text"),
    [(0.5, "p = 0.500"), (0.0312, "p = 0.031"), (0.0004, "p < 0.001"), (0.0, "p < 0.001")],
)
def test_p_values_are_formatted_for_text(p, text):
    assert format_p(p) == text


def test_format_p_handles_a_missing_value():
    assert format_p(float("nan")) == "p = n/a"


def test_summary_reports_every_analysis(results):
    summary = render_summary(results)
    for heading in (
        "## Findings",
        "## Sample",
        "## Correlation of diameter and depth",
        "## Depth by latitude band (one-way ANOVA)",
        "## Deep craters by latitude band",
        "## Diameter-depth relationship within each band",
        "## Catalogue",
    ):
        assert heading in summary
    assert "0.000 |" not in summary  # tiny p-values are written as < 0.001
    assert __version__ in summary


def test_results_document_is_plain_json(results):
    document = json.loads(json.dumps(results_document(results)))
    assert document["version"] == __version__
    assert document["spec"]["band_edges"] == [-90.0, -45.0, 0.0, 45.0, 90.0]
    assert document["correlation"]["n"] == len(results.sample)
    assert len(document["anova"]["pairwise"]) == 6


def test_write_outputs_writes_tables_summary_and_figures(results, catalogue, tmp_path):
    written = write_outputs(results, catalogue, tmp_path, excel=True)
    names = {path.name for path in written}
    assert {"results.json", "summary.md", "tables.xlsx", *FIGURE_NAMES} <= names
    assert (tmp_path / "tables" / "anova-tukey.csv").read_text().startswith("group_a,group_b")
    for name in FIGURE_NAMES:
        assert (tmp_path / "figures" / name).read_bytes().startswith(b"\x89PNG")


def test_write_outputs_can_skip_figures(results, catalogue, tmp_path):
    write_outputs(results, catalogue, tmp_path, make_figures=False)
    assert not (tmp_path / "figures").exists()
    assert (tmp_path / "summary.md").is_file()


def test_cli_profile(catalogue_path, capsys):
    assert main(["profile", "--data", str(catalogue_path)]) == 0
    output = capsys.readouterr().out
    assert "craters" in output
    assert "Sample selection" in output


def test_cli_run_writes_outputs(catalogue_path, tmp_path, capsys):
    output = tmp_path / "out"
    code = main(
        [
            *("run", "--data", str(catalogue_path), "--output", str(output), "--no-figures"),
            *("--bands", "-90", "-30", "30", "90", "--deep-threshold", "0.8"),
        ]
    )
    assert code == 0
    assert "Wrote" in capsys.readouterr().out
    document = json.loads((output / "results.json").read_text())
    assert document["spec"]["band_edges"] == [-90.0, -30.0, 30.0, 90.0]
    assert document["spec"]["deep_threshold_km"] == 0.8


def test_cli_reports_errors_without_a_traceback(tmp_path, capsys):
    assert main(["profile", "--data", str(tmp_path / "missing.csv")]) == 2
    assert "error: Catalogue file not found" in capsys.readouterr().err
    assert main(["run", "--data", str(tmp_path / "missing.csv"), "--alpha", "2"]) == 2


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_published_catalogue_reference_results(real_catalogue):
    """The numbers quoted in the README and docs/results.md."""
    results = run_study(real_catalogue)
    fit, anova, chi, mod = (
        results.correlation,
        results.anova,
        results.chi_square,
        results.moderation,
    )
    assert fit.n == 18_065
    assert fit.pearson_r == pytest.approx(0.7146, abs=5e-5)
    assert fit.slope == pytest.approx(0.04443, abs=5e-6)
    assert anova.f_statistic == pytest.approx(1685.67, abs=0.01)
    assert anova.eta_squared == pytest.approx(0.2187, abs=5e-5)
    assert chi.chi2 == pytest.approx(357.61, abs=0.01)
    assert chi.cramers_v == pytest.approx(0.1407, abs=5e-5)
    assert int(chi.pairwise["significant"].sum()) == 5
    assert mod.slopes_f == pytest.approx(49.26, abs=0.01)
    assert mod.by_group["pearson_r"].round(2).tolist() == [0.86, 0.78, 0.68, 0.84]
