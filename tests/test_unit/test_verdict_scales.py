"""The scale S of each quantity, the match routes and "can be improved" (evaluation #160), the
drift guard, and the Physical Optics Propagation helpers."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np
import pytest

from evaluation_tools import drift, pop_mtf
from evaluation_tools.from_zemax import zemax_pop
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import is_improvable, status_of
from evaluation_tools.pages.working_conditions import conditions_of
from evaluation_tools.pages.zemax_spread import pop_table_html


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


def test_the_page_shows_pop_only_where_its_files_exist(tmp_path):
    summary = {
        "fields": [
            {
                "index": 0,
                "label": "0 deg",
                "mtf": {
                    "azimuth": "tangential",
                    "at_widest": {
                        "frequency_per_mm": 40.0,
                        "zemax_fft": 0.9,
                        "zemax_huygens": 0.8,
                        "raycrafter": 0.85,
                    },
                },
            }
        ]
    }
    assert pop_table_html(summary, tmp_path) == ""
    write_gaussian(tmp_path / "field_1_irradiance.csv")
    table = pop_table_html(summary, tmp_path)
    assert "Physical Optics Propagation" in table and "0 deg" in table and "not scored" in table
