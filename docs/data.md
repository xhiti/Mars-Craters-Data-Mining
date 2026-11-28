# Data

## Source

`data/raw/marscrater_pds.csv` is the ten-column extract of the global Mars crater database built
by Stuart Robbins for his PhD thesis at the University of Colorado (2011) and published in
Robbins & Hynek (2012). Wesleyan University distributes this extract for the *Data Analysis and
Interpretation* specialisation on Coursera, which is where this project's copy comes from. The
full database has many more columns (rim and floor elevations, ellipse fits, degradation state)
and is available from the authors.

The file is kept in the repository unchanged so that every result can be reproduced from a fresh
clone. The MIT licence in this repository covers the code only; the data belongs to its authors.

## Columns

| Column in the file | Name in the code | Unit | Meaning |
| --- | --- | --- | --- |
| `CRATER_ID` | `crater_id` | | `QQ-NNNNNN`: Mars Chart quadrangle (01 to 30), then the crater's rank by size within it |
| `CRATER_NAME` | `name` | | Official name, for the 987 craters that have one |
| `LATITUDE_CIRCLE_IMAGE` | `latitude` | degrees north | Centre of the circle fitted to the rim |
| `LONGITUDE_CIRCLE_IMAGE` | `longitude` | degrees east | Centre of the circle fitted to the rim, −180 to 180 |
| `DIAM_CIRCLE_IMAGE` | `diameter_km` | km | Diameter of the circle fitted to the rim |
| `DEPTH_RIMFLOOR_TOPOG` | `depth_km` | km | Mean rim elevation minus mean floor elevation |
| `MORPHOLOGY_EJECTA_1` | `ejecta_1` | | Ejecta morphology class, such as `SLERS` (single-layer ejecta, rampart, sinuous) |
| `MORPHOLOGY_EJECTA_2` | `ejecta_2` | | Texture of the ejecta layers, such as `HuBL` |
| `MORPHOLOGY_EJECTA_3` | `ejecta_3` | | Rare descriptors such as `Pin-Cushion` or `Butterfly` |
| `NUMBER_LAYERS` | `layers` | count | Most ejecta layers that could be identified in any direction, 0 to 5 |

## What is in the file

Counted by `mars-crater-analysis profile` and checked by `tests/test_catalogue.py`:

| | Craters |
| --- | ---: |
| Rows (one per crater) | 384,343 |
| Diameter range | 1 to 1,164.22 km (median 1.53 km) |
| Depth measured (depth > 0) | 76,804 |
| Depth recorded as 0 | 307,529 |
| Depth negative | 10 |
| At least one ejecta layer | 19,731 |
| Ejecta morphology class recorded | 44,625 |

| Ejecta layers | Craters | Share |
| ---: | ---: | ---: |
| 0 | 364,612 | 94.87% |
| 1 | 15,467 | 4.02% |
| 2 | 3,435 | 0.89% |
| 3 | 739 | 0.19% |
| 4 | 85 | 0.02% |
| 5 | 5 | < 0.01% |

## Quirks the loader handles

- **Byte-order mark.** The file starts with a UTF-8 byte-order mark. Read naively, the first
  column is called `﻿CRATER_ID`. The loader reads the file as `utf-8-sig`.
- **Blanks are a single space.** Empty text fields hold `" "`, not an empty string, so pandas
  does not see them as missing. The loader strips text and turns empty strings into missing
  values.
- **A depth of 0 means "not measured".** Depths were measured for craters of about 3 km and
  wider: 84% of those have one, against 3% of the smaller craters. Treating the 307,529 zeros as
  real depths would drag every average towards zero, so the study excludes them.
- **Negative depths.** Ten craters have a floor above their rim (the deepest is −0.42 km). They
  are left in the file and fall outside the study sample, which requires a positive depth.
- **Validation.** Before any statistic is computed the loader checks that every expected column
  is present, numbers parse, identifiers are unique and well-formed, coordinates are on the
  planet, diameters are positive and layer counts are not negative. Every failed check is
  reported at once.

## References

- Robbins, S. J., & Hynek, B. M. (2012). A new global database of Mars impact craters ≥1 km:
  1. Database creation, properties, and parameters. *Journal of Geophysical Research: Planets*,
  117(E5). <https://doi.org/10.1029/2011JE003966>
- Robbins, S. J., & Hynek, B. M. (2012). A new global database of Mars impact craters ≥1 km:
  2. Global crater properties and regional variations of the simple-to-complex transition
  diameter. *Journal of Geophysical Research: Planets*.
- Robbins, S. J. (2011). *Planetary Surface Properties, Cratering Physics, and the Volcanic
  History of Mars from a New Global Martian Crater Database*. PhD thesis, University of
  Colorado Boulder.
- Wesleyan University. *Mars Crater Codebook*, Data Analysis and Interpretation specialisation,
  Coursera.
