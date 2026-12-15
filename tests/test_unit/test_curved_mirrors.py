"""A curved mirror (raycrafter #373, #380) in the comparison with Zemax.

The two curved-mirror designs' own exports are read into a ``system.json`` as Zemax would give
it, so that the prescription is checked against what the file says: one that matches, and ones
that deliberately do not, which must fail.
"""

import copy
import math

import pytest

from evaluation_tools.designs import DESIGNS_FOLDER, FROM_RAYCRAFTER, REPO_ROOT, load_json
from evaluation_tools.from_raycrafter import compare_zemax, folds
from evaluation_tools.pages import tolerances

DESIGNS = ["curved_mirror_parabola_f5", "curved_mirror_sphere_f5"]


def design_file(name: str, suffix: str):
    return REPO_ROOT / DESIGNS_FOLDER / FROM_RAYCRAFTER / name / f"{name}{suffix}"


def system_from_zmx(text: str) -> dict:
    """The surfaces of a ``.zmx`` as Zemax's ``system.json`` gives them (only the keys the
    comparison reads): radius None for a flat surface, no thickness on the object at infinity
    or on the image, and the glass's name."""
    surfaces: list[dict] = []
    for line in text.splitlines():
        words = line.split()
        if not words:
            continue
        if words[0] == "SURF":
            surfaces.append(
                {
                    "surface": int(words[1]),
                    "type": "Standard",
                    "radius_mm": None,
                    "thickness_mm": None,
                    "conic": 0.0,
                    "material": "",
                    "material_catalogue": "",
                    "material_solve": "Fixed",
                    "semi_diameter_mm": None,
                    "is_stop": False,
                    "index": 1.0,
                }
            )
        elif not surfaces:
            continue
        elif words[0] == "CURV" and float(words[1]) != 0.0:
            surfaces[-1]["radius_mm"] = 1 / float(words[1])
        elif words[0] == "DISZ" and words[1] != "INFINITY":
            surfaces[-1]["thickness_mm"] = float(words[1])
        elif words[0] == "CONI":
            surfaces[-1]["conic"] = float(words[1])
        elif words[0] == "GLAS":
            surfaces[-1]["material"] = words[1]
        elif words[0] == "DIAM":
            surfaces[-1]["semi_diameter_mm"] = float(words[1])
        elif words[0] == "STOP":
            surfaces[-1]["is_stop"] = True
    surfaces[-1]["thickness_mm"] = None  # Zemax gives none for the image
    return {"surfaces": surfaces}


def design(name: str) -> tuple[dict, dict]:
    """The project and a ``system.json`` that matches its export."""
    project = load_json(design_file(name, ".raycrafter"))
    return project, system_from_zmx(design_file(name, ".zmx").read_text())


def fails(difference: float, tolerance: tolerances.Tolerance) -> bool:
    return difference > tolerance.partial


@pytest.mark.parametrize("name", DESIGNS)
def test_a_curved_mirror_is_a_surface_of_the_prescription_and_matches_its_export(name):
    project, system = design(name)
    result = compare_zemax.compare_prescription(project, system)

    [mirror] = result["surfaces"]
    assert mirror["material"] == "MIRROR"
    assert mirror["radius_mm"] == -2000.0  # concave, as the light along +z meets it
    assert mirror["zemax_radius_mm"] == pytest.approx(-2000.0)
    assert mirror["conic"] == project["elements"][0]["conic"]
    assert mirror["thickness_mm"] == 1000.0  # to the image, back along the light
    assert result["glasses_agree"]
    assert result["curvature_worst_difference_per_mm"] <= tolerances.PRESCRIPTION_CURVATURE.match
    assert result["conic_worst_difference"] <= tolerances.PRESCRIPTION_CURVATURE.match
    assert result["thickness_worst_difference_mm"] <= tolerances.PRESCRIPTION_LENGTH.match
    assert result["semi_diameter_worst_difference_mm"] <= tolerances.PRESCRIPTION_LENGTH.match


def mismatched(surface_change: dict) -> dict:
    """The parabola's prescription compared with a Zemax that holds a different mirror."""
    project, system = design("curved_mirror_parabola_f5")
    altered = copy.deepcopy(system)
    altered["surfaces"][1].update(surface_change)
    return compare_zemax.compare_prescription(project, altered)


def test_a_convex_mirror_in_zemax_fails_against_a_concave_one():
    result = mismatched({"radius_mm": 2000.0})
    assert fails(result["curvature_worst_difference_per_mm"], tolerances.PRESCRIPTION_CURVATURE)


def test_a_sphere_in_zemax_fails_against_a_parabola():
    result = mismatched({"conic": 0.0})
    assert fails(result["conic_worst_difference"], tolerances.PRESCRIPTION_CURVATURE)


def test_another_image_distance_in_zemax_fails():
    result = mismatched({"thickness_mm": -999.0})
    assert fails(result["thickness_worst_difference_mm"], tolerances.PRESCRIPTION_LENGTH)


def test_a_flat_mirror_in_zemax_cannot_stand_for_a_curved_one():
    # Zemax's flat MIRROR is a fold: no surface along the path, so the counts differ.
    project, system = design("curved_mirror_parabola_f5")
    system["surfaces"][1]["radius_mm"] = None
    with pytest.raises(ValueError, match="1 surfaces in the project and 0 in Zemax"):
        compare_zemax.compare_prescription(project, system)


def test_a_bench_with_only_a_curved_mirror_has_no_glass_and_its_mirror_is_in_place():
    project, system = design("curved_mirror_sphere_f5")
    assert folds.first_element(project) is project["elements"][0]
    assert not folds.is_source_stop(system["surfaces"][1], project)
    assert folds.parity(system) == -1
    assert compare_zemax.pair_glass_indices([1.0], project, system) == []

    result = folds.compare_mirrors(project, system, None)
    assert result["count"] == 1
    assert result["position_worst_difference_mm"] == 0.0


def test_a_lens_behind_a_curved_mirror_is_turned_back_but_the_mirror_is_not():
    def surface(number, radius=None, thickness=None, material=""):
        return {
            "surface": number,
            "type": "Standard",
            "radius_mm": radius,
            "thickness_mm": thickness,
            "material": material,
            "is_stop": False,
        }

    system = {
        "surfaces": [
            surface(0),
            surface(1, -400.0, -50.0, "MIRROR"),  # concave, 50 mm back to the lens
            surface(2, -80.0, -4.0, "N-BK7"),
            surface(3, 80.0, -30.0),
            surface(4),
        ]
    }
    project = {"elements": [{"type": folds.MIRROR_TYPE, "radius_mm": 400.0, "front_z_mm": 0.0}]}
    surfaces, mirrors, _ = folds.straight_path(system, project)

    assert [each["radius_mm"] for each in surfaces] == [-400.0, 80.0, -80.0]
    assert [each["thickness_mm"] for each in surfaces] == [50.0, 4.0, 30.0]
    assert mirrors == [{"surface": 1, "z_mm": 0.0}]


def test_a_flat_fold_is_still_no_surface_and_a_curved_mirror_is_one():
    flat = {"type": folds.MIRROR_TYPE, "front_z_mm": 0.0}
    curved = {**flat, "radius_mm": 100.0, "conic": 0.0}
    lens = {"type": "lens", "front_z_mm": 10.0}
    project = {"elements": [flat, curved, lens]}

    assert folds.without_flat_mirrors(project)["elements"] == [curved, lens]
    assert folds.first_element(project) is curved
    assert folds.project_mirrors(project) == [flat, curved]
    assert folds.first_element({"elements": [flat]}) is None
    assert math.isclose(compare_zemax.element_faces(curved)[0]["radius_mm"], -100.0)


def test_the_evaluation_plane_placement_refuses_a_curved_mirror_design():
    """Its thicknesses run backwards after the mirror, so z is not their sum (review of #373)."""
    from evaluation_tools.from_raycrafter import evaluation_plane_placement

    name = "curved_mirror_parabola_f5"
    project = load_json(design_file(name, ".raycrafter"))
    zmx_text = design_file(name, ".zmx").read_text()
    with pytest.raises(ValueError, match="folded"):
        evaluation_plane_placement.surface_z_mm(project, zmx_text)
