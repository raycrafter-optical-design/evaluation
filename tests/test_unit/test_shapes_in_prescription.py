"""Shapes the prescription comparison reads from Zemax's own output: off-axis parabolas
(raycrafter #376), cylinders and rectangular lenses (#365, #403) and obstructions (#374).

Each check uses a design's committed Zemax run, with ``system.json`` given the global vertices
and the saved file's shapes as ``Comparison`` gives them, and then a deliberately wrong project,
which must fail.
"""

import copy

import pytest
from raycrafter import Bench

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter import compare_zemax, folds, saved_shapes, scan_configurations
from evaluation_tools.from_zemax.zemax_settings import find_design
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.raycrafter_image_rows import divergence_rows
from evaluation_tools.pages.raycrafter_rows import is_unscored_sampling_warning


def project_and_system(name: str) -> tuple[dict, dict]:
    """A design's project, and its Zemax run's ``system.json`` as ``Comparison`` reads it."""
    design = find_design(name)
    folder = design / "Zemax_reference_output" / "as_exported"
    if not (folder / "system.json").exists():
        pytest.skip(f"Zemax has not been run on {name}")
    system = folds.with_global_vertices(load_json(folder / "system.json"), folder)
    system = saved_shapes.with_saved_shapes(system, folder)
    return load_json(design / f"{name}.raycrafter"), system


def matches(result: dict) -> bool:
    """Whether every worst difference of a prescription comparison is a match."""
    return (
        result["thickness_worst_difference_mm"] <= tolerances.PRESCRIPTION_LENGTH.match
        and result["semi_diameter_worst_difference_mm"] <= tolerances.PRESCRIPTION_LENGTH.match
        and result["curvature_worst_difference_per_mm"] <= tolerances.PRESCRIPTION_CURVATURE.match
    )


@pytest.mark.parametrize("name", ["oap_built_90deg", "oap_collimating_90deg"])
def test_an_off_axis_parabola_is_one_surface_with_the_path_s_distances(name):
    # Its breaks' thicknesses go to the parent's vertex plane and back; the path runs from P.
    project, system = project_and_system(name)
    result = compare_zemax.compare_prescription(project, system)
    assert len(result["surfaces"]) == 1
    assert matches(result)
    moved = copy.deepcopy(project)
    moved["image_z_mm"] += 1.0
    assert compare_zemax.compare_prescription(moved, system)["thickness_worst_difference_mm"] > 0.9


def test_an_off_axis_parabola_needs_zemax_s_global_vertices():
    project, system = project_and_system("oap_built_90deg")
    bare = {**system, "surfaces": [{**s, "global_vertex_mm": None} for s in system["surfaces"]]}
    with pytest.raises(ValueError, match="global vertices"):
        compare_zemax.compare_prescription(project, bare)


@pytest.mark.parametrize("name", ["obstruction_ideal_f5", "obstruction_decentred_after_fold"])
def test_an_obstruction_s_size_is_its_obscuration_s_radius(name):
    # Zemax's semi-diameter of an obstruction is worked out from the beam; OBSC holds its size.
    project, system = project_and_system(name)
    assert matches(compare_zemax.compare_prescription(project, system))
    wider = copy.deepcopy(project)
    obstruction = next(e for e in wider["elements"] if e["type"] == "obstruction")
    obstruction["diameter_mm"] += 2.0
    result = compare_zemax.compare_prescription(wider, system)
    assert result["semi_diameter_worst_difference_mm"] == pytest.approx(1.0)


def test_an_obstruction_first_on_the_bench_drops_the_stop_at_the_source():
    project, system = project_and_system("obstruction_ideal_f5")
    surfaces, _, _ = folds.straight_path(system, project)
    assert [surface["type"] for surface in surfaces] == ["Standard", "Paraxial"]


@pytest.mark.parametrize("name", ["cylinder_pcx", "cylinder_crossed_pair"])
def test_cylinders_and_their_rectangles_match_what_zemax_saved(name):
    project, system = project_and_system(name)
    assert matches(compare_zemax.compare_prescription(project, system))


def test_a_cylinder_turned_the_other_way_fails_on_its_x_section():
    # The crossed pair's second lens has its power in x, Zemax's radius of rotation (PARM 1).
    project, system = project_and_system("cylinder_crossed_pair")
    unturned = copy.deepcopy(project)
    unturned["elements"][1]["rotation_deg"] = 0.0
    result = compare_zemax.compare_prescription(unturned, system)
    assert result["curvature_worst_difference_per_mm"] == pytest.approx(1 / 25.840005486994688)


def test_a_rectangular_lens_is_measured_by_its_rectangle():
    project, system = project_and_system("cylinder_pcx")
    narrower = copy.deepcopy(project)
    narrower["elements"][0]["rectangle_mm"] = [25.4, 20.4]
    result = compare_zemax.compare_prescription(narrower, system)
    assert result["semi_diameter_worst_difference_mm"] == pytest.approx(2.5)


def test_a_rectangular_aperture_and_window_are_surfaces_measured_by_their_rectangles():
    # They have no diameter in the project (raycrafter #23): the aperture was taken for an open
    # one and left out, and the window could not be read.
    folder = find_design("rectangular_aperture_and_block")
    project = load_json(folder / "rectangular_aperture_and_block.raycrafter")
    aperture, front, back, lens = compare_zemax.project_surfaces(project)
    assert aperture["rectangle_half_mm"] == [10.0, 6.0]
    assert front["rectangle_half_mm"] == back["rectangle_half_mm"] == [7.0, 12.5]
    assert [each["semi_diameter_mm"] for each in (aperture, front, back)] == [None] * 3
    assert lens["semi_diameter_mm"] == 25.0
    gaps_mm = [each["thickness_mm"] for each in (aperture, front, back, lens)]
    assert gaps_mm == pytest.approx([40.0, 25.0, 15.0, 100.0])


def test_rectangles_match_zemax_s_and_the_source_s_stop_is_left_out():
    project, system = project_and_system("rectangular_aperture_and_block")
    result = compare_zemax.compare_prescription(project, system)
    assert len(result["surfaces"]) == 4
    assert matches(result)
    turned = copy.deepcopy(project)
    turned["elements"][0]["rectangle_mm"] = [12.0, 20.0]
    result = compare_zemax.compare_prescription(turned, system)
    assert result["semi_diameter_worst_difference_mm"] == pytest.approx(4.0)


def test_the_saved_file_s_shapes_are_read_by_surface():
    text = "\n".join(
        [
            "SURF 2",
            "  TYPE TOROIDAL",
            "  PARM 1 0",
            "  SQAP 12.7 6.35 0",
            "SURF 4",
            "  TYPE TOROIDAL",
            "  PARM 1 25.84",
            "SURF 5",
            "  TYPE STANDARD",
            "  PARM 1 3.0",  # not a toroid: no radius of rotation
            "  OBSC 0 15 0",
        ]
    )
    assert saved_shapes.saved_shapes(text) == {
        2: {"x_radius_mm": None, "rectangle_half_mm": [12.7, 6.35]},
        4: {"x_radius_mm": 25.84},
        5: {"obscuration_radius_mm": 15.0},
    }


def test_a_divergence_of_rounding_matches_and_a_real_one_does_not():
    # oap_collimating_90deg: 2e-10 urad in RayCrafter against Zemax's 5e-8, both rounding.
    rounding = [{"field": 0.0, "divergence_urad": {"raycrafter": 2.0e-10, "zemax": 4.7e-8}}]
    assert divergence_rows(rounding)[0]["result"] == "match"
    real = [{"field": 0.0, "divergence_urad": {"raycrafter": 1.0, "zemax": 2.0}}]
    assert divergence_rows(real)[0]["result"] == "fail"


def test_a_wavefront_map_sampling_warning_counts_only_where_the_map_is_compared():
    warning = (
        "as_exported/field_+0_deg/wavefront_map: Zemax says 'Sampling too low, data inaccurate!'"
    )
    assert is_unscored_sampling_warning(warning, [{"field": 0.0}])
    compared = [{"field": 0.0, "rms_wavefront_waves_through": {"zemax": 0.1, "raycrafter": 0.1}}]
    assert not is_unscored_sampling_warning(warning, compared)
    assert not is_unscored_sampling_warning("as_exported: the aperture is not 10 mm", [])


def test_scanners_in_an_instrument_are_put_at_rest():
    # The scanner relay is an instrument (raycrafter #366): it is detached first.
    bench = Bench(empty=True)
    bench.load_project(find_design("scanner_relay_4f_ideal") / "scanner_relay_4f_ideal.raycrafter")
    stopped = scan_configurations.put_scanners_at_rest(bench)
    assert len(stopped) == 2
    assert all(not field.scan_angles_deg for field in bench.fields)


@pytest.mark.parametrize(
    "name", ["newtonian_200mm_f5_spider_0deg", "spider_bar_off_centre_ideal_f5"]
)
def test_an_obstruction_s_vanes_are_part_of_its_one_surface(name):
    # The export writes a body (OBSC) and its vanes (SPID) as two surfaces at no distance.
    project, system = project_and_system(name)
    assert matches(compare_zemax.compare_prescription(project, system))


def test_a_fan_along_a_vane_stopped_in_both_programs_is_left_out_not_failed():
    # newtonian_200mm_f5_spider_0deg: both fans on the axis lie along a vane at 0 degrees.
    from evaluation_tools.pages.raycrafter_image_rows import spot_rows

    path = (
        find_design("newtonian_200mm_f5_spider_0deg") / "raycrafter_analysis/zemax_comparison.json"
    )
    if not path.exists():
        pytest.skip("not compared yet")
    results = load_json(path)
    assert results["fields"][0]["ray_fans_stopped_in_both"] == ["tangential", "sagittal"]
    fan_row = next(r for r in spot_rows(results) if r["label"].startswith("Ray fans"))
    assert fan_row["result"] == "match"
    assert "not compared" in fan_row["note"]


@pytest.mark.parametrize(
    "name",
    [
        "partly_filled_stop_lens_back_face",
        "partly_filled_stop_aperture_in_front",
        "partly_filled_stop_aperture_behind",
    ],
)
def test_a_partly_filled_stop_is_its_filled_part_under_its_rim(name):
    # raycrafter #564: the export's DIAM is 0.6 of the rim and its CLAP the rim. The rim was
    # compared with the DIAM, a false Fail of 2 to 5 mm.
    project, system = project_and_system(name)
    assert matches(compare_zemax.compare_prescription(project, system))
    other_part = {**project, "stop_fill_fraction": 0.7}
    assert not matches(compare_zemax.compare_prescription(other_part, system))
    whole = {**project, "stop_fill_fraction": 1.0}
    assert not matches(compare_zemax.compare_prescription(whole, system))
    for size in ("semi_diameter_mm", "aperture_max_radius_mm"):
        altered = copy.deepcopy(system)
        for surface in altered["surfaces"]:
            if surface["is_stop"]:
                surface[size] += 0.1
        assert not matches(compare_zemax.compare_prescription(project, altered))
