# Methodology

## Research questions

1. Is a crater's depth related to its diameter?
2. Does crater depth differ with latitude?
3. Does latitude change the relationship between diameter and depth?

Depth is the response variable, diameter the explanatory variable and latitude band the
moderator. These are the questions of the 2021 coursework; the rewrite answers them with one
consistent sample and reports effect sizes and robustness checks alongside every test.

## Sample

The defaults in `StudySpec` reproduce the study population of the coursework. Rules are applied
in order, and `mars-crater-analysis profile` prints how many craters each one removes:

| Rule | Craters left | Why |
| --- | ---: | --- |
| All craters in the catalogue | 384,343 | |
| At least 1 ejecta layer | 19,731 | The coursework studied layered-ejecta craters |
| Depth measured (depth > 0) | 18,067 | A depth of 0 means "not measured" (see [data.md](data.md)) |
| Depth ≤ 3 km | 18,065 | Removes two outliers: Curie (3.03 km deep) and 18-000022 (4.01 km) |
| Diameter ≤ 100 km | 18,065 | Removes nothing here: Curie (111 km), the only wider layered crater, is already out |

Every rule is a command-line option (`--min-layers`, `--max-depth`, `--max-diameter`), so the
effect of a choice can be checked by running the study again without it.

**Latitude bands.** Four bands of 45°: 90°S–45°S, 45°S–0°, 0°–45°N and 45°N–90°N. A latitude
on an edge belongs to the band north of it (bands are `[lower, upper)`), and the northernmost
band includes the pole. Eleven craters in the whole catalogue lie exactly on an edge. Other
edges can be passed with `--bands`, for example `--bands -90 -30 30 90`.

**Depth classes.** For the chi-square test a crater is *deep* if its depth is more than 1 km
(`--deep-threshold`).

## Analyses

All tests use α = 0.05 (`--alpha`). With 18,065 craters, almost any difference is statistically
significant, so each test also reports an effect size, and the text interprets the effect size,
not the p-value.

### Descriptive statistics

Frequency tables (count, percent, cumulative percent) for the number of layers and the three
morphology columns over the whole catalogue, and binned frequency tables of depth (0.3 km bins),
diameter (5 km bins) and latitude (15° bins) over the sample. Bins are closed on the right; the
first bin also includes its lower edge.

### Correlation and regression (question 1)

- **Pearson's r** with a 95% confidence interval from the Fisher z-transformation, and r² as
  the share of variance in depth explained by diameter.
- **Spearman's ρ**, which does not assume the relationship is a straight line.
- **Least-squares line** `depth = a + b × diameter` with standard errors and the residual
  standard deviation.

### One-way ANOVA (question 2)

- **F test** of equal mean depth in all bands, with **η²** (between-band sum of squares over
  total sum of squares).
- **Tukey's HSD** for every pair of bands. It holds the family-wise error rate at α and gives
  simultaneous confidence intervals for the differences.
- **Assumption checks.** Levene's test (median-centred, also known as Brown-Forsythe) checks the
  equal-variance assumption. Welch's ANOVA drops that assumption and the Kruskal-Wallis test
  drops normality. When all three agree, the conclusion does not depend on the assumptions.

### Chi-square test of independence (question 2, categorical)

- **Pearson's χ²** on the 2 × 4 table of depth class by band, without continuity correction,
  with **Cramér's V** as the effect size and the smallest expected count as the validity check
  (it should be at least 5; here it is 226).
- **Post hoc tests** for every pair of bands, each a 2 × 2 χ² test. The p-values are
  **Bonferroni-adjusted**: multiplied by the number of pairs (six) and capped at 1. A pair is
  called significant only if its adjusted p-value is below α.

### Moderation (question 3)

The diameter-depth correlation and regression line are computed separately in each band, then
two tests ask whether the bands differ:

- **Equal slopes.** An F test compares a model with one common slope and a separate intercept
  per band (k + 1 parameters) against a model with a separate line per band (2k parameters).
  This is the interaction test of an analysis of covariance, `depth ~ diameter * band` against
  `depth ~ diameter + band`.
- **Equal correlations.** The correlations are Fisher-transformed (z = artanh r) and compared
  with Q = Σ (nᵢ − 3)(zᵢ − z̄)², where z̄ is the weighted mean. Q follows a χ² distribution with
  k − 1 degrees of freedom when the correlations are equal.

## How the numbers are verified

Every statistic is checked against an independent implementation in `tests/test_inference.py`:

| Statistic | Checked against |
| --- | --- |
| ANOVA F, p, η² | `statsmodels` OLS with `anova_lm` |
| Tukey HSD differences and p-values | `statsmodels.stats.multicomp.pairwise_tukeyhsd` |
| Welch's ANOVA | `statsmodels.stats.oneway.anova_oneway(use_var="unequal")` |
| χ², p, Cramér's V, expected counts | the textbook formulas |
| Bonferroni adjustment | the unadjusted SciPy p-value times the number of pairs |
| Pearson's r and its interval | `numpy.corrcoef` and the Fisher formula |
| Regression line and residual SD | `numpy.polyfit` and `statsmodels` OLS |
| Equal-slopes F test | nested `statsmodels` OLS models compared with `anova_lm` |
| Equal-correlations test | the textbook formula |

The tests also check that each method finds an effect that was built into simulated data and
stays quiet when there is none: on 60 simulated datasets with no differences, Tukey's HSD
raised a false alarm in 3 (5%), as it should. `tests/test_report_and_cli.py` pins the published
results to the values quoted in the README.

To confirm the tests have teeth, each of these defects was injected into the code one at a time,
and each made the suite fail: a latitude on a band edge assigned to the southern band; post hoc
p-values left unadjusted; Tukey differences with the wrong sign; the wrong degrees of freedom in
the equal-slopes test; craters with an unmeasured depth kept in the sample; and Yates' continuity
correction switched on.

## Limitations

- **The sample is a subset.** Only craters with layered ejecta (5% of the catalogue) are
  studied, and only those with a measured depth. The results describe layered-ejecta craters
  1 to 82 km wide, not Martian craters in general.
- **Craters are not independent.** Neighbouring craters share terrain, age and measurement
  conditions. The tests treat every crater as an independent observation, so their p-values
  overstate the certainty. The effect sizes are the more trustworthy part of the results.
- **A straight line is a simplification.** Depth-diameter relationships are usually described
  by power laws, and simple and complex craters follow different ones. The linear fit and
  Pearson's r summarise the trend; Spearman's ρ (0.67) shows the monotonic association does not
  depend on that choice.
- **Bands are coarse.** Four 45° bands mix very different terrains. They answer "does latitude
  matter?", not "where exactly does it change?".
- **Association, not cause.** The study measures how depth varies with latitude; it does not
  test why.
