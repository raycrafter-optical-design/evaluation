"""Tests for comparing RayCrafter's import of a galvo scan with Zemax's configurations."""

import json
import math
from types import SimpleNamespace

import numpy as np
import pytest

from evaluation_tools.from_zemax import compare_raycrafter
from evaluation_tools.pages.zemax_run_raycrafter import authored_galvo_rows


def stub_bench(
    beam_angles_deg: list[float], chief_y_mm: list[float], chief_x_mm: list[float] | None = None
) -> SimpleNamespace:
    """A bench whose beams are given in no particular order, as RayCrafter may list them."""
    chief_x_mm = chief_x_mm or [0.0] * len(chief_y_mm)
    return SimpleNamespace(
        fields=[SimpleNamespace(angle_deg=angle) for angle in beam_angles_deg],
        summary=lambda: SimpleNamespace(
            chief_ray_image_mm=list(zip(chief_x_mm, chief_y_mm)),
            rms_spot_radius_um=[abs(y) for y in chief_y_mm],  # a number to tell beams apart
        ),
        psf=lambda index: SimpleNamespace(rms_wavefront_waves=0.05),
    )


def zemax_configurations(monkeypatch: pytest.MonkeyPatch, rows: list[dict]) -> None:
    """Have the comparison read these rows as Zemax's ``configurations.csv``."""
    monkeypatch.setattr(compare_raycrafter.zemax, "read_table", lambda path: rows)
    monkeypatch.setattr(compare_raycrafter.zemax, "reference_folder", lambda design_dir: design_dir)


def configuration(angle: float, chief_y_mm: float, chief_x_mm: float = 0.0) -> dict:
    """One row of Zemax's ``configurations.csv``: a galvo angle and where its chief ray lands."""
    return {
        "galvo_angle_deg": angle,
        "chief_x_mm": chief_x_mm,
        "chief_y_mm": chief_y_mm,
        "rms_spot_centroid_mm": abs(chief_y_mm) / 1000,
        "rms_wavefront_centroid_waves": 0.05,
    }


def test_each_galvo_angle_is_paired_with_the_beam_in_the_same_order(monkeypatch, tmp_path):
    # RayCrafter lists its beams in no order; the file repeats one angle (the first is Zemax's).
    zemax_configurations(
        monkeypatch,
        [configuration(7.0, 17.0), configuration(-8.0, -19.4), configuration(8.0, 19.4)]
        + [configuration(-7.0, -17.0), configuration(7.0, 99.0)],
    )
    bench = stub_bench([11.3, -11.3, 9.9, -9.9], [19.4, -19.4, 17.0, -17.0])

    result = compare_raycrafter.compare_authored_galvo(bench, tmp_path)

    positions = [row["chief_position_mm"] for row in result["angles"]]
    assert [row["galvo_angle_deg"] for row in result["angles"]] == [-8.0, -7.0, 7.0, 8.0]
    assert all(pair["zemax"] == pair["raycrafter"] for pair in positions)


def test_a_scan_turned_the_other_way_is_not_paired_round_to_fit(monkeypatch, tmp_path):
    # Zemax's galvo at +8 deg sends the beam below the axis, RayCrafter's highest beam above
    # it. Distances from the axis agree either way, so turning the pairing round would hide it.
    zemax_configurations(monkeypatch, [configuration(-8.0, 19.4), configuration(8.0, -19.4)])
    result = compare_raycrafter.compare_authored_galvo(
        stub_bench([-11.3, 11.3], [-19.4, 19.4]), tmp_path
    )
    assert "other side of the axis" in result["not_compared"]


def test_a_scan_in_x_is_checked_along_x(monkeypatch, tmp_path):
    zemax_configurations(
        monkeypatch, [configuration(-8.0, 1e-13, -19.4), configuration(8.0, -1e-13, 19.4)]
    )
    turned = stub_bench([-11.3, 11.3], [0.0, 0.0], [19.4, -19.4])
    assert "not_compared" in compare_raycrafter.compare_authored_galvo(turned, tmp_path)
    same = stub_bench([-11.3, 11.3], [0.0, 0.0], [-19.4, 19.4])
    assert "angles" in compare_raycrafter.compare_authored_galvo(same, tmp_path)


def test_a_lost_bow_of_the_scan_line_fails_though_distances_match():
    # twinkle_scan_lens: Zemax's chief ray at -8 deg lands at x = -1.92 mm, RayCrafter's on the
    # y axis at the same distance from the axis.
    distance = math.hypot(1.92, 19.3)
    angle = {
        "chief_distance_from_axis_mm": {"raycrafter": distance, "zemax": distance},
        "chief_position_mm": {"raycrafter": [0.0, -distance], "zemax": [-1.92, -19.3]},
        "rms_spot_mm": {"raycrafter": 0.01, "zemax": 0.01},
        "rms_wavefront_waves": {"raycrafter": 0.05, "zemax": 0.05},
    }
    rows = authored_galvo_rows(
        {"as_authored_import_refused": "", "as_authored": {"angles": [angle]}}
    )
    results = {row["label"].split(": ")[-1]: row["result"] for row in rows}
    assert results["distance of the chief ray from the axis"] == "match"
    assert results["where the chief ray lands (x and y)"] == "fail"


def test_a_failure_while_comparing_the_scan_is_a_failing_row(monkeypatch, tmp_path):
    # Any error in the comparison is recorded, so the rest of the analysis still runs.
    (tmp_path / "file.zmx").write_text("")

    class LoadingBench:
        def load_zmx(self, path):
            return ["a note"]

    def broken(bench, design_dir):
        raise RuntimeError("no PSF for a tilted beam")

    monkeypatch.setattr(compare_raycrafter, "Bench", lambda empty: LoadingBench())
    monkeypatch.setattr(compare_raycrafter, "compare_authored_galvo", broken)
    results = compare_raycrafter.authored_galvo_results(tmp_path)
    assert results["as_authored_import_refused"] == ""
    assert "no PSF for a tilted beam" in results["as_authored"]["not_compared"]
    (row,) = authored_galvo_rows(results)
    assert row["result"] == "fail"


def test_beams_that_cannot_be_paired_are_a_failing_row(monkeypatch, tmp_path):
    zemax_configurations(monkeypatch, [configuration(-8.0, 19.4), configuration(8.0, -19.4)])
    result = compare_raycrafter.compare_authored_galvo(stub_bench([1.0], [5.0]), tmp_path)
    assert "cannot be paired" in result["not_compared"]
    (row,) = authored_galvo_rows({"as_authored_import_refused": "", "as_authored": result})
    assert row["result"] == "fail"


def test_the_galvo_scan_as_authored_is_scored_and_a_refusal_fails():
    angle = {
        "chief_distance_from_axis_mm": {"raycrafter": 1.0, "zemax": 1.0},
        "rms_spot_mm": {"raycrafter": 0.02, "zemax": 0.01},  # twice Zemax's
        "rms_wavefront_waves": {"raycrafter": 0.05, "zemax": 0.05},
    }
    rows = authored_galvo_rows(
        {"as_authored_import_refused": "", "as_authored": {"angles": [angle]}}
    )
    assert [row["label"].split(":")[0] for row in rows] == ["As authored"] * 3
    assert [row["result"] for row in rows] == ["match", "fail", "match"]

    (refused,) = authored_galvo_rows({"as_authored_import_refused": "a tilted galvo"})
    assert refused["result"] == "fail" and refused["difference"] == "refused"
    assert authored_galvo_rows({}) == []


def test_angles_with_no_chief_ray_fail_and_the_rest_still_show():
    # twinkle_excitation: RayCrafter gives no chief ray at -10 and +10 deg; the page said "none mm".
    def angle(degrees, ours_mm):
        return {
            "galvo_angle_deg": degrees,
            "chief_distance_from_axis_mm": {"raycrafter": ours_mm, "zemax": 0.3},
            "chief_position_mm": {"raycrafter": [0.0, ours_mm], "zemax": [0.0, 0.3]},
            "rms_spot_mm": {"raycrafter": 0.01, "zemax": 0.01},
            "rms_wavefront_waves": {"raycrafter": 0.05, "zemax": 0.05},
        }

    angles = [angle(-10.0, math.nan), angle(0.0, 0.3008), angle(10.0, math.nan)]
    rows = authored_galvo_rows(
        {"as_authored_import_refused": "", "as_authored": {"angles": angles}}
    )
    chief = [row for row in rows if "chief ray" in row["label"]]
    assert len(chief) == 2
    for row in chief:
        assert row["result"] == "fail"
        assert "none" not in row["difference"] and "0.0008" in row["difference"]
        assert "-10, 10 degrees" in row["note"]
    assert all("curved" not in row["note"] for row in rows)  # this design has no curved image


def test_a_design_with_only_the_authored_scan_records_a_refusal(monkeypatch, tmp_path):
    # With no field system, the file is opened only where a refusal becomes a Fail row.
    monkeypatch.setattr(compare_raycrafter.zemax, "reference_folder", lambda design_dir: tmp_path)
    (tmp_path / compare_raycrafter.AUTHORED_GALVO_SYSTEM).mkdir()
    (tmp_path / "zemax_analyses.json").write_text('{"as_authored": {}}')
    (tmp_path / "file.zmx").write_text("")
    monkeypatch.setattr(
        compare_raycrafter, "system_of", lambda design_dir: "field_sweep_flat_image"
    )
    monkeypatch.setattr(compare_raycrafter, "versions", lambda: {})

    def refuse(design_dir, system=None):
        raise ValueError("a tilted galvo")

    class RefusingBench:
        def load_zmx(self, path):
            raise ValueError("a tilted galvo")

    monkeypatch.setattr(compare_raycrafter, "open_bench", refuse)
    monkeypatch.setattr(compare_raycrafter, "Bench", lambda empty: RefusingBench())
    compare_raycrafter.main(tmp_path)
    written = json.loads((tmp_path / "raycrafter_analysis" / "zemax_comparison.json").read_text())
    assert written["as_authored_import_refused"] == "a tilted galvo"


def planned_design(tmp_path, settings):
    """A design folder with these Zemax settings and a file, no Zemax output."""
    (tmp_path / "zemax_analyses.json").write_text(json.dumps(settings))
    (tmp_path / "file.zmx").write_text("")
    return tmp_path


@pytest.mark.parametrize(
    "planned", ["field_sweep_flat_image", "as_authored", "as_authored_flat_image"]
)
def test_a_planned_field_sweep_or_galvo_scan_is_not_compared_on_the_file_as_authored(
    monkeypatch, tmp_path, planned
):
    # Decided from the settings, so a design Zemax has not been run on yet is not refused early
    # on a file its planned load may open (evaluation #198).
    settings = {
        "field_sweep": {"also_flat_image": True},
        "as_authored": {"also_flat_image": True},
    }
    settings = {key: value for key, value in settings.items() if planned.startswith(key)}
    design = planned_design(tmp_path, settings)

    def refuse(design_dir, system=None):
        raise ValueError("would refuse")

    monkeypatch.setattr(compare_raycrafter, "import_system", refuse)
    assert not compare_raycrafter.compared_on_file_as_authored(design)
    assert compare_raycrafter.refusal_of_file_as_authored(design) == ""


def test_a_design_with_its_own_fields_is_compared_on_the_file_as_authored(tmp_path):
    design = planned_design(tmp_path, {"own_fields": {}})
    assert compare_raycrafter.compared_on_file_as_authored(design)


def test_only_the_imports_refusal_is_a_refusal_not_an_adjustment_error(monkeypatch, tmp_path):
    design = planned_design(tmp_path, {"own_fields": {}})
    (design / compare_raycrafter.SETTINGS_FILE).write_text(
        json.dumps({"paraxial_lens_diameter_mm": {"value": 10, "why": "test"}})
    )

    class LoadedBench:
        def load_zmx(self, path):
            return ["a note"]

    def broken_adjustment(bench, diameter_mm):
        raise ValueError("the adjustment broke")

    monkeypatch.setattr(compare_raycrafter, "Bench", lambda empty: LoadedBench())
    monkeypatch.setattr(compare_raycrafter, "widen_paraxial_lenses", broken_adjustment)

    # The import loads, so there is no refusal and the bench is kept for the comparison ...
    refusal, imported = compare_raycrafter.import_file_as_authored(design)
    assert refusal == "" and imported[1] == ["a note"]
    # ... and the error of the adjustment step surfaces as an error, not as a refusal.
    with pytest.raises(ValueError, match="the adjustment broke"):
        compare_raycrafter.open_bench(design, imported=imported)
    (compare_raycrafter.zemax.reference_folder(design) / "own_fields").mkdir(parents=True)
    with pytest.raises(ValueError, match="the adjustment broke"):
        compare_raycrafter.main(design)


def test_wavelengths_are_matched_to_within_rounding():
    # RayCrafter keeps 587.562 nm for Zemax's 587.5618.
    assert compare_raycrafter.nearest_row([486.133, 587.562, 656.273], 587.5618) == 1
    with pytest.raises(ValueError):
        compare_raycrafter.nearest_row([486.133, 656.273], 587.5618)


def test_the_nearest_field_is_taken_and_a_far_one_refused():
    # US005899585_Example01P: real image heights give 38.306 deg in RayCrafter, 38.298 in Zemax.
    def beam(angle_deg, wavelength_nm):
        return SimpleNamespace(angle_deg=angle_deg, wavelength_nm=wavelength_nm)

    bench = SimpleNamespace(fields=[beam(0.0, 587.562), beam(38.306, 587.562), beam(0.0, 486.133)])
    assert compare_raycrafter.field_index(bench, 38.298, 587.5618, within_deg=0.1) == 1
    with pytest.raises(ValueError):
        compare_raycrafter.field_index(bench, 30.0, 587.5618, within_deg=0.1)
    with pytest.raises(ValueError):  # fields in degrees must be RayCrafter's exactly
        compare_raycrafter.field_index(bench, 38.298, 587.5618)


def test_a_vignetted_fan_is_interpolated_where_no_pupil_point_is_shared():
    # US08964096-2 at 16 deg: Zemax samples only the open part of the pupil, at its own points.
    ours_pupil = np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
    ours_mm = 0.001 * ours_pupil
    theirs_pupil = np.array([-0.92, -0.3, 0.3, 0.92])
    theirs_um = theirs_pupil  # the same line, in um
    ours, theirs = compare_raycrafter.shared_pupil_fan(ours_pupil, ours_mm, theirs_pupil, theirs_um)
    assert len(ours) == 3  # -0.5, 0 and 0.5 lie inside Zemax's range
    assert np.allclose(ours, theirs)


def test_one_shared_pupil_point_does_not_decide_the_fan():
    # Zemax's vignetted fan happens to start at -1.0, RayCrafter's first point: one point shared.
    ours_pupil = np.linspace(-1, 1, 9)
    ours_mm = 0.001 * ours_pupil
    theirs_pupil = np.array([-1.0, -0.6, -0.2, 0.2, 0.6])
    ours, theirs = compare_raycrafter.shared_pupil_fan(
        ours_pupil, ours_mm, theirs_pupil, theirs_pupil
    )
    assert len(ours) > 1 and np.allclose(ours, theirs)


def test_rays_in_one_program_only_are_counted():
    # RayCrafter has rays over the whole pupil; Zemax's are vignetted above 0.6 and in a gap.
    ours_pupil = np.linspace(-1, 1, 11)
    ours_mm = 0.001 * ours_pupil
    # Zemax writes every pupil point and leaves the error blank (NaN) where a ray is stopped.
    theirs_pupil = np.linspace(-1, 1, 11)
    theirs_um = np.where((theirs_pupil > -0.7) & (theirs_pupil < 0.1), np.nan, theirs_pupil)
    theirs_um[theirs_pupil > 0.7] = np.nan  # traced: -1, -0.8, 0.2, 0.4, 0.6 (and nothing between)
    percent = compare_raycrafter.one_program_percent(ours_pupil, ours_mm, theirs_pupil, theirs_um)
    assert percent > 0
    every = np.linspace(-1, 1, 21)
    assert compare_raycrafter.one_program_percent(ours_pupil, ours_mm, every, every) == 0.0
    # One missing point (the centre of a carried-on fan) is not vignetting.
    no_centre = np.delete(every, 10)
    assert compare_raycrafter.one_program_percent(ours_pupil, ours_mm, no_centre, no_centre) == 0.0


def test_a_fan_zemax_stops_entirely_pairs_nothing():
    # twinkle_collection at 12 deg: every point of Zemax's fan is blank.
    pupil = np.linspace(-1, 1, 5)
    ours, theirs = compare_raycrafter.shared_pupil_fan(pupil, pupil, pupil, np.full(5, np.nan))
    assert ours.size == 0 and theirs.size == 0


def test_only_angles_where_zemax_stops_rays_take_its_listings(tmp_path):
    # twinkle_excitation: the 2 mm aperture stops rays at every angle; the scan lens, at none.
    path = tmp_path / "rays_at_image.csv"
    path.write_text(
        "configuration,galvo_angle_deg,vignetteCode,ErrorCode\n"
        "1,-2.0,0,0\n1,-2.0,1,0\n2,0.0,0,0\n2,0.0,0,0\n3,2.0,0,\n"
    )
    assert compare_raycrafter.angles_with_stopped_rays(path) == {-2.0}
    assert compare_raycrafter.angles_with_stopped_rays(tmp_path / "missing.csv") == set()


def test_galvo_rows_say_when_zemax_numbers_are_its_listings():
    # twinkle_excitation: Zemax's RMS spot and wavefront from its Spot Diagram and Wavefront Map,
    # made at every other angle only; the row says so, and how many angles it compares.
    def angle(degrees, zemax_spot_mm):
        return {
            "galvo_angle_deg": degrees,
            "chief_distance_from_axis_mm": {"raycrafter": 0.3, "zemax": 0.3},
            "rms_spot_mm": {"raycrafter": 0.01, "zemax": zemax_spot_mm},
            "rms_wavefront_waves": {"raycrafter": 0.05, "zemax": zemax_spot_mm * 5},
            "zemax_from_listings": True,
        }

    angles = [angle(-1.0, math.nan), angle(0.0, 0.01), angle(1.0, math.nan)]
    rows = authored_galvo_rows({"as_authored": {"angles": angles}})
    noted = {row["label"]: row["note"] for row in rows if "Zemax's" in row["note"]}
    assert set(noted) == {
        "As authored: galvo scan: RMS spot",
        "As authored: galvo scan: RMS wavefront",
    }
    assert all("Compared at 1 of 3 angles" in note for note in noted.values())


# ---------------------------------------------------------------- field curvature sign ---
def system_with_mirrors(count: int) -> dict:
    """The part of Zemax's ``system.json`` that gives the mirror parity."""
    surfaces = [{"material": "MIRROR"}] * count + [{"material": ""}]
    return {"surfaces": surfaces}


@pytest.mark.parametrize("mirrors, sign", [(0, 1), (1, -1), (2, 1), (3, -1)])
def test_zemax_field_curvature_is_turned_only_after_an_odd_number_of_mirrors(mirrors, sign):
    # paraxial_excitation_chamber (no mirror): -0.0843 mm in both programs, read as 0.169 when
    # the sign was turned for every design. TWINKLE (one mirror) needs it.
    assert compare_raycrafter.field_curvature_sign(system_with_mirrors(mirrors)) == sign


# ------------------------------------------------------------ chief ray blocked in both ---
def galvo_angle(angle: float, raycrafter_distance: float, zemax_blocks: bool) -> dict:
    """One galvo angle of the results, matching to the micrometre where RayCrafter has a ray."""
    return {
        "galvo_angle_deg": angle,
        "zemax_blocks_chief_ray": zemax_blocks,
        "chief_distance_from_axis_mm": {"raycrafter": raycrafter_distance, "zemax": 0.46},
        "chief_position_mm": {"raycrafter": [0.0, -0.46], "zemax": [0.0, -0.46]},
        "rms_spot_mm": {"raycrafter": 0.01, "zemax": 0.01},
        "rms_wavefront_waves": {"raycrafter": 0.05, "zemax": 0.05},
    }


def chief_rows(angles: list[dict]) -> list[dict]:
    rows = authored_galvo_rows(
        {"as_authored_import_refused": "", "as_authored": {"angles": angles}}
    )
    return [row for row in rows if "chief ray" in row["label"]]


def test_an_angle_blocked_in_both_programs_is_left_out_and_said_so():
    angles = [
        galvo_angle(-10.0, math.nan, True),
        galvo_angle(0.0, 0.46, False),
        galvo_angle(10.0, math.nan, True),
    ]
    rows = chief_rows(angles)
    assert len(rows) == 2
    for row in rows:
        assert row["result"] == "match"
        assert "±10°: both programs block the chief ray" in row["note"]
        assert "left out" in row["note"]


def test_an_angle_blocked_in_one_program_only_stays_a_failure():
    missing_in_raycrafter = [galvo_angle(0.0, 0.46, False), galvo_angle(10.0, math.nan, False)]
    assert {row["result"] for row in chief_rows(missing_in_raycrafter)} == {"fail"}
    blocked_in_zemax = [galvo_angle(0.0, 0.46, False), galvo_angle(10.0, 0.46, True)]
    assert {row["result"] for row in chief_rows(blocked_in_zemax)} == {"fail"}


def test_a_field_sweep_leaves_out_fields_blocked_in_both_and_fails_on_one():
    from evaluation_tools.pages.zemax_run_raycrafter import chief_ray_at_image_row

    summary = SimpleNamespace(chief_ray_image_mm=[(0.0, 1.0), (0.0, math.nan), (0.0, 3.0)])
    numbers = [
        {"field": f, "field_y_deg": f, "chief_y_mm": h} for f, h in ((1, 1.0), (2, 2.0), (3, 3.0))
    ]
    unblocked = {"px": np.array([0.0]), "py": np.array([0.0]), "vignetteCode": np.array([0.0])}
    blocked = {**unblocked, "vignetteCode": np.array([1.0])}

    def compared(rays: dict) -> dict:
        found = compare_raycrafter.chief_ray_comparison(summary, [0, 1, 2], numbers, rays, "deg")
        return chief_ray_at_image_row({**found, "field_unit": "deg"})

    both = compared({1: unblocked, 2: blocked, 3: unblocked})
    assert both["result"] == "match" and "left out" in both["note"]
    one = compared({1: unblocked, 2: unblocked, 3: unblocked})
    assert one["result"] == "fail"


def test_only_the_chief_ray_of_each_angle_counts_as_blocked(monkeypatch, tmp_path):
    def ray(angle, px, py, code):
        return {"galvo_angle_deg": angle, "px": px, "py": py, "vignetteCode": code, "ErrorCode": 0}

    rows = [ray(10.0, 0.0, 0.0, 1.0), ray(5.0, 0.0, 0.0, 0.0), ray(5.0, 0.1, 0.0, 1.0)]
    monkeypatch.setattr(compare_raycrafter.zemax, "read_table", lambda path: rows)
    (tmp_path / "rays.csv").write_text("")
    assert compare_raycrafter.angles_with_blocked_chief_ray(tmp_path / "rays.csv") == {10.0}


def test_the_image_surfaces_own_aperture_stops_the_rays_farthest_from_the_axis():
    # twinkle_collection: rays_at_image.csv lacks the image surface's 2.5 mm aperture, which
    # surfaces.csv counts, so the surplus rays through are the outermost.
    radius = np.array([0.5, 1.0, 2.0, 2.4, 2.6, 3.0])
    rays = {"X": radius, "Y": np.zeros(6)}
    through = np.array([True, True, True, True, True, False])
    kept, aperture_mm = compare_raycrafter.through_image_aperture(rays, through, counted=4)
    assert kept.tolist() == [True, True, True, True, False, False]
    assert aperture_mm == pytest.approx(2.5)
    same, none = compare_raycrafter.through_image_aperture(rays, through, counted=5)
    assert same is through and none is None
    # Every ray stopped at the image surface: nothing through, and no radius between two rays.
    stopped, no_radius = compare_raycrafter.through_image_aperture(rays, through, counted=0)
    assert not stopped.any() and no_radius is None


def test_f_number_is_zemax_working_where_ray_aiming_is_real():
    from evaluation_tools.from_zemax.compare_raycrafter import zemax_f_number

    numbers = {"image_space_f_number": 3.389, "working_f_number": 3.452}
    interior_stop = {"ray_aiming": "Real", "surfaces": [{"surface": 11, "is_stop": True}]}
    real = zemax_f_number(interior_stop, numbers, 3.457)
    assert real["zemax"] == 3.452
    assert real["zemax_basis"] == "working"
    assert real["zemax_image_space"] == 3.389
    off = zemax_f_number({**interior_stop, "ray_aiming": "Off"}, numbers, 3.457)
    assert off["zemax"] == 3.389
    assert off["zemax_basis"] == "image_space"
    front_stop = {"ray_aiming": "Real", "surfaces": [{"surface": 1, "is_stop": True}]}
    assert zemax_f_number(front_stop, numbers, 3.457)["zemax"] == 3.389
    assert zemax_f_number({}, {"image_space_f_number": 2.0}, 2.0)["zemax"] == 2.0


def design_with_zemax_output(tmp_path, *, with_strehl: bool):
    """A design folder whose Zemax run has one field's wavefront map (and a Huygens PSF if asked)."""
    folder = tmp_path / "Zemax_reference_output" / "own_fields"
    (folder / "field_+0_deg").mkdir(parents=True)
    if with_strehl:
        (folder / "field_+0_deg" / "huygens_psf.txt").write_text("Strehl ratio: 0.5\n")
    return tmp_path


def psf_bench(rms_waves: float | None) -> SimpleNamespace:
    """A bench that declines the PSF and gives only the RMS wavefront (or none)."""
    return SimpleNamespace(
        psf=lambda index: SimpleNamespace(
            rms_wavefront_waves=rms_waves, unavailable_reason="No diffraction image: far from focus"
        )
    )


@pytest.mark.parametrize(
    ("rms_waves", "zemax_made_psf", "given"),
    [
        (7.6, False, True),  # PSF declined, RMS given, Zemax made no PSF: compare the RMS
        (7.6, True, False),  # Zemax made a Huygens PSF: the refusal is a Fail row
        (None, False, False),  # no RMS either
        (math.nan, False, False),
    ],
)
def test_a_psf_refusal_is_not_no_wavefront_where_the_rms_is_given(
    tmp_path, rms_waves, zemax_made_psf, given
):
    design = design_with_zemax_output(tmp_path, with_strehl=zemax_made_psf)

    found = compare_raycrafter.rms_wavefront_is_given(psf_bench(rms_waves), 0, design, "own_fields")

    assert found is given


def test_the_rms_wavefront_is_compared_with_the_map_of_zemax(monkeypatch, tmp_path):
    path = tmp_path / "wavefront_map_grid.csv"
    path.write_text("")
    monkeypatch.setattr(compare_raycrafter.zemax, "wavefront_map_has_light", lambda p: True)
    monkeypatch.setattr(compare_raycrafter.zemax, "wavefront_map_rms_waves", lambda p: 7.613)
    monkeypatch.setattr(compare_raycrafter, "raycrafter_map_rms_waves", lambda bench, i: 7.620)
    smooth = np.add.outer(np.arange(4.0), np.arange(4.0)) * 0.01  # steps of 0.01 wave
    monkeypatch.setattr(compare_raycrafter.zemax, "grid", lambda p: smooth)

    found = compare_raycrafter.rms_wavefront_against_map(psf_bench(7.642), 0, path)

    # RayCrafter's number is that of its own map, fitted as Zemax's; its reported one is beside
    assert found == {"zemax": 7.613, "raycrafter": 7.620, "raycrafter_reported": 7.642}


def test_a_map_that_steps_by_waves_between_nodes_is_also_compared_node_by_node(
    monkeypatch, tmp_path
):
    path = tmp_path / "wavefront_map_grid.csv"
    path.write_text("")
    monkeypatch.setattr(compare_raycrafter.zemax, "wavefront_map_has_light", lambda p: True)
    monkeypatch.setattr(compare_raycrafter.zemax, "wavefront_map_rms_waves", lambda p: 303.0)
    monkeypatch.setattr(compare_raycrafter, "raycrafter_map_rms_waves", lambda bench, i: 310.0)
    steep = np.add.outer(np.arange(4.0), np.arange(4.0)) * 5.0  # steps of 5 waves
    monkeypatch.setattr(compare_raycrafter.zemax, "grid", lambda p: steep)
    monkeypatch.setattr(
        compare_raycrafter, "node_comparison", lambda bench, i, p: {"rms_difference_waves": 1e-3}
    )

    found = compare_raycrafter.rms_wavefront_against_map(psf_bench(309.0), 0, path)

    assert found["node_by_node"] == {"rms_difference_waves": 1e-3}
    assert found["zemax"] == 303.0 and found["raycrafter"] == 310.0


def test_no_comparison_with_the_map_where_zemax_made_none(tmp_path):
    missing = tmp_path / "a.csv"

    assert compare_raycrafter.rms_wavefront_against_map(psf_bench(1.0), 0, missing) == {}


def test_a_scan_is_cut_at_the_first_angle_where_either_program_stops_rays():
    angles = np.linspace(0.0, 20.0, 11)
    transmitted = np.array([1, 1, 1, 1, 1, 1, 0.99, 0.9, 0.5, 0.1, 0.0])  # clipped from 12 deg

    class Bench:
        def vignetting(self, index, max_angle_deg, points):
            return SimpleNamespace(angles_deg=angles, transmitted=transmitted)

    first = compare_raycrafter.first_angle_with_stopped_rays
    # RayCrafter stops rays at 12 deg, Zemax's own listed rays only at 16 deg (a detailed field)
    assert first({16.0: 16.0}, Bench(), 0, 20.0, 11) == 12.0
    # Zemax's own rays at a detailed field are stopped sooner than RayCrafter's analysis shows
    assert first({8.0: 8.0}, Bench(), 0, 20.0, 11) == 8.0
    assert compare_raycrafter.first_stopped_deg_found_by({16.0: 16.0}, 12.0) == "raycrafter"
    assert compare_raycrafter.first_stopped_deg_found_by({8.0: 8.0}, 8.0) == "zemax"


def test_a_scan_is_not_cut_where_zemax_own_rays_all_get_through():
    # blackbox/Cousa (pin cce2c37): RayCrafter's beam is clipped at the stop from 1.5 deg, while
    # Zemax's rays all get through at its detailed fields up to 3 deg (its stop is its pupil).
    # Cutting the scan there hid that RayCrafter stops light Zemax does not.
    angles = np.linspace(0.0, 20.0, 11)
    transmitted = np.array([1, 1, 1, 1, 1, 1, 0.99, 0.9, 0.5, 0.1, 0.0])  # clipped from 12 deg

    class Bench:
        def vignetting(self, index, max_angle_deg, points):
            return SimpleNamespace(angles_deg=angles, transmitted=transmitted)

    first = compare_raycrafter.first_angle_with_stopped_rays
    assert first({}, Bench(), 0, 20.0, 11, clear_at_deg=[0.0, 20.0]) is None
    # Zemax clear at 14 deg and stopped at 18: RayCrafter's analysis counts only beyond 14 deg
    assert first({18.0: 18.0}, Bench(), 0, 20.0, 11, clear_at_deg=[0.0, 14.0]) == 16.0
    # a clear field beyond Zemax's first stopped one says nothing about the angles before it
    assert first({8.0: 8.0}, Bench(), 0, 20.0, 11, clear_at_deg=[19.0]) == 8.0
    assert first({16.0: 16.0}, Bench(), 0, 20.0, 11, clear_at_deg=[10.0]) == 12.0


def test_a_field_is_clear_only_if_the_image_aperture_stops_none_of_its_rays(tmp_path):
    # twinkle_collection at 6 deg: rays_at_image.csv shows every ray through, but the image
    # surface's aperture stops 19 of 1261 (surfaces.csv, last surface): not a clear field.
    (tmp_path / "surfaces.csv").write_text(
        "field,surface,rays,vignetted\n1,1,1261,0\n1,2,1261,0\n2,1,1261,0\n2,2,1261,19\n",
        encoding="utf-8",
    )
    assert compare_raycrafter.zemax_clear_fields(tmp_path) == {1.0}
    assert compare_raycrafter.zemax_clear_fields(tmp_path / "missing") == set()


def test_a_scan_nobody_stops_rays_in_is_not_cut():
    class Bench:
        def vignetting(self, index, max_angle_deg, points):
            return SimpleNamespace(angles_deg=np.arange(3.0), transmitted=np.ones(3))

    assert compare_raycrafter.first_angle_with_stopped_rays({}, Bench(), 0, 2.0, 3) is None


def test_points_within_a_step_of_the_end_of_a_zemax_window_are_undecided():
    # Zemax draws point k only if k and k - 1 get through (raycrafter #258): first drawn f = 0,
    # last l = 1, step 0.1. The true window starts in (f - 2 s, f - s] and ends in [l, l + s):
    # open from f - s to l, blocked at and beyond f - 2 s and l + s, undecided strictly between.
    drawn = np.round(np.arange(0, 1.0001, 0.1), 10)
    ours = np.array([-0.25, -0.2, -0.15, -0.1, -0.05, 0.0, 0.5, 1.0, 1.05, 1.1, 1.15])
    zemax_open, zemax_blocked = compare_raycrafter.zemax_decides(ours, drawn)
    assert list(zemax_open) == [0, 0, 0, 1, 1, 1, 1, 1, 0, 0, 0]
    assert list(zemax_blocked) == [1, 1, 0, 0, 0, 0, 0, 0, 0, 1, 1]


def _real_tangential_fan(design: str, field_folder: str) -> tuple[np.ndarray, np.ndarray]:
    from pathlib import Path

    from evaluation_tools.from_zemax import zemax_reference as zemax

    folder = Path(__file__).parents[2] / "designs" / "from_zemax" / design
    details = folder / "Zemax_reference_output" / "own_fields" / field_folder
    fans = zemax.curves(details / "ray_fan_curves.csv")
    return next(c for n, c in fans.items() if n.startswith("Tangential"))


@pytest.mark.parametrize(
    "design, field_folder, true_window",
    [
        # RayCrafter's fine-scan windows (raycrafter #258), which differ from the drawn windows
        # by under one step at the low end and the filter or image opening at the other.
        ("twinkle_collection", "field_+8_deg", (-0.856, 0.894)),
        ("twinkle_collection", "field_-8_deg", (-0.894, 0.857)),
        ("twinkle_collection", "field_+10_deg", (0.4505, 0.780)),
        ("twinkle_collection", "field_-10_deg", (-0.780, -0.4505)),
        ("US005899585_Example01P", "field_+21p6_mm", (-0.4186, 0.7032)),
    ],
)
def test_the_edge_points_of_vignetted_fans_in_the_real_references_are_not_a_difference(
    design, field_folder, true_window
):
    pupil, error_um = _real_tangential_fan(design, field_folder)
    ours_pupil = np.round(np.arange(-1, 1.0001, 0.01), 10)
    ours_error = np.where(
        (ours_pupil >= true_window[0]) & (ours_pupil <= true_window[1]), 0.0, np.nan
    )
    assert compare_raycrafter.one_program_percent(ours_pupil, ours_error, pupil, error_um) == 0.0


@pytest.mark.parametrize(
    "window, one_program_points",
    [
        ((0.45, 0.78), 0),  # RayCrafter's window: 0.45 is undecided (true edge in (0.44, 0.46])
        ((0.40, 0.78), 1),  # 0.40 is below f - 2 s = 0.44: Zemax stops that ray
        ((0.45, 0.80), 1),  # 0.80 = l + s: had Zemax's ray there got through, it would be drawn
        ((0.50, 0.78), 0),  # 0.45 blocked in RayCrafter, undecided in Zemax
        ((0.55, 0.78), 1),  # 0.50 is between f - s = 0.46 and l: Zemax's ray gets through
        ((0.45, 0.75), 0),  # 0.78 is not one of RayCrafter's points
        ((0.45, 0.70), 1),  # 0.75 is inside Zemax's drawn window
    ],
)
def test_a_window_one_point_off_at_either_end_is_still_a_difference(window, one_program_points):
    # twinkle_collection at +10 deg: Zemax draws 0.48 to 0.78 in steps of 0.02, so its window
    # starts in (0.44, 0.46] and ends in [0.78, 0.80); RayCrafter's fan has 41 points (0.05).
    pupil, error_um = _real_tangential_fan("twinkle_collection", "field_+10_deg")
    ours_pupil = np.round(np.linspace(-1, 1, 41), 10)
    inside = (ours_pupil >= window[0] - 1e-9) & (ours_pupil <= window[1] + 1e-9)
    ours_error = np.where(inside, 0.0, np.nan)
    percent = compare_raycrafter.one_program_percent(ours_pupil, ours_error, pupil, error_um)
    assert percent == pytest.approx(100 * one_program_points / 41)


@pytest.mark.parametrize(
    "field_folder, interpolated_um",
    [("field_+8_deg", 0.155), ("field_-8_deg", 0.155), ("field_+10_deg", 0.0616)],
)
def test_a_vignetted_fan_is_traced_at_zemaxs_points_not_interpolated(field_folder, interpolated_um):
    # evaluation #111: twinkle_collection's vignetted fans, interpolated at RayCrafter's 41
    # points, differ from Zemax's by 0.16 and 0.06 um; the same rays traced at Zemax's own
    # points agree to 0.0002 um (raycrafter #258).
    from pathlib import Path

    from evaluation_tools.differences import worst_absolute

    design = Path(__file__).parents[2] / "designs" / "from_zemax" / "twinkle_collection"
    bench, _ = compare_raycrafter.open_bench(design)
    angle = float(field_folder.removeprefix("field_").removesuffix("_deg"))
    index = compare_raycrafter.field_index(bench, angle, bench.state().fields[0].wavelength_nm)
    pupil, error_um = _real_tangential_fan("twinkle_collection", field_folder)
    fan = bench.ray_fan(index)

    ours_mm, theirs_mm = compare_raycrafter.paired_fans(
        bench, index, fan, pupil, error_um, carried=False
    )
    interpolated = compare_raycrafter.shared_pupil_fan(
        fan.pupil, fan.tangential_error, pupil, error_um
    )

    assert len(ours_mm) == np.isfinite(error_um).sum() >= 16  # every point Zemax drew
    assert worst_absolute(ours_mm, theirs_mm) * 1000 < 0.001  # um
    assert worst_absolute(*interpolated) * 1000 == pytest.approx(interpolated_um, rel=0.02)


def test_a_fan_carried_to_a_moved_image_is_still_interpolated():
    pupil = np.linspace(-1, 1, 11)
    ours, theirs = compare_raycrafter.paired_fans(
        None, 0, SimpleNamespace(pupil=pupil, tangential_error=0.001 * pupil), pupil, pupil, True
    )
    assert len(ours) == 11 and np.allclose(ours, theirs)


def test_an_mtf_is_compared_at_raycrafters_own_frequencies():
    """A coarse RayCrafter curve on the true MTF is a match: a straight line drawn between its
    points and read at Zemax's fine frequencies is not what RayCrafter gives (review of #139)."""
    fine = np.linspace(0.0, 20.0, 101)
    true = np.exp(-fine / 3.0)
    coarse = np.linspace(0.0, 40.0, 10)  # several cycles/mm apart, past Zemax's last frequency
    ours = SimpleNamespace(
        frequency=coarse,
        tangential=np.exp(-coarse / 3.0),
        sagittal=np.exp(-coarse / 3.0),
        unavailable_reason="",
    )
    theirs = {"Tangential": (fine, true), "Sagittal": (fine, true)}

    found = compare_raycrafter.compare_mtf(ours, theirs)

    assert found["tangential"] < 1e-3
    assert found["sagittal"] < 1e-3


def test_raycrafter_imports_the_file_with_the_fields_zemax_is_given(tmp_path):
    # Thorlabs' OAP file has one field, at 0 deg; Zemax is given 0, 0.006 and 0.012 deg
    # (own_fields.set_fields, add_missing_fields), and RayCrafter must trace the same (#196).
    # Each beam is placed by RayCrafter's own import. Zemax's chief ray at the new fields is not
    # in yet (its run of 1 deg put it at 0.8793 mm, which RayCrafter matched within 1e-6 mm);
    # until then it is checked against RFL x tan(field), 50.8 mm x tan(0.012 deg).
    from evaluation_tools.designs import REPO_ROOT

    design = REPO_ROOT / "designs" / "from_zemax" / "thorlabs_oap_MPD129-G01"
    bench, notes = compare_raycrafter.import_system(design)

    assert [field.angle_deg for field in bench.fields] == [0.0, 0.006, 0.012]
    assert "Given: the fields Zemax is given" in notes[-1]
    assert abs(bench.summary().chief_ray_image_mm[2][1]) == pytest.approx(
        50.8 * math.tan(math.radians(0.012)), rel=1e-3
    )


def test_the_fields_written_into_a_copy_of_a_file_replace_its_own_as_zemax_is_given_them():
    # As make_zemax_reference.set_own_fields: the file's field keeps its weight, the added one
    # has weight 1, and the count must match unless fields may be added.
    text = "FTYP 0 0 1 1 0 0 0 1\nXFLN 0\nYFLN 0\nFWGN 2\nVDXN 0\nVANN 0\nSURF 0\n"
    written = compare_raycrafter.with_fields_y(text, [0.0, 1.0], add_missing=True).splitlines()
    assert written[:6] == [
        "FTYP 0 0 2 1 0 0 0 1", "XFLN 0.0 0.0", "YFLN 0.0 1.0", "FWGN 2.0 1.0",
        "VDXN 0.0 0.0", "VANN 0.0 0.0",
    ]  # fmt: skip
    with pytest.raises(ValueError, match="1 fields and fields_y 2"):
        compare_raycrafter.with_fields_y(text, [0.0, 1.0])
    with pytest.raises(ValueError, match="vignetting"):
        compare_raycrafter.with_fields_y(text.replace("VDXN 0", "VDXN 0.2"), [0.0, 1.0], True)
    with pytest.raises(ValueError, match="not angles"):
        compare_raycrafter.with_fields_y(text.replace("FTYP 0", "FTYP 1"), [0.0, 1.0], True)


def test_equivalent_galvo_beams_are_round_across_the_beam(monkeypatch, tmp_path):
    # Zemax's galvo beam is ENPD from infinity: round across itself, as RayCrafter's own galvo
    # import makes it. Round on the pupil plane it is 1/cos wider at the equivalent angle, which
    # made the RMS spot up to 0.44 % low (evaluation #269).
    zemax_configurations(monkeypatch, [configuration(0.0, 0.0), configuration(8.0, 19.4)])
    made = []

    class Bench:
        fields = [SimpleNamespace(angle_deg=0.0)]

        def remove_fields(self, indices):
            pass

        def set_field(self, index, **changes):
            made.append(changes)

        def add_field(self, **changes):
            made.append(changes)

        def summary(self):
            return SimpleNamespace(
                chief_ray_image_mm=[(0.0, 0.0), (0.0, 19.4)], rms_spot_radius_um=[0.0, 19.4]
            )

        def psf(self, index):
            return SimpleNamespace(rms_wavefront_waves=0.05)

    compare_raycrafter.compare_galvo(Bench(), tmp_path)

    assert len(made) == 2
    assert all(changes["round_across_beam"] is True for changes in made)
