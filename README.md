# mars-crater-analysis

[![CI](https://github.com/xhiti/mars-crater-analysis/actions/workflows/ci.yml/badge.svg)](https://github.com/xhiti/mars-crater-analysis/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-3776AB)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Are wider craters on Mars deeper, and does it depend on where they are? **mars-crater-analysis**
answers that with the Robbins & Hynek (2012) catalogue of 384,343 Martian craters. It validates
the data, selects the study sample with explicit rules, runs the tests (correlation, ANOVA,
chi-square, moderation) with effect sizes and robustness checks, and writes every number to a
table and every finding to a short report.

> **Background.** This started in 2021 as coursework for the Data Mining course of an MSc in
> Informatics at the University of Tirana, built on Wesleyan University's *Data Management and
> Visualization* and *Data Analysis Tools* courses on Coursera. The assignment write-ups were
> posted at [xhitii.tumblr.com](https://xhitii.tumblr.com/). In 2026 the seven assignment
> scripts were rewritten as a tested package. The 2021 version is preserved as tag
> [`v1.0.0`](https://github.com/xhiti/mars-crater-analysis/tree/v1.0.0), its
> [report](docs/report/mars-craters-msc-report-2021.pdf) is in `docs/report`, and
> [`CHANGELOG.md`](CHANGELOG.md) lists what changed and why, including a chi-square test that
> had nothing to compare.

![Depth against diameter for 18,065 craters, with the least-squares line](docs/reference/figures/depth-vs-diameter.png)

## Results

The study sample is the 18,065 craters with layered ejecta and a measured depth (see
[Sample](#sample)). Full output: [`docs/reference/summary.md`](docs/reference/summary.md).

| Question | Test | Result | Effect size |
| --- | --- | --- | --- |
| Are wider craters deeper? | Pearson correlation | r = 0.71 (95% CI 0.71 to 0.72), p < 0.001 | r² = 0.51 |
| Does mean depth differ by latitude? | One-way ANOVA, Tukey HSD | F(3, 18061) = 1,685.7, p < 0.001; all 6 pairs of bands differ | η² = 0.22 |
| Are deep craters (> 1 km) spread evenly? | χ² test, Bonferroni post hoc | χ²(3) = 357.6, p < 0.001; 5 of 6 pairs differ | Cramér's V = 0.14 |
| Does latitude change the diameter-depth relationship? | Equal-slopes F test, equal-correlations test | F(3, 18057) = 49.3 and χ²(3) = 494.5, both p < 0.001 | r = 0.68 to 0.86 by band |

![Mean depth and share of deep craters in each latitude band](docs/reference/figures/latitude-bands.png)

In plain terms:

- **Wider craters are deeper.** Diameter accounts for half of the variation in depth. Each extra
  kilometre of diameter adds about 44 m of depth on average.
- **Craters near the poles are shallow.** Between 45°S and 45°N the mean depth is 0.59 to
  0.65 km; poleward of 45° it is 0.18 to 0.28 km. Latitude band alone accounts for 22% of the
  variation in depth. Welch's ANOVA and the Kruskal-Wallis test agree, so the conclusion does
  not rest on the equal-variance or normality assumptions.
- **This is not just because polar craters are smaller.** Comparing craters of the same size,
  the fitted lines give a 10 km crater a depth of 0.32 km at 45°N–90°N and 0.38 km at
  90°S–45°S, against 0.64 km at 0°–45°N and 0.71 km at 45°S–0°.
- **Deep craters are rare everywhere, rarest at the poles.** 13.6% of craters in 45°S–0° are
  deeper than 1 km, against 2.6% in 45°N–90°N. The two polar bands do not differ
  significantly from each other (Bonferroni-adjusted p = 0.43).
- **The relationship holds in every band, with different strength.** Depth tracks diameter most
  closely near the poles (r = 0.84 and 0.86) and least closely in 0°–45°N (r = 0.68).

![Depth against diameter in each latitude band](docs/reference/figures/moderation-by-band.png)

**Read these results with their limits in mind.** They describe layered-ejecta craters 1 to
82 km wide, not all craters. Neighbouring craters are not independent observations, so the
p-values overstate the certainty; the effect sizes are the more reliable part. The study measures
an association with latitude and does not test its cause. Robbins & Hynek's companion paper
reports that the transition from simple to complex crater shapes depends on terrain, notably at
high latitudes. More in
[`docs/methodology.md`](docs/methodology.md#limitations).

## Quick start

Requires Python 3.11 or later.

```bash
git clone https://github.com/xhiti/mars-crater-analysis.git
cd mars-crater-analysis
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

mars-crater-analysis profile        # validate the catalogue, show how the sample is selected
mars-crater-analysis run --excel    # run every analysis, write the results to reports/
```

`run` takes about five seconds and writes:

```text
reports/
├── summary.md        findings, test statistics and tables in one readable report
├── results.json      every number, for use in other tools
├── tables/           15 CSV tables (frequencies, ANOVA, Tukey, chi-square, moderation, ...)
├── tables.xlsx       the same tables in one workbook (with --excel)
└── figures/          5 PNG figures
```

Every sample rule except the positive-depth rule (a depth of 0 means "not measured") is an
option, so its effect can be checked by changing it:

| Option | Default | Meaning |
| --- | --- | --- |
| `--data PATH` | `data/raw/marscrater_pds.csv` | The catalogue file |
| `--min-layers N` | 1 | Minimum number of ejecta layers |
| `--max-depth KM` | 3 | Deepest crater included |
| `--max-diameter KM` | 100 | Widest crater included |
| `--deep-threshold KM` | 1 | Depth above which a crater counts as deep |
| `--bands DEG ...` | `-90 -45 0 45 90` | Latitude band edges |
| `--alpha P` | 0.05 | Significance level |
| `--output DIR` | `reports` | Where results are written (`run` only) |

The same analysis from Python:

```python
from mars_crater_analysis.catalogue import load_catalogue
from mars_crater_analysis.report import run_study
from mars_crater_analysis.study import StudySpec

catalogue = load_catalogue("data/raw/marscrater_pds.csv")
results = run_study(catalogue, StudySpec(band_edges=(-90, -30, 30, 90)))
print(results.anova.groups)
print(results.moderation.by_group)
```

## Sample

| Rule, applied in order | Craters left |
| --- | ---: |
| All craters in the catalogue | 384,343 |
| At least 1 ejecta layer | 19,731 |
| Depth measured (depth > 0) | 18,067 |
| Depth ≤ 3 km | 18,065 |
| Diameter ≤ 100 km | 18,065 |

A depth of 0 in the catalogue means the depth was not measured, which is the case for 97% of
craters under 3 km wide; [`docs/data.md`](docs/data.md) explains this and the file's other
quirks.

![Where the craters are: the whole catalogue and the study sample](docs/reference/figures/crater-maps.png)

## How it works

| Step | Module | What it does |
| --- | --- | --- |
| Load | `catalogue` | Reads the CSV (byte-order mark, single-space blanks), validates every column, profiles what is usable |
| Select | `study` | `StudySpec` holds the sample rules, latitude bands, depth classes and α; one object defines a run |
| Describe | `descriptive` | Frequency tables with running totals, binned tables, five-number summaries |
| Test | `inference` | Correlation and regression; ANOVA with Tukey, Levene, Welch and Kruskal-Wallis; χ² with Bonferroni post hoc tests; moderation |
| Report | `report`, `figures` | Runs the study and writes CSV, JSON, Markdown, PNG and Excel |
| Interface | `cli` | `mars-crater-analysis profile` and `run` |

The methods, and how each statistic is checked against an independent implementation, are
described in [`docs/methodology.md`](docs/methodology.md).

## Project layout

```text
mars-crater-analysis/
├── src/mars_crater_analysis/    the package
├── scripts/                     compare_tables.py, the CI check of the reference tables
├── tests/                       85 tests: unit, cross-checks against statsmodels, published results
├── data/raw/                    marscrater_pds.csv, unchanged
├── docs/
│   ├── data.md                  source, columns, quirks, references
│   ├── methodology.md           sample, tests, verification, limitations
│   ├── reference/               the committed output of a full run (checked in CI)
│   └── report/                  the 2021 coursework report (PDF)
├── .github/workflows/ci.yml     lint, tests on Python 3.11 and 3.13, full run
├── pyproject.toml
├── Makefile
└── CHANGELOG.md
```

## Development

```bash
make install     # editable install with the development tools
make lint        # ruff check and format check
make test        # pytest with coverage
make reference   # regenerate docs/reference/ after changing the analysis
```

The tests check every statistic against `statsmodels` or the textbook formula, check that each
test detects an effect built into simulated data and ignores noise, and pin the published
results. Each of six deliberately injected defects (a band edge assigned to the wrong band,
unadjusted post hoc p-values, a sign error in Tukey's differences, wrong degrees of freedom,
unmeasured depths kept in the sample, a continuity correction) makes the suite fail. CI also
runs the full analysis and fails if the committed reference tables are out of date.

## Data and citation

The catalogue is the work of Stuart Robbins and Brian Hynek; please cite it if you use it:

> Robbins, S. J., & Hynek, B. M. (2012). A new global database of Mars impact craters ≥1 km:
> 1. Database creation, properties, and parameters. *Journal of Geophysical Research: Planets*,
> 117(E5). https://doi.org/10.1029/2011JE003966

The copy in `data/raw/` is the extract Wesleyan University distributes for its Coursera courses.

## License

The code is released under the [MIT License](LICENSE). The data belongs to its authors.
