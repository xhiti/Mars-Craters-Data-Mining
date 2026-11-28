from __future__ import annotations

import pandas as pd
import pytest

from mars_crater_analysis.study import (
    StudySpec,
    assign_bands,
    format_latitude,
    select_sample,
    selection_steps,
)


def test_default_spec_reproduces_the_coursework_sample_definition():
    spec = StudySpec()
    assert spec.min_layers == 1
    assert spec.max_diameter_km == 100
    assert spec.max_depth_km == 3
    assert spec.band_edges == (-90.0, -45.0, 0.0, 45.0, 90.0)
    assert spec.band_labels == ("90°S–45°S", "45°S–0°", "0°–45°N", "45°N–90°N")
    assert spec.depth_classes == ("≤ 1 km", "> 1 km")


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"band_edges": (-90, 90)}, "at least two"),
        ({"band_edges": (-80, 0, 90)}, "start at -90"),
        ({"band_edges": (-90, 10, 0, 90)}, "strictly increasing"),
        ({"min_layers": -1}, "min_layers"),
        ({"max_depth_km": 0}, "positive"),
        ({"deep_threshold_km": 3.0}, "deep_threshold_km"),
        ({"alpha": 1.5}, "alpha"),
    ],
)
def test_spec_rejects_inconsistent_settings(changes, message):
    with pytest.raises(ValueError, match=message):
        StudySpec(**changes)


@pytest.mark.parametrize(
    ("degrees", "text"), [(0, "0°"), (45, "45°N"), (-45, "45°S"), (22.5, "22.5°N")]
)
def test_latitudes_are_written_as_on_a_map(degrees, text):
    assert format_latitude(degrees) == text


def test_band_edges_belong_to_the_band_north_of_them():
    spec = StudySpec()
    latitude = pd.Series([-90.0, -45.0, -44.999, -0.001, 0.0, 44.999, 45.0, 90.0])
    bands = assign_bands(latitude, spec).astype(str).tolist()
    assert bands == [
        "90°S–45°S",
        "45°S–0°",
        "45°S–0°",
        "45°S–0°",
        "0°–45°N",
        "0°–45°N",
        "45°N–90°N",
        "45°N–90°N",
    ]


def test_every_southern_crater_gets_a_southern_band():
    """The 2021 chi-square script returned no region for every latitude below 1°."""
    spec = StudySpec()
    latitude = pd.Series([-80.0, -60.0, -30.0, -1.0, 0.5])
    bands = assign_bands(latitude, spec)
    assert bands.notna().all()
    assert bands.astype(str).tolist()[:4] == ["90°S–45°S", "90°S–45°S", "45°S–0°", "45°S–0°"]


def test_bands_are_ordered_south_to_north():
    bands = assign_bands(pd.Series([10.0, -10.0]), StudySpec())
    assert bands.cat.ordered
    assert list(bands.cat.categories) == list(StudySpec().band_labels)


def test_sample_applies_every_inclusion_rule(catalogue):
    spec = StudySpec()
    sample = select_sample(catalogue, spec)
    assert len(sample) > 0
    assert (sample["layers"] >= 1).all()
    assert (sample["depth_km"] > 0).all()
    assert (sample["depth_km"] <= spec.max_depth_km).all()
    assert (sample["diameter_km"] <= spec.max_diameter_km).all()

    expected = (
        (catalogue["layers"] >= 1)
        & (catalogue["depth_km"] > 0)
        & (catalogue["depth_km"] <= 3)
        & (catalogue["diameter_km"] <= 100)
    )
    assert len(sample) == int(expected.sum())


def test_sample_does_not_modify_the_catalogue(catalogue):
    before = catalogue.copy()
    sample = select_sample(catalogue, StudySpec())
    sample["depth_km"] = 0.0
    pd.testing.assert_frame_equal(catalogue, before)


def test_depth_class_splits_at_the_threshold(catalogue):
    spec = StudySpec(deep_threshold_km=0.5)
    sample = select_sample(catalogue, spec)
    deep = sample["depth_class"] == "> 0.5 km"
    assert (sample.loc[deep, "depth_km"] > 0.5).all()
    assert (sample.loc[~deep, "depth_km"] <= 0.5).all()


def test_selection_steps_end_at_the_sample_size(catalogue):
    spec = StudySpec()
    steps = selection_steps(catalogue, spec)
    assert steps["craters"].iloc[0] == len(catalogue)
    assert steps["craters"].iloc[-1] == len(select_sample(catalogue, spec))
    assert steps["craters"].is_monotonic_decreasing
    assert (steps["craters"].diff().iloc[1:].abs() == steps["excluded"].iloc[1:]).all()


def test_changing_the_sample_definition_changes_the_sample(catalogue):
    default = select_sample(catalogue, StudySpec())
    wider = select_sample(catalogue, StudySpec(min_layers=0))
    assert len(wider) > len(default)


def test_published_catalogue_sample_matches_the_coursework(real_catalogue):
    sample = select_sample(real_catalogue, StudySpec())
    assert len(sample) == 18_065
    counts = sample["latitude_band"].value_counts().sort_index()
    assert counts.tolist() == [2_368, 7_191, 6_227, 2_279]
