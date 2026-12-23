"""A collection optic's rows: the light it collects and the size of its footprints (evaluation
#225, WP3d; ``from_zemax/collection.py``, ``pages/collection_rows.py``)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax import collection
from evaluation_tools.pages import collection_rows
from evaluation_tools.pages.side_by_side import QUANTITIES

TWINKLE = REPO_ROOT / "designs" / "from_zemax" / "twinkle_collection"


def test_a_footprints_size_is_its_reach_and_widths():
    size = collection.footprint_size(np.array([-1.0, 2.0, 0.0]), np.array([0.0, 0.0, -3.0]))
    assert size == {"max_radius_mm": 3.0, "width_x_mm": 3.0, "width_y_mm": 3.0}
    assert collection.footprint_size(np.array([]), np.array([])) == {}


def test_a_turned_axis_does_not_change_the_size():
    x, y = np.array([0.5, 1.5, 1.0]), np.array([0.0, 0.2, -0.4])
    assert collection.footprint_size(x, y) == pytest.approx(collection.footprint_size(-x, -y))


def test_zemax_footprint_counts_only_the_rays_that_reach_the_detector():
    traced = {
        "X": np.array([0.0, 1.0, 9.0]),
        "Y": np.array([0.0, 0.0, 0.0]),
        "vignetteCode": np.array([0, 0, 14]),
    }
    assert collection.zemax_detector_footprint(traced)["max_radius_mm"] == 1.0


def test_a_field_with_no_ray_through_is_not_compared():
    entry = collection.detector_entry(12.0, {}, {}, "optiland")
    assert "worst_difference_mm" not in entry


def footprint(field_deg, difference):
    zemax = {"max_radius_mm": 2.0, "width_x_mm": 3.0, "width_y_mm": 3.0}
    ours = {**zemax, "max_radius_mm": 2.0 + difference}
    return {"field_deg": field_deg, **collection.detector_entry(field_deg, ours, zemax, "tool")}


def test_the_rows_appear_only_for_a_collection_optic():
    assert collection_rows.optiland_collection_rows([{"fields": [{"field_deg": 0.0}]}]) == []
    assert collection_rows.raycrafter_collection_rows({"fields": [{"field_deg": 0.0}]}) == []


def test_optilands_collection_and_footprint_rows():
    system = {
        "fields": [
            {"detector_footprint": footprint(0.0, 1e-9)},
            {"detector_footprint": footprint(8.0, 2e-9)},
        ],
        "relative_illumination": {
            "share_through": [
                {"field_deg": 0.0, "zemax": 1.0, "optiland": 1.0},
                {"field_deg": 8.0, "zemax": 0.90, "optiland": 0.88},
            ]
        },
    }
    share, size = collection_rows.optiland_collection_rows([system])
    assert share["label"] == collection_rows.SHARE
    assert share["delta"] == pytest.approx(2.0)  # percentage points, at 8 deg
    assert share["result"] == "fail"
    assert size["label"] == collection_rows.DETECTOR_FOOTPRINT
    assert size["delta"] == pytest.approx(2e-9)
    assert size["result"] == "match"


def test_raycrafters_surface_footprint_row_takes_the_worst_surface():
    sweep = {
        "fields": [{"detector_footprint": footprint(0.0, 0.0)}],
        "surface_footprints": [
            {
                "surface": 14,
                "label": "condenser",
                "fields": [
                    {
                        "field": 1.0,
                        "zemax_max_radius_mm": 2.0,
                        "raycrafter_max_radius_mm": 2.002,
                        "difference_percent": 0.1,
                    }
                ],
            },
            {"surface": 16, "label": "aperture", "fields": [{"field": 1.0, "declined": "no"}]},
        ],
    }
    detector, surfaces = collection_rows.raycrafter_collection_rows(sweep)
    assert detector["result"] == "match"
    assert surfaces["label"] == collection_rows.SURFACE_FOOTPRINTS
    assert surfaces["delta"] == pytest.approx(0.1)
    assert surfaces["result"] == "partial"
    assert "surface 16: no" in surfaces["note"]


def test_twinkle_is_a_collection_optic_whose_surfaces_exist_in_zemaxs_run():
    found = collection.settings(TWINKLE)
    assert found is not None
    rows = (TWINKLE / "Zemax_reference_output" / "own_fields" / "surfaces.csv").read_text()
    numbers = {int(line.split(",")[2]) for line in rows.splitlines()[1:]}
    for surface in found["surfaces"]:
        assert surface["surface"] in numbers


def test_twinkles_comparisons_have_the_collection_numbers():
    for tool in ("optiland", "raycrafter"):
        path = TWINKLE / f"{tool}_analysis" / "zemax_comparison.json"
        fields = json.loads(path.read_text(encoding="utf-8"))["own_fields"]["fields"]
        assert all("detector_footprint" in field for field in fields), tool


def test_every_collection_row_has_a_place_in_the_side_by_side_table():
    placed = {
        title for quantity in QUANTITIES for title in (*quantity.optiland, *quantity.raycrafter)
    }
    for title in (
        collection_rows.SHARE,
        collection_rows.DETECTOR_FOOTPRINT,
        collection_rows.SURFACE_FOOTPRINTS,
    ):
        assert title in placed, title
