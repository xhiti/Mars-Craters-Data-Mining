"""Command-line interface: ``mars-crater-analysis profile`` and ``mars-crater-analysis run``."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from mars_crater_analysis import __version__
from mars_crater_analysis.catalogue import DEFAULT_PATH, CatalogueError, load_catalogue
from mars_crater_analysis.study import StudySpec, selection_steps


def _add_data_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_PATH,
        help=f"path to marscrater_pds.csv (default: {DEFAULT_PATH})",
    )


def _add_spec_arguments(parser: argparse.ArgumentParser) -> None:
    defaults = StudySpec()
    group = parser.add_argument_group("sample definition")
    group.add_argument(
        "--min-layers",
        type=int,
        default=defaults.min_layers,
        help="minimum number of ejecta layers (default: %(default)s)",
    )
    group.add_argument(
        "--max-diameter",
        type=float,
        default=defaults.max_diameter_km,
        metavar="KM",
        help="largest crater diameter included (default: %(default)s)",
    )
    group.add_argument(
        "--max-depth",
        type=float,
        default=defaults.max_depth_km,
        metavar="KM",
        help="largest crater depth included (default: %(default)s)",
    )
    group.add_argument(
        "--deep-threshold",
        type=float,
        default=defaults.deep_threshold_km,
        metavar="KM",
        help="depth above which a crater counts as deep (default: %(default)s)",
    )
    group.add_argument(
        "--bands",
        type=float,
        nargs="+",
        default=list(defaults.band_edges),
        metavar="DEG",
        help="latitude band edges from -90 to 90 (default: %(default)s)",
    )
    group.add_argument(
        "--alpha",
        type=float,
        default=defaults.alpha,
        help="significance level (default: %(default)s)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mars-crater-analysis",
        description="Statistical analysis of the Robbins & Hynek (2012) Mars crater catalogue.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    profile = commands.add_parser("profile", help="validate the catalogue and describe it")
    _add_data_argument(profile)
    _add_spec_arguments(profile)

    run = commands.add_parser("run", help="run every analysis and write the results")
    _add_data_argument(run)
    _add_spec_arguments(run)
    run.add_argument(
        "--output",
        type=Path,
        default=Path("reports"),
        help="folder for tables, figures and the summary (default: %(default)s)",
    )
    run.add_argument("--no-figures", action="store_true", help="skip the PNG figures")
    run.add_argument(
        "--excel", action="store_true", help="also write every table to one Excel workbook"
    )
    return parser


def _spec_from(arguments: argparse.Namespace) -> StudySpec:
    return StudySpec(
        min_layers=arguments.min_layers,
        max_diameter_km=arguments.max_diameter,
        max_depth_km=arguments.max_depth,
        deep_threshold_km=arguments.deep_threshold,
        band_edges=tuple(arguments.bands),
        alpha=arguments.alpha,
    )


def _profile(arguments: argparse.Namespace) -> int:
    from mars_crater_analysis.catalogue import profile_catalogue

    catalogue = load_catalogue(arguments.data)
    spec = _spec_from(arguments)
    profile = profile_catalogue(catalogue)
    depth = profile["depth"]

    print(f"Catalogue: {arguments.data}")
    print(f"  craters            {profile['craters']:>9,}")
    print(f"  named              {profile['named_craters']:>9,}")
    print(f"  quadrangles        {profile['quadrangles']:>9}")
    print(f"  depth measured     {depth['measured']:>9,}")
    print(f"  depth not measured {depth['not_measured']:>9,}")
    print(f"  negative depth     {depth['negative']:>9,}")
    print(f"  layered ejecta     {profile['with_layered_ejecta']:>9,}")
    print(
        "  diameter (km)      "
        f"{profile['diameter_km']['min']:g} to {profile['diameter_km']['max']:g},"
        f" median {profile['diameter_km']['median']:g}"
    )
    print()
    print("Sample selection:")
    for step, row in selection_steps(catalogue, spec).iterrows():
        print(f"  {step:<34} {row['craters']:>9,}   (-{row['excluded']:,})")
    return 0


def _run(arguments: argparse.Namespace) -> int:
    from mars_crater_analysis.report import format_p, run_study, write_outputs

    catalogue = load_catalogue(arguments.data)
    results = run_study(catalogue, _spec_from(arguments))
    written = write_outputs(
        results,
        catalogue,
        arguments.output,
        make_figures=not arguments.no_figures,
        excel=arguments.excel,
    )

    fit, anova, chi = results.correlation, results.anova, results.chi_square
    print(f"Sample: {len(results.sample):,} of {len(catalogue):,} craters")
    print(f"  diameter vs depth   r = {fit.pearson_r:.3f}, {format_p(fit.pearson_p)}")
    print(
        f"  depth by band       F = {anova.f_statistic:,.1f}, {format_p(anova.p_value)},"
        f" eta^2 = {anova.eta_squared:.3f}"
    )
    print(
        f"  deep share by band  chi2 = {chi.chi2:,.1f}, {format_p(chi.p_value)},"
        f" V = {chi.cramers_v:.3f}"
    )
    print(f"Wrote {len(written)} files to {arguments.output}/ (start with summary.md)")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    handlers = {"profile": _profile, "run": _run}
    try:
        return handlers[arguments.command](arguments)
    except (CatalogueError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
