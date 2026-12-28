"""The designs that are RayCrafter's instruments (raycrafter #605, #606): the exported files traced
without RayCrafter or Zemax against the numbers predicted, and the reading of a Zemax run."""

from __future__ import annotations

import csv
import json
import math
import re

import numpy as np
import pytest

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter import instrument_check as check
from evaluation_tools.from_raycrafter.instrument_designs import (
    DESIGNS,
    FROM_RAYCRAFTER,
    zemax_settings,
)
from evaluation_tools.from_raycrafter.zmx_plain_trace import Surface, trace
from evaluation_tools.from_zemax.zemax_huygens_defocus import defocus_name

NAMES = list(DESIGNS)
SMALL = "remote_focusing_rupprecht_2x"


def predictions(name):
    """A design's predictions.json."""
    return load_json(FROM_RAYCRAFTER / name / check.PREDICTIONS)


@pytest.mark.parametrize("name", NAMES)
def test_the_settings_are_the_ones_the_script_writes_and_the_file_holds_its_light(name):
    settings = load_json(FROM_RAYCRAFTER / name / "zemax_analyses.json")
    assert settings == zemax_settings(name)

    text = (FROM_RAYCRAFTER / name / f"{name}.zmx").read_text(encoding="utf-8")
    expected = settings["as_exported"]
    pupil_mm = float(re.search(r"(?m)^ENPD (\S+)", text)[1])
    factor, kind = re.search(r"(?m)^GFAC (\S+) (\S+)", text).groups()
    assert pupil_mm == pytest.approx(expected["aperture_value"], rel=1e-12)
    assert (float(factor), kind) == (expected["apodization"]["factor"], "1")  # 1: Gaussian
    configurations = int(re.search(r"(?m)^MNUM (\d+)", text)[1])
    assert configurations == expected["configurations"]
    assert configurations == len(predictions(name)["configurations"])


@pytest.mark.parametrize("name", NAMES)
def test_a_plain_trace_of_the_file_gives_the_predicted_numbers(name):
    predicted = predictions(name)
    numbers = check.plain_trace_numbers(name, predicted["glass_indices"].__getitem__, predicted)
    rows = check.number_rows("plain trace", DESIGNS[name].defocus_mm, *numbers, predicted)
    assert [row for row in rows if not row[-1]] == []


def write_run(folder, name, predicted, indices, numbers):
    """A run's files as the check reads them, with these numbers."""
    chiefs, strehls, through_focus = numbers
    surfaces = [
        {"surface": number, "index": indices.get(surface.glass, 1.0)}
        for number, surface in enumerate(check.file_of(name).surfaces)
    ]
    exported = folder / "as_exported"
    exported.mkdir(parents=True)
    (exported / "system.json").write_text(json.dumps({"surfaces": surfaces}))
    each = folder / "as_exported_configurations"
    each.mkdir()
    with (each / "configurations.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["configuration", "chief_x_mm", "chief_y_mm"])
        writer.writerows([number, *chief] for number, chief in chiefs.items())
    peaks = {
        each / f"configuration_{number}" / "field_+0_deg" / "huygens_psf_grid.csv": value
        for number, value in strehls.items()
    }
    for variant in ("auto", "planar"):
        for key, value in through_focus.items():
            path = folder / "huygens_defocus" / variant / f"{defocus_name(float(key))}_grid.csv"
            peaks[path] = value
    for path, value in peaks.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# a grid's header\n0.1,{value}\n0.0,0.1\n")


def test_a_run_with_the_predicted_numbers_passes(tmp_path):
    predicted = predictions(SMALL)
    each = {entry["configuration"]: entry for entry in predicted["configurations"]}
    numbers = (
        {n: (entry["chief_x_mm"], entry["chief_y_mm"]) for n, entry in each.items()},
        {n: entry["strehl"] for n, entry in each.items()},
        predicted["strehl_by_defocus_mm"],
    )
    write_run(tmp_path, SMALL, predicted, predicted["glass_indices"], numbers)
    rows = check.zemax_rows(tmp_path, SMALL, predicted)
    assert all(passes for *_, passes in rows)
    assert not any("Zemax's glasses" in what for what, *_ in rows)


def test_another_index_in_zemax_fails_and_is_told_from_a_fault(tmp_path):
    predicted = predictions(SMALL)
    glass = "S-FPL51Y"
    indices = {**predicted["glass_indices"]}
    indices[glass] += 1e-4  # moves the focus by 2 um
    of_that_glass = check.plain_trace_numbers(SMALL, indices.__getitem__, predicted)
    write_run(tmp_path / "glass", SMALL, predicted, indices, of_that_glass)
    moved = {key: value - 0.05 for key, value in of_that_glass[2].items()}
    write_run(tmp_path / "fault", SMALL, predicted, indices, (*of_that_glass[:2], moved))

    rows = check.zemax_rows(tmp_path / "glass", SMALL, predicted)
    rows = {what: passes for what, *_, passes in rows}
    assert not rows[f"Zemax, index of {glass}"]
    assert not all(passes for what, passes in rows.items() if what.startswith("Zemax, focus"))
    assert all(passes for what, passes in rows.items() if "Zemax's glasses" in what)

    rows = check.zemax_rows(tmp_path / "fault", SMALL, predicted)
    assert not all(passes for what, *_, passes in rows if "Zemax's glasses" in what)


def test_the_focus_is_the_top_of_the_curve_through_three_strehl_ratios():
    at_mm = [0.9 * math.exp(-(((z - 0.0004) / 0.002) ** 2)) for z in (0.001, 0.0, -0.001)]
    assert check.focus_offset_mm(0.001, *at_mm) == pytest.approx(0.0004, abs=1e-9)


def test_the_plain_trace_stops_what_falls_outside_an_elliptical_mirror():
    x_mm, y_mm = np.array([0.0, 3.8, 0.0, 3.0]), np.array([0.0, 0.0, 2.8, 2.0])
    source, image = (Surface("STANDARD", 0.0, 10.0, "", "", [0.0] * 6) for _ in range(2))
    mirror = Surface("STANDARD", 0.0, -10.0, "MIRROR", "", [0.0] * 6, ellipse=(3.9, 2.75))
    rays = trace([source, source, mirror, image], x_mm, y_mm)
    assert rays.through.tolist() == [True, True, False, False]
