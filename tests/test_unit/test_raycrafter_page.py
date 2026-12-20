"""Tests for comparing designs made in RayCrafter with Zemax, and their pages and cards."""

import numpy as np
import pytest

from evaluation_tools.designs import FROM_RAYCRAFTER, FROM_ZEMAX
from evaluation_tools.from_raycrafter.compare_zemax import (
    project_surfaces,
    rays_on_image,
)
from evaluation_tools.pages.landing import glance_row_html
from evaluation_tools.pages.raycrafter_image_rows import own_rays_note
from evaluation_tools.pages.raycrafter_page import verdict_rows
from evaluation_tools.pages.raycrafter_rows import relative_percent


def test_rays_ending_on_the_exit_pupil_are_carried_to_the_image():
    # A ray 10 mm in front of the image (Z = -10) at y = 1, heading up at slope 0.1.
    normal = 1 / np.sqrt(1.01)
    rays = {
        "X": np.array([0.0]),
        "Y": np.array([1.0]),
        "Z": np.array([-10.0]),
        "L": np.array([0.0]),
        "M": np.array([0.1 * normal]),
        "N": np.array([normal]),
    }
    x, y = rays_on_image(rays)
    assert x[0] == pytest.approx(0.0)
    assert y[0] == pytest.approx(2.0)


def lens(front_z_mm: float, flipped: bool) -> dict:
    """A singlet with different radii and conics on its two faces."""
    return {
        "front_z_mm": front_z_mm,
        "flipped": flipped,
        "part": {"clear_diameter_mm": 20.0},
        "surfaces": [
            {
                "radius_mm": 50.0,
                "thickness_after_mm": 4.0,
                "material_after": "N-BK7",
                "conic": -1.0,
            },
            {"radius_mm": -80.0, "thickness_after_mm": 0.0, "material_after": "air", "conic": 0.0},
        ],
    }


def test_a_flipped_lens_is_turned_round_with_the_gaps_between_elements():
    project = {"elements": [lens(10.0, True)], "image_z_mm": 100.0}
    first, second = project_surfaces(project)
    assert (first["radius_mm"], first["conic"], first["material"]) == (80.0, 0.0, "N-BK7")
    assert (second["radius_mm"], second["conic"], second["material"]) == (-50.0, -1.0, "")
    assert first["thickness_mm"] == 4.0
    assert second["thickness_mm"] == pytest.approx(100.0 - 14.0)
    assert first["semi_diameter_mm"] == 10.0


def test_perfect_spots_have_no_meaningful_ratio():
    pairs = [{"zemax": 4e-15, "raycrafter": 1.5e-14}, {"zemax": 2.0, "raycrafter": 2.02}]
    assert relative_percent(pairs) == pytest.approx(1.0)


def minimal_results(afocal: bool, warnings: list[str]) -> dict:
    """A comparison with one field, as compare_zemax writes it."""
    pair = {"zemax": 1.0, "raycrafter": 1.0}
    field = {
        "field": 0.0,
        "rays_compared": 13,
        "ray_position_worst_difference_mm": 0.0,
        "ray_slope_worst_difference": 0.0,
        "chief_ray_mm": {"zemax": 0.0, "raycrafter": 0.0},
        "strehl": {"declined": "too aberrated", "zemax": 0.0},
        "mtf": {"declined": "collimated"},
        "all_wavelengths_mtf": {"declined": "collimated"},
    }
    field |= (
        {"divergence_urad": pair}
        if afocal
        else {
            "rms_spot_mm": pair,
            "ray_fan_worst_difference_mm": 0.0,
            "through_focus": {"declined": "no focus"},
        }
    )
    first_order = {"angular_magnification": pair} if afocal else {"effective_focal_length_mm": pair}
    return {
        "zemax_warnings": warnings,
        "afocal": afocal,
        "field_unit": "deg",
        "fields": [field],
        "first_order": first_order,
        "prescription": {
            "surfaces": [{"type": "Standard"}],
            "glasses_agree": True,
            "curvature_worst_difference_per_mm": 0.0,
            "thickness_worst_difference_mm": 0.0,
            "conic_worst_difference": 0.0,
            "semi_diameter_worst_difference_mm": 0.0,
        },
    }


def test_the_exit_pupil_warning_is_explained_only_for_afocal_designs():
    warning = "as_exported field 2: operands and ray trace disagree on the chief ray: [...]"
    for afocal, expected in ((True, "match"), (False, "fail")):
        rows = verdict_rows(minimal_results(afocal, [warning]))
        assert rows[0]["result"] == expected


def test_what_raycrafter_declines_has_no_verdict_but_its_reason():
    rows = verdict_rows(minimal_results(False, []))
    strehl = next(row for row in rows if row["label"] == "Strehl ratio")
    assert strehl["result"] is None
    assert "too aberrated" in strehl["note"]


def test_rows_of_designs_made_in_raycrafter_show_only_raycrafter():
    design = {"title": "Lens", "summary": "A lens."}
    counts = {"match": 3, "partial": 1, "fail": 0}
    card = glance_row_html(
        {"design": design, "kind": FROM_RAYCRAFTER, "dir_name": "lens", "raycrafter_counts": counts}
    )
    assert "Optiland" not in card and "RayCrafter" in card and "href" in card
    waiting = glance_row_html({"design": design, "kind": FROM_RAYCRAFTER, "dir_name": "lens"})
    assert "href" not in waiting and "Zemax not run yet" in waiting
    from_zemax = glance_row_html(
        {"design": design, "kind": FROM_ZEMAX, "dir_name": "lens", "counts": counts}
    )
    assert "Optiland" in from_zemax
    # The counts are coloured as the chips are, and a zero is muted; the summary is in the row.
    assert '<span class="count ok">3 match</span>' in from_zemax
    assert '<span class="count warn">1 partial</span>' in from_zemax
    assert '<span class="count none">0 fail</span>' in from_zemax
    assert "A lens." in from_zemax


def test_rays_that_cannot_be_paired_are_said_so_and_not_scored():
    results = minimal_results(False, [])
    field = results["fields"][0]
    for key in ("rays_compared", "ray_position_worst_difference_mm", "ray_slope_worst_difference"):
        del field[key]
    field["rays_paired"] = False
    field["light_through"] = {
        "zemax_rays_through": 169,
        "zemax_rays_traced": 331,
        "raycrafter_pattern_rays_through": 61,
        "raycrafter_pattern_size": 127,
        "raycrafter_pattern_refitted": True,
        "zemax_share": {"estimate": 0.5625, "low": 0.4925, "high": 0.6425},
        "raycrafter_vignetting_share": 0.625,
    }
    rows = verdict_rows(results)
    unpaired = next(row for row in rows if row["label"] == "Rays at the image, ray by ray")
    assert unpaired["result"] is None
    assert "169 of 331" in unpaired["note"] and "RayCrafter 61 of 127" in unpaired["note"]
    assert not any("ray by ray: position" in row["label"] for row in rows)


def test_an_mtf_cutoff_of_the_whole_cone_fails_and_that_of_the_light_through_matches():
    results = minimal_results(False, [])
    curve = {"tangential": 0.0, "sagittal": 0.0, "frequencies_compared": 10}
    results["fields"][0]["mtf"] = curve | {"cutoff_per_mm": {"zemax": 348.0, "raycrafter": 441.0}}
    results["fields"][0]["all_wavelengths_mtf"] = curve | {
        "cutoff_per_mm": {"zemax": 348.0, "raycrafter": 343.0}
    }
    rows = verdict_rows(results)
    cutoffs = {row["label"]: row["result"] for row in rows if "cutoff" in row["label"]}
    assert cutoffs == {
        "MTF (one wavelength), cutoff frequency, every field": "fail",
        "MTF (all wavelengths), cutoff frequency, every field": "match",
    }


def test_only_an_mtf_sampling_warning_is_left_out_of_the_zemax_reads_row():
    mtf = "as_exported/field_0_deg/fft_mtf: Zemax says 'Sampling too low'"
    huygens = "as_exported/field_0_deg/huygens_psf: Zemax says 'Sampling too low'"

    rows = verdict_rows(minimal_results(False, [mtf, huygens]))

    assert rows[0]["result"] == "fail"
    assert "huygens_psf" in rows[0]["note"]
    assert "fft_mtf" not in rows[0]["note"]


def test_the_own_rays_note_says_which_pupil_pattern_the_fine_spot_used():
    field = {
        "field": 5.0,
        "rms_spot_mm": {"zemax": 1.0, "raycrafter": 1.5},
        "raycrafter_fine_rms_spot_mm": 1.2,
    }

    assert "30 x 64 quadrature" in own_rays_note(
        [field | {"raycrafter_fine_rms_pattern": "quadrature"}]
    )
    assert "400 points" in own_rays_note([field | {"raycrafter_fine_rms_pattern": "grid"}])
    # An analysis written before the pattern was recorded still gives a note, saying no pattern.
    assert "quadrature" not in own_rays_note([field])


def light_through(zemax_share: tuple[float, float], raycrafter_share: float) -> dict:
    """One field's light through, as compare_zemax writes it: Zemax's 331 rays (its share and the
    range its rings allow: low, high) and RayCrafter's vignetting share."""
    low, high = zemax_share
    return {
        "zemax_rays_through": 165,
        "zemax_rays_traced": 331,
        "raycrafter_pattern_rays_through": 64,
        "raycrafter_pattern_size": 127,
        "raycrafter_pattern_refitted": False,
        "zemax_share": {"estimate": (low + high) / 2, "low": low, "high": high},
        "raycrafter_vignetting_share": raycrafter_share,
    }


def share_row_of(results: dict) -> dict:
    return next(
        row for row in verdict_rows(results) if row["label"].startswith("Share of the pupil's rays")
    )


def unpaired_results(light: dict) -> dict:
    results = minimal_results(False, [])
    field = results["fields"][0]
    field["rays_paired"] = False
    for key in ("rays_compared", "ray_position_worst_difference_mm", "ray_slope_worst_difference"):
        del field[key]
    field["light_through"] = light
    return results


def test_an_aperture_that_raycrafter_lacks_fails_even_where_rays_are_not_paired():
    # Half of Zemax's light is stopped (to within its rings), none of RayCrafter's.
    assert share_row_of(unpaired_results(light_through((0.45, 0.55), 1.0)))["result"] == "fail"


def test_a_share_anywhere_in_the_range_zemaxs_rings_allow_matches():
    # evaluation #59: cut_cone_object_point, Zemax's 10 rings allow 49 % to 64 %; the counts of
    # the two patterns (51.1 and 48.0 %) were a 3 point difference and only a partial match.
    row = share_row_of(unpaired_results(light_through((0.4925, 0.6425), 0.625)))
    assert row["result"] == "match"
    assert row["difference"].startswith("0 ")


def test_a_share_just_outside_the_range_is_not_a_match():
    row = share_row_of(unpaired_results(light_through((0.49, 0.64), 0.65)))  # 1 point outside
    assert row["result"] == "partial"
    assert share_row_of(unpaired_results(light_through((0.49, 0.64), 0.70)))["result"] == "fail"


def test_fields_that_pair_are_scored_when_another_field_does_not():
    results = minimal_results(False, [])
    paired = results["fields"][0]
    paired["ray_position_worst_difference_mm"] = 0.5  # fails, and must be seen to
    unpaired = dict(paired) | {"field": 5.0, "rays_paired": False}
    for key in ("rays_compared", "ray_position_worst_difference_mm", "ray_slope_worst_difference"):
        del unpaired[key]
    unpaired["light_through"] = light_through((0.49, 0.64), 0.55)
    results["fields"].append(unpaired)
    rows = verdict_rows(results)
    labels = {row["label"]: row["result"] for row in rows}
    assert labels["Rays at the image, ray by ray: position"] == "fail"
    assert labels["Rays at the image, ray by ray"] is None  # the unpaired field, not compared


def test_stopped_rays_of_unpaired_fields_are_scored_at_zemax_pupil_points():
    # Where RayCrafter has refitted its pattern to the opening the rays do not pair, but its rays
    # launched at Zemax's pupil points can be counted against Zemax's own: the row must show
    # (raycrafter #294, the Cousa's back aperture) and score the points that only one stops.
    from evaluation_tools.pages.raycrafter_rows import stopped_rows

    def field(disagree: int) -> dict:
        return {
            "rays_paired": False,
            "rays_stopped": {"raycrafter": 19, "zemax_all_traced": 19},
            "light_through": {"zemax_rays_traced": 331},
            "raycrafter_at_zemax_pupil_points": {"rays_through": 312, "disagree": disagree},
        }

    (match,) = stopped_rows([field(0)])
    assert match["result"] == "match" and "19 / 19 of 331" in match["note"]
    (fail,) = stopped_rows([field(19)])
    assert fail["result"] == "fail"
    no_points = field(0)
    del no_points["raycrafter_at_zemax_pupil_points"]
    assert stopped_rows([no_points]) == []  # nothing to count the unpaired field with


def test_a_stopped_field_without_a_wavefront_map_is_named():
    # evaluation #72: where Zemax made no Wavefront Map at a field with rays stopped, its RMS
    # operand (which counts the stopped rays) is all there is, and the row says so.
    from evaluation_tools.pages.raycrafter_image_rows import wavefront_rows

    def field(name: float, mapped: bool) -> dict:
        entry = {
            "field": name,
            "rays_stopped": {"zemax_all_traced": 3, "raycrafter": 2},
            "rms_wavefront_waves": {"zemax": 0.30, "raycrafter": 0.333},
            "strehl": {"not_run": "no"},
        }
        if mapped:
            entry["rms_wavefront_waves_through"] = {"zemax": 0.332, "raycrafter": 0.333}
        return entry

    results = {
        "fields": [field(0.0, True), field(1.0, False)],
        "prescription": [],
        "field_unit": "deg",
    }
    (row,) = [r for r in wavefront_rows(results) if r["label"] == "RMS wavefront, every field"]
    assert "Wavefront Map" in row["note"] and "At 1," in row["note"]
    assert row["result"] == "fail"  # the operand's 0.30 against 0.333 at the unmapped field


def test_a_wavefront_raycrafter_declines_is_said_not_dropped():
    # A field whose RMS wavefront RayCrafter declines (oap_stop_filled_collimating: "the output
    # is collimated") is counted and its reason given, not left out of the row in silence; with
    # no field given, the row is "not compared".
    from evaluation_tools.pages.raycrafter_image_rows import wavefront_rows

    reason = "No diffraction image: the output is collimated"

    def field(name: float, declined: bool) -> dict:
        wavefront = (
            {"zemax": 15.3, "declined": reason} if declined else {"zemax": 0.30, "raycrafter": 0.30}
        )
        return {"field": name, "rms_wavefront_waves": wavefront, "strehl": {"not_run": "no"}}

    def wavefront_row(fields: list[dict]) -> dict:
        results = {"fields": fields, "prescription": [], "field_unit": "deg"}
        (row,) = [r for r in wavefront_rows(results) if r["label"] == "RMS wavefront, every field"]
        return row

    some = wavefront_row([field(0.0, False), field(1.0, True)])
    assert some["result"] == "match" and "gives none for 1 of 2" in some["note"]
    assert reason in some["note"]
    none = wavefront_row([field(0.0, True), field(1.0, True)])
    assert none["result"] is None and "gives none for 2 of 2" in none["note"]


@pytest.mark.parametrize("module_name", ["sct_designs", "refractor_designs", "hubble_designs"])
def test_a_telescope_design_has_only_its_own_fields(module_name):
    # Placing a telescope gives it fields of its own (raycrafter #459, an edge field): a design
    # keeps only those it was run in Zemax with, or its Seidel sums (scaled to the largest field)
    # are of another field (sct_8in_flat_secondary's S_II, mirrors, 5 times Zemax's).
    import importlib

    module = importlib.import_module(f"evaluation_tools.from_raycrafter.{module_name}")
    designs = getattr(
        module,
        {
            "sct_designs": "TELESCOPES",
            "refractor_designs": "REFRACTORS",
            "hubble_designs": "TELESCOPES",
        }[module_name],
    )
    bench = module.build(designs[0])
    angles = sorted({round(field.angle_deg, 9) for field in bench.fields})
    assert angles == sorted({round(angle, 9) for angle in module.FIELD_ANGLES_DEG})


def test_the_findings_of_a_page_keep_their_links():
    # design.json's findings, like its lede, are the design's own HTML: a link to an issue must
    # be a link, not its escaped text
    from evaluation_tools.pages.raycrafter_sections import not_working_html

    link = '<a href="https://github.com/raycrafter-optical-design/raycrafter/issues/217">#217</a>'
    failing = [{"label": "Row", "difference": "1", "note": "", "result": "fail"}]
    box = not_working_html({"findings": [f"See {link}."]}, failing)
    assert link in box and "&lt;a" not in box
