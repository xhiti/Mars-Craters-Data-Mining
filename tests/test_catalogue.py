from __future__ import annotations

import pytest

from mars_crater_analysis.catalogue import (
    CatalogueError,
    load_catalogue,
    profile_catalogue,
    validate_catalogue,
)
from tests.conftest import write_catalogue


def test_loads_every_row_with_short_column_names(catalogue, raw_catalogue):
    assert len(catalogue) == len(raw_catalogue)
    assert list(catalogue.columns) == [
        "crater_id",
        "name",
        "latitude",
        "longitude",
        "diameter_km",
        "depth_km",
        "ejecta_1",
        "ejecta_2",
        "ejecta_3",
        "layers",
    ]
    assert catalogue["latitude"].dtype == "float64"
    assert catalogue["layers"].dtype == "int64"


def test_byte_order_mark_does_not_leak_into_the_first_column(catalogue_path):
    assert catalogue_path.read_bytes().startswith(b"\xef\xbb\xbf")
    catalogue = load_catalogue(catalogue_path)
    assert catalogue["crater_id"].str.fullmatch(r"\d{2}-\d{6}").all()


def test_single_space_placeholders_become_missing_values(catalogue, raw_catalogue):
    assert catalogue["ejecta_3"].isna().all()
    blank_names = (raw_catalogue["CRATER_NAME"] == " ").sum()
    assert catalogue["name"].isna().sum() == blank_names
    assert catalogue["ejecta_1"].dropna().isin(["SLERS", "DLEPC", "Rd"]).all()


def test_zero_depth_is_kept_for_the_sample_rules_to_handle(catalogue, raw_catalogue):
    assert (catalogue["depth_km"] == 0).sum() == (raw_catalogue["DEPTH_RIMFLOOR_TOPOG"] == 0).sum()


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(CatalogueError, match="not found"):
        load_catalogue(tmp_path / "nope.csv")


def test_missing_column_is_reported(tmp_path, raw_catalogue):
    path = write_catalogue(raw_catalogue.drop(columns="DEPTH_RIMFLOOR_TOPOG"), tmp_path / "c.csv")
    with pytest.raises(CatalogueError, match="DEPTH_RIMFLOOR_TOPOG"):
        load_catalogue(path)


def test_non_numeric_value_is_reported(tmp_path, raw_catalogue):
    raw_catalogue["DIAM_CIRCLE_IMAGE"] = raw_catalogue["DIAM_CIRCLE_IMAGE"].astype(object)
    raw_catalogue.loc[3, "DIAM_CIRCLE_IMAGE"] = "wide"
    path = write_catalogue(raw_catalogue, tmp_path / "c.csv")
    with pytest.raises(CatalogueError, match="non-numeric"):
        load_catalogue(path)


def test_empty_file_is_reported(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("")
    with pytest.raises(CatalogueError, match="Could not read"):
        load_catalogue(path)


def test_header_only_file_has_no_rows(tmp_path, raw_catalogue):
    path = write_catalogue(raw_catalogue.iloc[:0], tmp_path / "c.csv")
    with pytest.raises(CatalogueError, match="no rows"):
        load_catalogue(path)


@pytest.mark.parametrize(
    ("column", "value", "message"),
    [
        ("latitude", 95.0, "latitude outside"),
        ("longitude", -181.0, "longitude outside"),
        ("diameter_km", 0.0, "diameter that is not positive"),
        ("layers", -1, "negative number of layers"),
        ("crater_id", "1-23", "not of the form"),
    ],
)
def test_validation_catches_impossible_values(catalogue, column, value, message):
    broken = catalogue.copy()
    broken.loc[0, column] = value
    with pytest.raises(CatalogueError, match=message):
        validate_catalogue(broken)


def test_validation_catches_duplicate_ids_and_lists_every_problem(catalogue):
    broken = catalogue.copy()
    broken.loc[1, "crater_id"] = broken.loc[0, "crater_id"]
    broken.loc[2, "latitude"] = float("nan")
    with pytest.raises(CatalogueError) as error:
        validate_catalogue(broken)
    assert "duplicated crater_id" in str(error.value)
    assert "no latitude" in str(error.value)


def test_profile_counts_what_is_usable(catalogue):
    profile = profile_catalogue(catalogue)
    depth = profile["depth"]
    assert profile["craters"] == len(catalogue)
    assert depth["measured"] + depth["not_measured"] + depth["negative"] == len(catalogue)
    assert profile["with_layered_ejecta"] == int((catalogue["layers"] > 0).sum())
    assert profile["quadrangles"] == catalogue["crater_id"].str[:2].nunique()
    assert profile["diameter_km"]["min"] == catalogue["diameter_km"].min()


def test_published_catalogue_matches_its_documentation(real_catalogue):
    """Facts stated in the Robbins & Hynek (2012) paper and in docs/data.md."""
    profile = profile_catalogue(real_catalogue)
    assert profile["craters"] == 384_343
    assert profile["quadrangles"] == 30
    assert profile["diameter_km"]["min"] == pytest.approx(1.0)
    assert profile["diameter_km"]["max"] == pytest.approx(1164.22)
    assert profile["depth"]["measured"] == 76_804
    assert profile["depth"]["negative"] == 10
    assert profile["with_layered_ejecta"] == 19_731
    counts = real_catalogue["layers"].value_counts().sort_index()
    assert counts.to_dict() == {0: 364_612, 1: 15_467, 2: 3_435, 3: 739, 4: 85, 5: 5}
