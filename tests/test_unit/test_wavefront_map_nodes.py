"""RayCrafter against Zemax's Wavefront Map node by node, where the map is too coarse for its
own RMS (raycrafter #235), and where rays are stopped."""

import math
from pathlib import Path

import numpy as np
import pytest
from raycrafter import Bench

from evaluation_tools.from_raycrafter import wavefront_map_nodes as nodes
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.pages import rows, zemax_run_cases

DESIGNS = Path(__file__).parents[2] / "designs" / "from_zemax"
FROM_RAYCRAFTER = DESIGNS.parent / "from_raycrafter"


def test_the_median_step_separates_the_aliased_maps_from_the_others():
    # Every map of the repository: the designs with maps of 300 waves (twinkle_collection),
    # 7 waves (relay_custom_spha) and 16 waves of coma at 1 deg (the copy of MPD129 with real
    # ray aiming, raycrafter #463, which Zemax aims off the mirror) are coarse, all others are
    # not. The two Thorlabs off-axis parabolas are fine since Zemax's run of 2026-12-23 (0.1 and
    # 0.2 waves at their new fields; their 1 deg maps are only in superseded/).
    coarse, fine = set(), set()
    for path in DESIGNS.glob("*/Zemax_reference_output/**/wavefront_map_grid.csv"):
        values = zemax.grid(path)
        if not np.isfinite(values).any():
            continue
        (coarse if nodes.map_is_too_coarse(values) else fine).add(
            path.relative_to(DESIGNS).parts[0]
        )
    assert {"twinkle_collection", "relay_custom_spha"} <= coarse | fine
    assert coarse == {
        "twinkle_collection",
        "relay_custom_spha",
        "oap_MPD129_real_ray_aiming",
    }
    assert {"US005899585_Example01P", "thorlabs_oap_MPD129-G01", "thorlabs_oap_MPD269-G01"} <= fine


def test_the_node_difference_has_its_own_plane_taken_out_and_counts_missing_nodes():
    axis = np.arange(8, dtype=float)
    theirs = np.add.outer(axis, 2.0 * axis) + 0.5
    ours = theirs + 3.0 + 0.1 * axis  # a piston and a tilt: nothing left
    ours[0, 0] = np.nan  # no light in RayCrafter at a node Zemax has
    theirs[7, 7] = np.nan  # Zemax has none: not counted as missing

    rms, missing = nodes.difference_rms_waves(ours, theirs)

    assert rms == pytest.approx(0.0, abs=1e-9)
    assert missing == 1
    assert math.isnan(nodes.difference_rms_waves(np.full((3, 3), np.nan), theirs[:3, :3])[0])


def test_coarse_fields_get_a_node_row_scored_on_the_per_ray_tolerance():
    def field(angle, difference):
        pair = {
            "zemax": 300.0,
            "raycrafter": 310.0,
            "node_by_node": {
                "rms_difference_waves": difference,
                "nodes": 1000,
                "nodes_missing_in_raycrafter": 0,
                "worst_node_waves": 10 * difference,
                "x_spacing": 1.0,
                "median_step_waves": 5.0,
            },
        }
        return {"field_deg": angle, "rms_wavefront_map_waves": pair}

    sweep = {
        "field_unit": "deg",
        "psf_declined_rms_given": "No diffraction image: far from focus",
        "fields": [field(0.0, 0.0006), field(4.0, 0.0014)],
    }

    (verdict,) = zemax_run_cases.wavefront_map_rows(sweep)

    assert verdict["label"].startswith("Wavefront against Zemax's Wavefront Map, node by node")
    assert verdict["result"] == "match"
    sweep["fields"][1]["rms_wavefront_map_waves"]["node_by_node"]["rms_difference_waves"] = 0.03
    assert zemax_run_cases.wavefront_map_rows(sweep)[0]["result"] == "fail"


def test_a_single_coarse_field_is_named_once_and_the_note_names_no_converged_rms():
    pair = {
        "zemax": 7.613,
        "raycrafter": 7.642,
        "node_by_node": {
            "rms_difference_waves": 5.8e-6,
            "nodes": 3001,
            "nodes_missing_in_raycrafter": 0,
            "worst_node_waves": 2.5e-5,
            "x_spacing": 1.0,
            "median_step_waves": 0.674,
        },
    }
    sweep = {
        "field_unit": "deg",
        "psf_declined_rms_given": "far from focus",
        "fields": [{"field_deg": 0.0, "rms_wavefront_map_waves": pair}],
    }

    (verdict,) = zemax_run_cases.wavefront_map_rows(sweep)

    assert "5.8e-06 waves at 0 deg" in verdict["note"]
    assert "5.8e-06 to 5.8e-06" not in verdict["note"]
    assert "converged" not in verdict["note"]


def _stopped_field(monkeypatch, difference_waves: float) -> dict:
    """``stopped_field_wavefront`` of a px^2 wavefront on Zemax's 64 x 64 nodes, the edge of
    the light one node different each way, and RayCrafter off by ``difference_waves`` px^2 py."""
    axis = (np.arange(64) - 32) / 31
    px, py = np.meshgrid(axis, axis)
    lit = px**2 + py**2 <= 1 + 1e-9
    theirs = np.where(lit, px**2, np.nan)
    theirs[1, 32] = np.nan  # Zemax stops a rim node RayCrafter passes
    ours = px**2 + 0.2 + 0.3 * px + difference_waves * px**2 * py  # corners lit too
    ours[32, 1] = np.nan  # and the reverse
    monkeypatch.setattr(nodes.zemax, "grid", lambda path: theirs)
    monkeypatch.setattr(nodes.zemax, "wavefront_map_rms_waves", lambda path: 0.4)
    monkeypatch.setattr(nodes, "leaves_collimated", lambda bench, index: False)
    monkeypatch.setattr(nodes, "fit_x_spacing", lambda bench, index, found, from_plane: 1.0)
    monkeypatch.setattr(
        nodes, "phase_at_nodes", lambda bench, index, spacing, shape, from_plane: ours
    )
    monkeypatch.setattr(nodes, "raycrafter_map_rms_waves", lambda bench, index: 0.405)
    return nodes.stopped_field_wavefront(None, 0, Path("map.csv"))


def test_a_stopped_field_is_scored_at_the_nodes_both_programs_have(monkeypatch):
    found = _stopped_field(monkeypatch, 0.0)

    assert found["scored_at_nodes"]
    assert found["raycrafter"] == pytest.approx(found["zemax"], abs=1e-12)
    # The grid's corners, outside the pupil, are not counted as light only RayCrafter has.
    assert (found["nodes_only_zemax"], found["nodes_only_raycrafter"]) == (1, 1)
    note = rows.node_wavefront_note([found], ["0.25"])
    assert note.startswith("At Zemax's map nodes: 0.25")
    assert "0.25: 0.405 and 0.4" in note


def test_a_stopped_field_whose_nodes_are_not_found_keeps_the_whole_map(monkeypatch):
    found = _stopped_field(monkeypatch, 0.05)

    assert not found["scored_at_nodes"]
    assert (found["zemax"], found["raycrafter"]) == (0.4, 0.405)
    assert rows.node_wavefront_note([found], ["0.25"]).startswith("Whole map, nodes not found")


def test_an_aberrated_field_of_parallel_light_is_measured_from_a_plane():
    # By its own rays the 0.5 mm field of this collimating mirror does not look collimated; from a
    # sphere it would be 400 waves from Zemax's map (raycrafter #406), and the nodes not found.
    folder = FROM_RAYCRAFTER / "oap_stop_filled_collimating"
    bench = Bench(empty=True)
    bench.load_project(folder / f"{folder.name}.raycrafter")
    output = folder / "Zemax_reference_output" / "as_exported" / "field_+0p5_mm"
    theirs = zemax.grid(output / "wavefront_map_grid.csv")

    assert nodes.leaves_collimated(bench, 1)
    ours = nodes.phase_at_nodes(bench, 1, 1.000146, theirs.shape, from_plane=True)
    difference, missing = nodes.difference_rms_waves(ours, theirs)
    assert missing == 0
    assert difference < 1e-5

    def rms_waves(phase):
        kept = np.where(np.isfinite(theirs), phase, np.nan)
        return zemax.map_rms_waves(kept, np.arange(64), np.arange(64))

    assert rms_waves(ours) == pytest.approx(rms_waves(theirs), abs=1e-5)
