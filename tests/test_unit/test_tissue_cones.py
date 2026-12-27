"""The surface and the cones of a tissue phantom's emitter, compared with Zemax (``tissue_cones``)."""

from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter import tissue_cones
from evaluation_tools.from_raycrafter.compare_zemax import compare_prescription
from evaluation_tools.from_raycrafter.tissue_emitter_designs import (
    BARE,
    FROM_RAYCRAFTER,
    UNDER_COVERSLIP,
)
from evaluation_tools.pages import definitions, raycrafter_sections
from evaluation_tools.pages.rows import row, summary_of
from evaluation_tools.pages.tissue_cone_rows import tissue_cone_rows
from evaluation_tools.pages.tolerances import RAY_POSITION, RAY_SLOPE

SLOPE = "Rays at the image, ray by ray: slope"
SAME_SLOPE = SLOPE + definitions.SAME_CONE_SUFFIX


def project_and_system(name: str) -> tuple[dict, dict]:
    """A design's project, and what Zemax held of its file."""
    folder = FROM_RAYCRAFTER / name
    system = load_json(folder / "Zemax_reference_output" / "as_exported" / "system.json")
    return load_json(folder / f"{name}.raycrafter"), copy.deepcopy(system)


def test_the_tissues_top_is_compared_as_a_surface():
    project, system = project_and_system(BARE)
    found = compare_prescription(project, system)

    assert found["surfaces"][0]["surface"] == 1 and found["surfaces"][0]["material"] == ""
    assert found["thickness_worst_difference_mm"] < 1e-9
    assert found["curvature_worst_difference_per_mm"] == 0.0 and found["glasses_agree"]


@pytest.mark.parametrize(
    "surface, key, value, result, least",
    [
        (1, "thickness_mm", 43.2, "thickness_worst_difference_mm", 0.03),  # the top is elsewhere
        (0, "thickness_mm", 0.31, "thickness_worst_difference_mm", 0.009),  # the object is
        (1, "radius_mm", 100.0, "curvature_worst_difference_per_mm", 0.009),  # it is not flat
        (1, "conic", 0.5, "conic_worst_difference", 0.4),
    ],
)
def test_a_wrong_top_of_the_tissue_shows(surface, key, value, result, least):
    project, system = project_and_system(BARE)
    system["surfaces"][surface][key] = value

    assert compare_prescription(project, system)[result] > least


def test_another_medium_above_the_tissue_shows():
    project, system = project_and_system(BARE)
    system["surfaces"][1]["material"] = "SEAWATER"

    assert not compare_prescription(project, system)["glasses_agree"]


def test_both_media_at_the_tissues_top_are_compared():
    project, system = project_and_system(BARE)
    system["surfaces"][0]["index"], system["surfaces"][1]["index"] = 1.4, 1.1
    tissue, above = tissue_cones.tissue_indices(project, system)

    assert (tissue["zemax"], tissue["raycrafter"]) == (1.4, pytest.approx(1.36))
    assert (above["zemax"], above["raycrafter"]) == (1.1, pytest.approx(1.0))


def test_a_file_without_the_top_or_with_one_too_many_is_still_refused():
    project, system = project_and_system(BARE)
    del system["surfaces"][1]
    with pytest.raises(ValueError, match="surfaces in the project"):
        compare_prescription(project, system)

    # Under a coverslip the file needs none; and a design with no tissue has none.
    project, system = project_and_system(UNDER_COVERSLIP)
    assert tissue_cones.tissue_top_surface(project) is None
    system["surfaces"].insert(1, copy.deepcopy(system["surfaces"][1]))
    with pytest.raises(ValueError, match="surfaces in the project"):
        compare_prescription(project, system)
    del project["tissue_phantom"]
    assert tissue_cones.tissue_state(project) is None
    assert tissue_cones.object_depth_mm(project) is None


def test_the_object_under_a_coverslip_is_at_the_emitters_depth():
    project, _ = project_and_system(UNDER_COVERSLIP)

    assert tissue_cones.object_depth_mm(project) == pytest.approx(0.3, abs=1e-9)


def test_the_two_spreads_agree_at_the_middle_and_the_edge_only():
    sine = 0.6
    pupil = np.array([0.0, 0.5, 1.0])
    mapped = tissue_cones.even_in_the_tangent(pupil, sine)

    assert mapped[[0, 2]] == pytest.approx([0.0, 1.0])
    # half of the edge's tangent, 0.375: a sine of 0.375 / sqrt(1 + 0.375^2)
    assert mapped[1] * sine == pytest.approx(math.sin(math.atan(0.375)))


def test_the_spot_through_focus_of_rays_that_meet_in_a_point():
    rays = np.array([[0.0, 0.0, 0.1, 0.0], [0.0, 0.0, -0.1, 0.0]])
    spots = tissue_cones.rms_spot_mm(rays, np.array([0.5, 0.5]), np.array([-2.0, 0.0, 1.0]))

    assert spots == pytest.approx([0.2, 0.0, 0.1])


def field(slope: float, same_slope: float) -> dict:
    """A field's results with the rays as they are, and at Zemax's angles."""
    same = {
        "rays_compared": 331,
        "rays_differ": 0,
        "position_worst_mm": 1e-9,
        "slope_worst": same_slope,
        "ray_fan_worst_mm": 1e-9,
    }
    return {"field": 0.0, tissue_cones.SAME_RAYS: same, "slope": slope}


def judged(slope: float, same_slope: float) -> dict[str, dict]:
    """The slope rows after ``definitions.telecentric_cones``, by label."""
    fields = [field(slope, same_slope)]
    rows = [row(SLOPE, slope, RAY_SLOPE, "dx/dz and dy/dz"), *tissue_cone_rows(fields)]
    return {entry["label"]: entry for entry in definitions.telecentric_cones(rows)}


def test_a_failing_row_is_a_definition_only_where_the_same_rays_match():
    found = judged(5e-5, 1e-10)
    assert found[SLOPE]["result"] == "definition" and found[SAME_SLOPE]["result"] == "match"
    assert "sine" in summary_of(found[SLOPE]["note"]) and "tangent" in found[SLOPE]["note"]

    for left, partner in ((1e-6, "partial"), (4e-5, "fail")):  # the spread is not all of it
        found = judged(5e-5, left)
        assert (found[SLOPE]["result"], found[SAME_SLOPE]["result"]) == ("fail", partner)
        assert found[SLOPE]["note"].startswith("Only part of the difference")


def test_a_design_without_such_cones_keeps_its_rows():
    rows = [row(SLOPE, 5e-5, RAY_SLOPE), row("Ray fans, tangential and sagittal", 1, RAY_POSITION)]

    assert tissue_cone_rows([{"field": 0.0}]) == []
    assert definitions.telecentric_cones(rows) == rows


def test_a_design_with_no_issue_has_no_empty_issue_line():
    assert "Issue" not in raycrafter_sections.tested_html({"tests": "The rays."})
    with_issue = raycrafter_sections.tested_html({"tests": "Rays.", "raycrafter_issues": [601]})
    assert "#601</a>." in with_issue
