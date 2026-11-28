# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[semantic versioning](https://semver.org/).

## [2.0.0] - 2026-11-28

The seven assignment scripts were rewritten as a tested Python package with a command-line
interface. The repository was renamed from `Mars-Craters-Data-Mining` to `mars-crater-analysis`.

### Fixed

- **The chi-square test compared nothing.** In `DAT_Assignment_2.py` the region function
  returned no value for every latitude below 1°, and its `< -45` branch could never be reached.
  Every crater left in the test fell into one region, so there were no groups to compare. Every
  crater now gets one of four latitude bands, and a test pins down the southern bands.
- **Post hoc chi-square tests were not adjusted.** The pairwise comparisons were judged at 0.05
  each; they are now Bonferroni-adjusted for the number of pairs.
- **Each script studied a different sample.** The visualisation scripts kept craters without
  ejecta layers (76,512 craters), the analysis scripts did not (18,065), and the ANOVA used
  three latitude regions while the moderation analysis used four. One `StudySpec` now defines
  the sample and the bands for every analysis.
- **Demonstration recodes changed the data.** `DMV_Assignment_3.py` replaced 4 layers with
  missing values, missing values with 10, and 2 layers with missing values, then kept analysing
  the recoded column. The column is no longer modified.
- **Two scripts no longer ran.** `DMV_Assignment_2.py` and `DMV_Assignment_3.py` called
  `pandas.ExcelWriter.save()`, which pandas 2.0 removed. The ANOVA box plot was saved to a file
  named `output_DAT_assignment_1,png`.
- **The file's byte-order mark and blank placeholders.** The loader reads the file as
  `utf-8-sig` and turns the single-space blanks into missing values.

### Added

- Package `mars_crater_analysis` with modules for loading and validating the catalogue
  (`catalogue`), defining the sample (`study`), frequency tables (`descriptive`), hypothesis
  tests (`inference`), figures (`figures`) and reports (`report`).
- Command-line interface: `mars-crater-analysis profile` and `mars-crater-analysis run`, with
  every sample rule as an option. Results are written as CSV tables, a JSON document, a Markdown
  summary, PNG figures and, optionally, one Excel workbook.
- Effect sizes for the correlation (r²), the omnibus ANOVA (η²) and the chi-square test
  (Cramér's V), and robustness checks: Levene's test, Welch's ANOVA, the Kruskal-Wallis test and
  Spearman's ρ.
- Confidence intervals for Pearson's r and for every Tukey difference.
- Formal moderation tests: an equal-slopes F test and an equal-correlations χ² test.
- Catalogue validation: columns, types, unique identifiers, coordinates on the planet, positive
  diameters.
- 85 tests (98% coverage). Every statistic is cross-checked against `statsmodels` or the
  textbook formula, and the published results are pinned.
- Reference results in `docs/reference/`, regenerated with `make reference`. CI checks that the
  reference tables match a fresh run.
- Documentation: `docs/data.md`, `docs/methodology.md`, this changelog and an MIT licence for
  the code.
- GitHub Actions: lint, tests on Python 3.11 and 3.13, and a full run on the published data.

### Removed

- `dataset_env/`, a Windows virtual environment that had been committed by mistake (about 5,750
  files including a 34.5 MB OpenBLAS DLL), and the PyCharm `.idea/` folder.
- Generated outputs that were committed (PNG figures and Excel workbooks) and a stray copy of a
  workbook named `7628B520`. The package now generates them.

### Changed

- The dataset moved from `dataset/` to `data/raw/`, and the report to
  `docs/report/mars-craters-msc-report-2021.pdf`.

## [1.0.0] - 2021-12-26

The coursework as submitted: seven Python scripts for the *Data Management and Visualization*
and *Data Analysis Tools* courses, written for the Data Mining course of the MSc in Informatics
at the University of Tirana. Preserved as tag `v1.0.0`.

[2.0.0]: https://github.com/xhiti/mars-crater-analysis/compare/v1.0.0...v2.0.0
[1.0.0]: https://github.com/xhiti/mars-crater-analysis/releases/tag/v1.0.0
