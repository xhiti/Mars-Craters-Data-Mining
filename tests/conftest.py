"""Shared fixtures: a small synthetic catalogue written in the published file's exact format."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from mars_crater_analysis.catalogue import COLUMNS, load_catalogue

REAL_CATALOGUE = Path(__file__).resolve().parents[1] / "data" / "raw" / "marscrater_pds.csv"


def make_catalogue(n: int = 2_000, seed: int = 7) -> pd.DataFrame:
    """A catalogue with the published columns and a known structure.

    Depth grows linearly with diameter, craters near the equator are deeper, about a third of
    the craters have no measured depth (depth 0) and about half have no ejecta layers.
    """
    rng = np.random.default_rng(seed)
    latitude = rng.uniform(-85, 85, n).round(3)
    diameter = (1 + rng.gamma(2.0, 5.0, n)).round(2)
    equatorial = np.cos(np.radians(latitude))
    depth = (0.04 * diameter * (0.4 + 0.6 * equatorial) + rng.normal(0, 0.08, n)).clip(0.01, 2.9)
    depth[rng.random(n) < 0.3] = 0.0
    layers = rng.choice([0, 1, 2, 3], size=n, p=[0.5, 0.3, 0.15, 0.05])

    quadrangle = rng.integers(1, 31, n)
    ejecta = np.where(layers > 0, rng.choice(["SLERS", "DLEPC", "Rd"], n), " ")
    return pd.DataFrame(
        {
            "CRATER_ID": [f"{q:02d}-{i:06d}" for i, q in enumerate(quadrangle)],
            "CRATER_NAME": np.where(rng.random(n) < 0.05, "Named", " "),
            "LATITUDE_CIRCLE_IMAGE": latitude,
            "LONGITUDE_CIRCLE_IMAGE": rng.uniform(-180, 180, n).round(3),
            "DIAM_CIRCLE_IMAGE": diameter,
            "DEPTH_RIMFLOOR_TOPOG": depth.round(2),
            "MORPHOLOGY_EJECTA_1": ejecta,
            "MORPHOLOGY_EJECTA_2": np.where(layers > 1, "HuBL", " "),
            "MORPHOLOGY_EJECTA_3": " ",
            "NUMBER_LAYERS": layers,
        },
        columns=list(COLUMNS),
    )


def write_catalogue(frame: pd.DataFrame, path: Path) -> Path:
    """Write a catalogue the way the published file is written: UTF-8 with a byte-order mark."""
    frame.to_csv(path, index=False, encoding="utf-8-sig")
    return path


@pytest.fixture
def raw_catalogue() -> pd.DataFrame:
    return make_catalogue()


@pytest.fixture
def catalogue_path(tmp_path: Path, raw_catalogue: pd.DataFrame) -> Path:
    return write_catalogue(raw_catalogue, tmp_path / "marscrater_pds.csv")


@pytest.fixture
def catalogue(catalogue_path: Path) -> pd.DataFrame:
    return load_catalogue(catalogue_path)


@pytest.fixture(scope="session")
def real_catalogue() -> pd.DataFrame:
    if not REAL_CATALOGUE.is_file():
        pytest.skip("the published catalogue is not present")
    return load_catalogue(REAL_CATALOGUE)
