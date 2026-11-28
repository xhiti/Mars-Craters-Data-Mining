"""Define the study: which craters are analysed and how they are grouped.

Every choice that shapes the results lives in :class:`StudySpec`, so one object describes a run
and is written next to its outputs.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class StudySpec:
    """Sample definition, grouping and significance level of one analysis run.

    The defaults reproduce the study population of the original coursework: craters with at
    least one ejecta layer, a measured rim-to-floor depth of at most 3 km and a diameter of at
    most 100 km, compared across four latitude bands.
    """

    min_layers: int = 1
    max_diameter_km: float = 100.0
    max_depth_km: float = 3.0
    deep_threshold_km: float = 1.0
    band_edges: tuple[float, ...] = (-90.0, -45.0, 0.0, 45.0, 90.0)
    alpha: float = 0.05

    def __post_init__(self) -> None:
        edges = tuple(float(edge) for edge in self.band_edges)
        object.__setattr__(self, "band_edges", edges)

        if len(edges) < 3:
            raise ValueError("band_edges must define at least two latitude bands")
        if edges[0] != -90.0 or edges[-1] != 90.0:
            raise ValueError("band_edges must start at -90 and end at 90")
        if any(upper <= lower for lower, upper in pairwise(edges)):
            raise ValueError("band_edges must be strictly increasing")
        if self.min_layers < 0:
            raise ValueError("min_layers cannot be negative")
        if self.max_diameter_km <= 0 or self.max_depth_km <= 0:
            raise ValueError("max_diameter_km and max_depth_km must be positive")
        if not 0 < self.deep_threshold_km < self.max_depth_km:
            raise ValueError("deep_threshold_km must lie between 0 and max_depth_km")
        if not 0 < self.alpha < 1:
            raise ValueError("alpha must lie between 0 and 1")

    @property
    def band_labels(self) -> tuple[str, ...]:
        """Human-readable name of each latitude band, south to north."""
        return tuple(
            f"{format_latitude(lower)}–{format_latitude(upper)}"
            for lower, upper in pairwise(self.band_edges)
        )

    @property
    def depth_classes(self) -> tuple[str, str]:
        """Labels of the two depth classes compared by the chi-square test, shallow first."""
        threshold = f"{self.deep_threshold_km:g} km"
        return (f"≤ {threshold}", f"> {threshold}")


def format_latitude(degrees: float) -> str:
    """Format a latitude the way maps do: ``45°N``, ``0°``, ``45°S``."""
    if degrees == 0:
        return "0°"
    return f"{abs(degrees):g}°{'N' if degrees > 0 else 'S'}"


def assign_bands(latitude: pd.Series, spec: StudySpec) -> pd.Series:
    """Put each latitude into its band.

    Bands are closed on the south side and open on the north side, ``[lower, upper)``, except the
    northernmost band, which also includes the pole.
    """
    edges = np.asarray(spec.band_edges)
    codes = np.searchsorted(edges, latitude.to_numpy(), side="right") - 1
    codes = np.clip(codes, 0, len(edges) - 2)
    bands = pd.Categorical.from_codes(codes, categories=list(spec.band_labels), ordered=True)
    return pd.Series(bands, index=latitude.index, name="latitude_band")


def _selection_masks(catalogue: pd.DataFrame, spec: StudySpec) -> list[tuple[str, pd.Series]]:
    layers = "layer" if spec.min_layers == 1 else "layers"
    return [
        (
            f"At least {spec.min_layers} ejecta {layers}",
            catalogue["layers"] >= spec.min_layers,
        ),
        ("Depth measured (depth > 0)", catalogue["depth_km"] > 0),
        (f"Depth ≤ {spec.max_depth_km:g} km", catalogue["depth_km"] <= spec.max_depth_km),
        (
            f"Diameter ≤ {spec.max_diameter_km:g} km",
            catalogue["diameter_km"] <= spec.max_diameter_km,
        ),
    ]


def select_sample(catalogue: pd.DataFrame, spec: StudySpec) -> pd.DataFrame:
    """Return the craters under study, with their latitude band and depth class attached."""
    keep = pd.Series(True, index=catalogue.index)
    for _, mask in _selection_masks(catalogue, spec):
        keep &= mask

    sample = catalogue.loc[keep].reset_index(drop=True)
    sample["latitude_band"] = assign_bands(sample["latitude"], spec)
    shallow, deep = spec.depth_classes
    sample["depth_class"] = pd.Categorical(
        np.where(sample["depth_km"] > spec.deep_threshold_km, deep, shallow),
        categories=[shallow, deep],
        ordered=True,
    )
    return sample


def selection_steps(catalogue: pd.DataFrame, spec: StudySpec) -> pd.DataFrame:
    """Show how many craters each inclusion rule leaves, applied one after another."""
    keep = pd.Series(True, index=catalogue.index)
    rows = [{"step": "All craters in the catalogue", "craters": len(catalogue), "excluded": 0}]
    for label, mask in _selection_masks(catalogue, spec):
        before = int(keep.sum())
        keep &= mask
        after = int(keep.sum())
        rows.append({"step": label, "craters": after, "excluded": before - after})
    return pd.DataFrame(rows).set_index("step")
