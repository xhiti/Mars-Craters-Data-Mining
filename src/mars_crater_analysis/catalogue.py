"""Load, validate and profile the crater catalogue.

The file is the ten-column extract of the Robbins & Hynek (2012) global Mars crater database that
Wesleyan University distributes as ``marscrater_pds.csv``. This module gives the columns short
names, turns the single-space placeholders into real missing values, and checks that the file is
what the analysis expects before any statistic is computed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

DEFAULT_PATH = Path("data/raw/marscrater_pds.csv")

#: Column name in the file -> column name used throughout the package.
COLUMNS = {
    "CRATER_ID": "crater_id",
    "CRATER_NAME": "name",
    "LATITUDE_CIRCLE_IMAGE": "latitude",
    "LONGITUDE_CIRCLE_IMAGE": "longitude",
    "DIAM_CIRCLE_IMAGE": "diameter_km",
    "DEPTH_RIMFLOOR_TOPOG": "depth_km",
    "MORPHOLOGY_EJECTA_1": "ejecta_1",
    "MORPHOLOGY_EJECTA_2": "ejecta_2",
    "MORPHOLOGY_EJECTA_3": "ejecta_3",
    "NUMBER_LAYERS": "layers",
}

TEXT_COLUMNS = ("crater_id", "name", "ejecta_1", "ejecta_2", "ejecta_3")
FLOAT_COLUMNS = ("latitude", "longitude", "diameter_km", "depth_km")

_ID_PATTERN = r"\d{2}-\d{6}"


class CatalogueError(ValueError):
    """The catalogue file is missing, malformed or fails a validity check."""


def load_catalogue(path: str | Path = DEFAULT_PATH) -> pd.DataFrame:
    """Read the catalogue and return one tidy row per crater.

    Blank text fields (a single space in the file) become missing values. A depth of ``0`` is kept
    as it is: it means *not measured*, and :func:`mars_crater_analysis.study.select_sample` is
    where such craters are left out.
    """
    path = Path(path)
    if not path.is_file():
        raise CatalogueError(f"Catalogue file not found: {path}")

    try:
        # utf-8-sig: the published file starts with a byte-order mark.
        raw = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as error:
        raise CatalogueError(f"Could not read {path} as CSV: {error}") from error

    missing = [column for column in COLUMNS if column not in raw.columns]
    if missing:
        raise CatalogueError(f"{path} is missing column(s): {', '.join(missing)}")

    catalogue = raw[list(COLUMNS)].rename(columns=COLUMNS)
    for column in TEXT_COLUMNS:
        text = catalogue[column].str.strip()
        catalogue[column] = text.mask(text == "")
    try:
        for column in FLOAT_COLUMNS:
            catalogue[column] = pd.to_numeric(catalogue[column].str.strip()).astype("float64")
        catalogue["layers"] = pd.to_numeric(catalogue["layers"].str.strip()).astype("int64")
    except ValueError as error:
        message = f"{path} has a non-numeric value in a numeric column: {error}"
        raise CatalogueError(message) from error

    validate_catalogue(catalogue)
    return catalogue


def validate_catalogue(catalogue: pd.DataFrame) -> None:
    """Raise :class:`CatalogueError` listing every check the catalogue fails."""
    problems: list[str] = []

    if catalogue.empty:
        raise CatalogueError("The catalogue has no rows.")

    numeric = [*FLOAT_COLUMNS, "layers"]
    for column in ("crater_id", *numeric):
        missing = int(catalogue[column].isna().sum())
        if missing:
            problems.append(f"{missing} row(s) have no {column}")

    ids = catalogue["crater_id"].dropna()
    duplicated = int(ids.duplicated().sum())
    if duplicated:
        problems.append(f"{duplicated} duplicated crater_id value(s)")
    malformed = int((~ids.str.fullmatch(_ID_PATTERN)).sum())
    if malformed:
        problems.append(f"{malformed} crater_id value(s) are not of the form QQ-NNNNNN")

    checks = {
        "latitude outside [-90, 90]": ~catalogue["latitude"].between(-90, 90),
        "longitude outside [-180, 180]": ~catalogue["longitude"].between(-180, 180),
        "diameter that is not positive": ~(catalogue["diameter_km"] > 0),
        "negative number of layers": catalogue["layers"] < 0,
    }
    for description, failed in checks.items():
        count = int((failed & catalogue[failed.name].notna()).sum())
        if count:
            problems.append(f"{count} row(s) with {description}")

    if problems:
        raise CatalogueError("Catalogue failed validation: " + "; ".join(problems) + ".")


def profile_catalogue(catalogue: pd.DataFrame) -> dict[str, Any]:
    """Count what is in the catalogue and how much of it is usable.

    The numbers answer the questions a reader should ask before trusting any statistic: how many
    craters have a depth at all, how many have layered ejecta, what the size range is.
    """
    depth = catalogue["depth_km"]
    diameter = catalogue["diameter_km"]
    return {
        "craters": len(catalogue),
        "named_craters": int(catalogue["name"].notna().sum()),
        "quadrangles": int(catalogue["crater_id"].str[:2].nunique()),
        "latitude_range": [float(catalogue["latitude"].min()), float(catalogue["latitude"].max())],
        "longitude_range": [
            float(catalogue["longitude"].min()),
            float(catalogue["longitude"].max()),
        ],
        "diameter_km": {
            "min": float(diameter.min()),
            "median": float(diameter.median()),
            "max": float(diameter.max()),
        },
        "depth": {
            "measured": int((depth > 0).sum()),
            "not_measured": int((depth == 0).sum()),
            "negative": int((depth < 0).sum()),
            "max_km": float(depth.max()),
            "measured_share_below_3_km": float((depth[diameter < 3] > 0).mean()),
            "measured_share_from_3_km": float((depth[diameter >= 3] > 0).mean()),
        },
        "with_layered_ejecta": int((catalogue["layers"] > 0).sum()),
        "with_ejecta_class": int(catalogue["ejecta_1"].notna().sum()),
    }
