"""The scale S of each quantity, the match routes and "can be improved" (evaluation #160), the
drift guard, and the Physical Optics Propagation helpers."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np
import pytest

from evaluation_tools import drift, pop_comparison, pop_mtf
from evaluation_tools.from_zemax import zemax_pop
from evaluation_tools.pages import rows, tolerances, zemax_pop_section, zemax_run
from evaluation_tools.pages.rows import is_improvable, status_of
from evaluation_tools.pages.working_conditions import conditions_of


# ------------------------------------------------------------------------------ the scale ---
def test_the_fixed_scales_are_the_ones_decided():
    assert tolerances.scale_of(tolerances.STREHL) == 0.05
    assert tolerances.scale_of(tolerances.MTF) == 0.03
    assert tolerances.scale_of(tolerances.RMS_SPOT) == 10
    assert tolerances.scale_of(tolerances.FIRST_ORDER) == 1


def test_ray_positions_use_the_airy_radius_and_focus_the_depth_of_focus():
    conditions = tolerances.WorkingConditions(wavelength_um=0.5, f_number=2.0)  # NA 0.25
    with tolerances.working_conditions(conditions):
        assert tolerances.scale_of(tolerances.RAY_POSITION) == pytest.approx(0.61 * 5e-4 / 0.25)
        assert tolerances.scale_of(tolerances.BEST_FOCUS) == pytest.approx(5e-4 / 0.25**2)
    # outside a design's conditions the stored fallback is S
    assert tolerances.scale_of(tolerances.BEST_FOCUS) == tolerances.BEST_FOCUS.partial


def test_unusable_working_conditions_are_none():
    assert tolerances.usable_conditions(0.5, math.nan) is None
    assert tolerances.usable_conditions(0.5, 1e9) is None
    assert tolerances.usable_conditions(0.5, 1e4) is None  # Zemax's WFNO of a collimated beam
    assert tolerances.usable_conditions(0.5, 2.0) is not None


def test_the_scale_uses_zemax_s_working_f_number(tmp_path):
    # twinkle_collection: a finite object, image-space (paraxial, object at infinity) f/125.6 but
    # the cone that forms the image is f/33.0; the Airy radius must come from the f/33.0
    design = {"wavelengths_um": [0.546074]}
    compared = {"f_number": {"zemax": 125.55, "zemax_working": 33.01, "raycrafter": 125.5}}
    assert conditions_of(design, compared).f_number == 33.01
    # a design made in RayCrafter records only the image-space number; Zemax's fields.csv has WFNO
    (tmp_path / "fields.csv").write_text(
        "field,image_space_f_number,working_f_number\n1,0.52,0.715\n", encoding="utf-8"
    )
    only_image_space = {"f_number": {"zemax": 0.52, "raycrafter": 0.52}}
    assert conditions_of(design, only_image_space, reference=tmp_path).f_number == 0.715
    assert conditions_of(design, only_image_space).f_number == 0.52  # no Zemax file: ISFN
    # no f-number compared (afocal, collimated): no beam, whatever Zemax's file says
    assert conditions_of(design, {"first_order": {}}, reference=tmp_path) is None


def test_match_within_a_hundredth_of_s_or_the_old_limit_partial_within_s_fail_beyond():
    strehl = tolerances.STREHL
    assert status_of(0.0004, strehl) == "match"  # under S / 100 = 0.0005
    assert status_of(strehl.partial * 0.99, strehl) == "partial"
    assert status_of(strehl.partial * 1.01, strehl) == "fail"
    assert status_of(math.nan, strehl) == "fail"


def test_a_row_beyond_the_old_limit_is_improvable_unless_a_zemax_shortcut_or_unsure():
    base = {"result": "partial", "delta": 0.01, "route_b": 0.001}
    assert is_improvable(base)
    assert not is_improvable(base | {"route": "shortcut", "result": "match"})
    assert not is_improvable(base | {"result": "unsure"})
    assert not is_improvable(base | {"result": None})
    # a Match by precision is not; a Match only by S / 100 is
    assert not is_improvable({"result": "match", "delta": 0.0005, "route_b": 0.001})
    assert is_improvable({"result": "match", "delta": 0.002, "route_b": 0.001})


# --------------------------------------------------------------------------- drift guard ---
def snapshot(pin: str, delta: float, route_b: float = 0.001) -> dict:
    return {
        "raycrafter_pin": pin,
        "rows": {"raycrafter|d/a|MTF": {"delta": delta, "route_b": route_b, "result": "match"}},
    }


def test_a_row_is_flagged_only_when_it_grew_more_than_twice_and_is_above_precision():
    before = snapshot("a", 0.004)
    assert [row["key"] for row in drift.grown(snapshot("b", 0.0090), before)] == [
        "raycrafter|d/a|MTF"
    ]
    assert drift.grown(snapshot("b", 0.0079), before) == []  # under twice
    assert drift.grown(snapshot("b", 0.0090, route_b=0.01), before) == []  # within precision
    assert drift.grown(snapshot("b", 0.0090), {"raycrafter_pin": "a", "rows": {}}) == []  # new row


def test_the_previous_snapshot_is_the_newest_one_made_with_another_pin(tmp_path):
    def git(*arguments: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *arguments], check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("config", "commit.gpgsign", "false")
    import json

    for pin, delta in (("old", 0.001), ("new", 0.002), ("new", 0.003)):
        (tmp_path / drift.SNAPSHOT_NAME).write_text(json.dumps(snapshot(pin, delta)))
        git("add", drift.SNAPSHOT_NAME)
        git("commit", "-q", "-m", f"{pin} {delta}")
    found = drift.previous_snapshot(tmp_path, "new")
    assert found["raycrafter_pin"] == "old"
    assert drift.previous_snapshot(tmp_path, "old")["raycrafter_pin"] == "new"
    assert drift.previous_snapshot(tmp_path / "nowhere", "new") is None


def test_a_move_of_optiland_alone_is_a_move_too(tmp_path):
    def git(*arguments: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *arguments], check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("config", "commit.gpgsign", "false")
    import json

    for optiland, delta in (("0.5.8", 0.001), ("0.5.9", 0.002)):
        stored = snapshot("same", delta) | {"optiland_version": optiland}
        (tmp_path / drift.SNAPSHOT_NAME).write_text(json.dumps(stored))
        git("add", drift.SNAPSHOT_NAME)
        git("commit", "-q", "-m", optiland)
    assert drift.previous_snapshot(tmp_path, "same", "0.5.9")["optiland_version"] == "0.5.8"
    assert drift.previous_snapshot(tmp_path, "same") is None  # RayCrafter alone has not moved


def test_the_drift_text_says_when_there_is_nothing_to_compare_with():
    assert "no earlier stored result" in drift.drift_text([], False)
    assert "no row's difference grew" in drift.drift_text([], True)


# ------------------------------------------------------------------------------------ POP ---
def test_the_pop_plan_checks_its_fields_and_sampling():
    assert zemax_pop.pop_plan({"pop": {"fields": [1, 5]}})["fields"] == [1, 5]
    assert zemax_pop.pop_plan({"pop": {"fields": [1], "sampling": 512}})["sampling"] == 512
    for bad in ({"fields": []}, {"fields": [0]}, {"fields": [1], "sampling": 8}, {}):
        with pytest.raises(SystemExit):
            zemax_pop.pop_plan({"pop": bad})


def test_beam_size_parameters_are_found_by_name_or_reported_empty():
    # OpticStudio's Top Hat names its half-widths "Waist X" and "Waist Y"
    found = zemax_pop.size_parameters(["Waist X", "Waist Y", "Decenter X", "Decenter Y", "Order"])
    assert found == {"x": "Waist X", "y": "Waist Y"}
    assert zemax_pop.size_parameters(["Order", "Decenter X"]) == {}


class FakeRun:
    """Enough of ``make_zemax_reference.Run`` for ``do_pop``: operands, attempts and JSON."""

    def __init__(self, operands: dict[str, float]):
        self.operands, self.failed, self.written, self.wavelength = operands, [], {}, 1

    def operand(self, name: str) -> float:
        return self.operands[name]  # a KeyError, as Zemax's own error would be, if unknown

    def attempt(self, step, function):
        try:
            return function()
        except Exception:  # noqa: BLE001
            self.failed.append(step)
            return None

    def write_json(self, relative, content):
        self.written[relative] = content


def test_pop_reads_the_entrance_pupil_with_epdi_and_always_writes_its_record(monkeypatch):
    calls = []
    monkeypatch.setattr(zemax_pop, "run_pop_field", lambda run, field, *rest: calls.append(field))
    run = FakeRun({"EPDI": 4.5})
    zemax_pop.do_pop(run, {"fields": [1, 5], "sampling": 1024})
    record = run.written["pop/pop_run.json"]
    assert calls == [1, 5] and record["semi_diameter_mm"] == 2.25 and record["failed"] == []

    unreadable = FakeRun({})  # the pupil cannot be read: recorded, nothing traced, record written
    zemax_pop.do_pop(unreadable, {"fields": [1], "sampling": 1024})
    assert unreadable.written["pop/pop_run.json"]["failed"] == ["pop entrance pupil diameter"]


def write_gaussian(
    path: Path, size: int = 256, sigma_px: float = 4.0, pixel_mm: float = 0.001
) -> None:
    axis = np.arange(size) - size // 2
    profile = np.exp(-(axis**2) / (2 * sigma_px**2))
    grid = np.outer(profile, profile)
    lines = [f"# dx_mm: {pixel_mm}", f"# dy_mm: {pixel_mm}", f"# nx: {size}", f"# ny: {size}"]
    lines += [",".join(f"{value:.9g}" for value in row) for row in grid]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_the_pop_mtf_of_a_gaussian_spot_is_the_known_gaussian(tmp_path):
    path = tmp_path / "field_1_irradiance.csv"
    write_gaussian(path)
    sigma_mm = 4.0 * 0.001
    frequency = 40.0  # cycles/mm
    expected = math.exp(-2 * math.pi**2 * sigma_mm**2 * frequency**2)
    popped = pop_mtf.mtf_at(path, frequency)
    assert popped["tangential"] == pytest.approx(expected, abs=0.01)
    assert popped["sagittal"] == pytest.approx(expected, abs=0.01)
    assert math.isnan(pop_mtf.mtf_at(path, 1e6)["tangential"])  # beyond the pixel size


def test_pop_files_are_read_gzipped_or_plain_and_the_gzipped_one_wins(tmp_path):
    import gzip

    plain = tmp_path / "field_1_irradiance.csv"
    write_gaussian(plain)
    packed = tmp_path / "field_1_irradiance.csv.gz"
    packed.write_bytes(gzip.compress(plain.read_bytes(), mtime=0))
    write_gaussian(tmp_path / "field_5_irradiance.csv")
    found = pop_mtf.irradiance_files(tmp_path)
    assert list(found) == [1, 5] and found[1] == packed and found[5].suffix == ".csv"
    assert pop_mtf.mtf_at(packed, 40.0) == pop_mtf.mtf_at(plain, 40.0)


def test_the_pop_step_writes_a_gzipped_grid_that_reads_back(tmp_path):
    from types import SimpleNamespace

    grid = SimpleNamespace(
        Description="x",
        ValueLabel="None",
        Dx=0.5,
        Dy=0.5,
        MinX=-1.0,
        MinY=-1.0,
        Nx=3,
        Ny=2,
        Values=[[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]],
    )
    results = SimpleNamespace(NumberOfDataGrids=1, GetDataGrid=lambda index: grid)
    run = SimpleNamespace(wavelength=1, path=lambda relative: tmp_path / relative)
    zemax_pop.write_irradiance(run, "field_1_irradiance.csv.gz", results, 1)
    values, header = pop_mtf.read_irradiance(tmp_path / "field_1_irradiance.csv.gz")
    assert values.tolist() == [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]] and header["dx_mm"] == "0.5"
    first = (tmp_path / "field_1_irradiance.csv.gz").read_bytes()
    zemax_pop.write_irradiance(run, "field_1_irradiance.csv.gz", results, 1)
    assert (tmp_path / "field_1_irradiance.csv.gz").read_bytes() == first  # no timestamp inside


def test_the_pop_of_a_round_beam_has_the_power_of_a_circle(tmp_path):
    record = {
        "sampling": 64,
        "semi_diameter_mm": 2.0,
        "per_field": {"1": {"array_width_mm": [16, 16]}},
    }
    path = tmp_path / "field_1_irradiance.csv"
    write_gaussian(path)
    # 64 samples over 16 mm: 0.25 mm each, so a 4 mm pupil is 16 pixels across
    trust = pop_comparison.pop_trust(path, record, 1, {"tangential": 100.0, "sagittal": 100.0})
    assert trust["pupil_pixels_across"] == pytest.approx(16.0)
    assert trust["power_over_square"] / trust["power_over_circle"] == pytest.approx(math.pi / 4)


def test_a_pop_pixel_below_the_rays_cutoff_is_a_problem_and_a_fine_one_is_not(tmp_path):
    record = {
        "sampling": 64,
        "semi_diameter_mm": 2.0,
        "per_field": {"1": {"array_width_mm": [16, 16]}},
    }
    path = tmp_path / "field_1_irradiance.csv"
    write_gaussian(path)  # 1 um pixels: Nyquist 500 cycles/mm
    coarse = pop_comparison.pop_trust(path, record, 1, {"tangential": 900.0, "sagittal": 900.0})
    assert coarse["problem_kinds"] == ["pixel_too_coarse"]
    fine = pop_comparison.pop_trust(path, record, 1, {"tangential": 300.0, "sagittal": 300.0})
    assert fine["problem_kinds"] == []  # the Gaussian is nothing beyond 300 cycles/mm


def test_the_pop_mtf_past_the_rays_cutoff_is_a_problem(tmp_path):
    record = {
        "sampling": 64,
        "semi_diameter_mm": 2.0,
        "per_field": {"1": {"array_width_mm": [16, 16]}},
    }
    path = tmp_path / "field_1_irradiance.csv"
    write_gaussian(path, sigma_px=1.0)  # wide in frequency: still 0.5 well past 100 cycles/mm
    trust = pop_comparison.pop_trust(path, record, 1, {"tangential": 100.0, "sagittal": 100.0})
    assert trust["problem_kinds"] == ["beyond_cutoff"]


def test_the_cutoff_of_a_cone_is_its_direction_cosine_spread_over_the_wavelength():
    rays = {
        "L": np.array([-0.5, 0.0, 0.5]),
        "M": np.array([0.0, 0.1, 0.0]),
        "vignetteCode": np.array([0, 0, 0]),
    }
    found = pop_comparison.ray_cutoff_per_mm(rays, 0.5)  # 0.5 um
    assert found["sagittal"] == pytest.approx(2000.0)  # 1.0 / 0.0005 mm
    assert found["tangential"] == pytest.approx(200.0)
    rays["vignetteCode"] = np.array([1, 0, 1])  # a stopped ray does not count
    assert pop_comparison.ray_cutoff_per_mm(rays, 0.5)["sagittal"] == 0.0


def test_the_differences_from_pop_name_the_nearest_program():
    frequency = np.array([0.0, 10.0, 20.0])
    line = lambda offset: (np.array([0.0, 20.0]), np.array([1.0, 0.5 + offset]))  # noqa: E731
    curves = {name: line(0.0) for name in ("Tangential", "Sagittal")}
    same = {"tangential": np.array([1.0, 0.75, 0.5]), "sagittal": np.array([1.0, 0.75, 0.5])}
    shifted = {name: line(0.1) for name in ("Tangential", "Sagittal")}
    found = pop_comparison.compare_mtf_curves(frequency, same, curves, shifted, curves)
    assert found["tangential"]["raycrafter_from_pop"] == pytest.approx(0.0)
    assert found["tangential"]["zemax_huygens_from_pop"] == pytest.approx(0.1)
    assert found["tangential"]["closest_to_pop"] == "RayCrafter"  # a tie goes to the first


def pop_result(problem_kinds: list[str]) -> dict:
    case = {
        "highest_frequency_per_mm": 1400.0,
        "raycrafter_from_pop": 0.19,
        "zemax_fft_from_pop": 0.22,
        "zemax_huygens_from_pop": 0.16,
        "raycrafter_from_zemax_fft": 0.04,
        "raycrafter_from_zemax_huygens": 0.05,
        "zemax_fft_from_huygens": 0.08,
        "closest_to_pop": "Zemax Huygens",
    }
    widest = {
        "frequency_per_mm": 300.0,
        "zemax_fft": 0.7,
        "zemax_huygens": 0.6,
        "raycrafter": 0.65,
        "pop": 0.5,
    }
    trust = {
        "problem_kinds": problem_kinds,
        "problems": [],
        "pop_mtf_beyond_cutoff": {"tangential": 0.088, "sagittal": 0.088},
        "ray_cutoff_per_mm": {"tangential": 1497.0, "sagittal": 1497.0},
        "nyquist_per_mm": {"tangential": 380.0, "sagittal": 380.0},
        "power_over_circle": 1.009,
        "power_over_square": 0.792,
        "pupil_pixels_across": 36.1,
        "pixel_um": [1.3, 1.3],
        "edge_energy_fraction": 0.0,
    }
    field = {
        "pop_field": 1,
        "field": "0 deg",
        "wavelength_um": 0.85,
        "pop_wavelength_number": 1,
        "run_wavelength_number": 1,
        "figure": "pop/pop_mtf_field_1.png",
        "trust": trust,
        "differences": {"tangential": case, "sagittal": case},
        "at_widest_gap": {"tangential": widest, "sagittal": widest},
    }
    return {
        "pop_settings": {"sampling": 1024, "beam": "Top Hat, waist set to the pupil semi-diameter"},
        "fields": [field],
    }


def test_the_pop_text_says_which_program_it_is_nearest_and_why_it_cannot_referee():
    text = zemax_pop_section.headline_html(pop_result(["beyond_cutoff"]))
    assert "nearest Zemax Huygens in all 2 cases (fields and azimuths)" in text
    assert "never within the scale S (0.03)" in text
    assert "0.19 to 0.19 from RayCrafter" in text
    assert "cannot referee" in text and "1497" in text
    assert "can referee" in zemax_pop_section.headline_html(pop_result([]))
    assert "can referee" in zemax_pop_section.short_html(pop_result([]))


def test_the_pop_text_says_who_chose_the_start_array():
    result = pop_result([])
    assert "OpticStudio chose" in zemax_pop_section.detail_html(result)
    result["pop_settings"]["array_width_pupil_diameters"] = 6
    detail = zemax_pop_section.detail_html(result)
    assert "set to 6 pupil diameters" in detail and "OpticStudio chose" not in detail


def test_the_page_shows_pop_only_where_its_comparison_exists(tmp_path):
    folder = tmp_path / "Zemax_reference_output" / "pop"
    folder.mkdir(parents=True)
    assert zemax_pop_section.read_result(folder) is None
    result_file = zemax_pop_section.result_path(folder)
    result_file.parent.mkdir(parents=True)
    result_file.write_text(
        __import__("json").dumps(pop_result(["beyond_cutoff"])), encoding="utf-8"
    )
    section = zemax_pop_section.pop_section_html(zemax_pop_section.read_result(folder))
    assert "MTF by Physical Optics Propagation" in section and "More detail" in section
    assert "not scored" in section and "pop_mtf_field_1.png" in section


# ------------------------------------------------------ one scale for both tools (#225) ---
def optiland_wave_rows(**field):
    """Optiland's OPD and Zernike rows of one field."""
    found = zemax_run.optiland_spot_rows([{"fields": [field]}], [field])
    return {row["label"]: row for row in found}


def test_optilands_wave_rows_take_a_share_of_zemaxs_value_as_raycrafters_do():
    # thorlabs_oap_MPD129-G01 at 1 deg: a wavefront of 17.5 waves
    wide = optiland_wave_rows(
        opd_worst_difference_waves=0.1,
        zemax_opd_rms_waves=17.5,
        zernike_worst_difference_waves=0.1487,
        zemax_largest_zernike_waves=16.05,
        zemax_rms_spot_operand_mm=0.0,
    )
    assert {row["result"] for row in wide.values()} == {"partial"}
    assert all("within 1 % of" in row["note"] for row in wide.values())

    # the same differences on a wavefront near the diffraction limit still fail
    small = optiland_wave_rows(
        opd_worst_difference_waves=0.1,
        zemax_opd_rms_waves=0.1,
        zernike_worst_difference_waves=0.1487,
        zemax_largest_zernike_waves=0.1,
        zemax_rms_spot_operand_mm=0.0,
    )
    assert {row["result"] for row in small.values()} == {"fail"}


def test_each_field_is_held_to_its_own_value():
    # a large wavefront at one field must not excuse an error at another
    row = rows.share_row("OPD", [0.1, 0.1], [50.0, 0.1], tolerances.OPD_PER_RAY, "its RMS")
    assert row["result"] == "fail"


def test_a_surrogates_wave_limits_do_not_grow_with_the_wavefront():
    with tolerances.overridden(tolerances.SURROGATE):
        for tolerance in (tolerances.ZERNIKE, tolerances.OPD_PER_RAY):
            row = rows.share_row("OPD", [0.05], [100.0], tolerance, "its RMS")
            assert row["result"] == "fail"
