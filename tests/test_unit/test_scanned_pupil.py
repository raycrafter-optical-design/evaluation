"""Zemax's pupil points in RayCrafter's pupil where the export widened Zemax's (raycrafter #375)."""

import json
from pathlib import Path

import numpy as np
import pytest
from raycrafter import Bench
from raycrafter.core import scanners

from evaluation_tools.from_raycrafter import scan_configurations, scanned_pupil

DESIGN = Path(__file__).resolve().parents[2] / "designs/from_raycrafter/scanner_overfilled_gaussian"


def design_state():
    return Bench.from_project(DESIGN / "scanner_overfilled_gaussian.raycrafter").state()


def zemax_system() -> dict:
    path = DESIGN / "Zemax_reference_output/as_exported/system.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_faces_edge_across_the_tilt_is_two_thirds_of_zemaxs_pupil() -> None:
    # The face is as wide as the beam's 1/e^2 diameter across the tilt (fill 100 %), Zemax's
    # pupil 1.5 times it. Along the tilt (y: the light turns to +y) the face seen from the beam
    # scanned to -5 degrees is a little longer (scanners.launch_window).
    state = design_state()
    light = state.fields[0]
    across, along = scanners.launch_window(state, light)
    edge = 1.0 / 1.5
    points_x = np.array([0.0, edge, -edge, 0.9, 0.0])
    points_y = np.array([0.0, 0.0, 0.0, 0.0, edge])

    x, y, inside = scanned_pupil.raycrafter_pupil(state, light, zemax_system(), points_x, points_y)

    assert across == pytest.approx(1.0)
    assert np.hypot(x, y) == pytest.approx([0.0, 1.0, 1.0, 1.35, 1.0 / along])
    assert list(inside) == [True, True, True, False, True]


def test_a_pupil_the_export_did_not_widen_is_left_alone() -> None:
    state = design_state()
    system = {**zemax_system(), "aperture_value": state.fields[0].diameter_mm}

    assert scanned_pupil.raycrafter_pupil(state, state.fields[0], system, [0.5], [0.0]) is None


def test_a_ray_fan_axis_is_mapped_into_raycrafters_pupil() -> None:
    # scan_system_SL50_TL200_Cousa: the fan error was taken at Zemax's pupil values as they are
    # in RayCrafter's narrower pupil, 0.009 mm out; the points are 2/3 of Zemax's pupil in it.
    bench = Bench.from_project(DESIGN / "scanner_overfilled_gaussian.raycrafter")

    mapped = scanned_pupil.fan_at_zemax_pupil(
        bench, 0, zemax_system(), np.array([-0.9, 0.0, 0.5]), sagittal=False
    )

    assert mapped is not None
    axis, inside = mapped
    assert np.allclose(axis[1], 0.0)
    assert axis[2] == pytest.approx(
        0.5 * 1.5 / scanners.launch_window(bench.state(), bench.state().fields[0])[1]
    )
    assert list(inside) == [False, True, True]


def test_the_ray_fan_axis_of_a_pupil_the_export_did_not_widen_is_left_alone() -> None:
    bench = Bench.from_project(DESIGN / "scanner_overfilled_gaussian.raycrafter")
    system = {**zemax_system(), "aperture_value": bench.state().fields[0].diameter_mm}

    assert scanned_pupil.fan_at_zemax_pupil(bench, 0, system, np.array([0.5]), False) is None


def test_a_scan_position_with_a_refitted_spot_is_paired_at_zemaxs_points() -> None:
    # scan_system_SL50_TL200_Cousa, scan position (0, 0): RayCrafter's pupil reaches 1.5 beam radii,
    # as Zemax's does, so nothing is mapped; but the Cousa's back aperture cuts the beam and
    # RayCrafter refits its pattern to what is left, so its points are not Zemax's grid (4 of the
    # 7 lit positions did not pair). Launched at Zemax's own points, the same 127 of them get through.
    design = DESIGN.parent / "scan_system_SL50_TL200_Cousa"
    folder = design / "Zemax_reference_output/as_exported_configurations"
    system = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    rays = scan_configurations.rays_by_configuration_and_field(folder / "rays_at_image.csv")
    traced = rays[(6, 1)]
    bench = Bench(empty=True)
    bench.load_project(design / "scan_system_SL50_TL200_Cousa.raycrafter")
    index = next(
        field.index
        for field in bench.fields
        if np.allclose(field.scan_angles_deg, (0.0, 0.0), atol=1e-9)
    )

    assert scanned_pupil.rays_at_zemax_points(bench, index, system, traced) is None
    forced = scanned_pupil.rays_at_zemax_points(bench, index, system, traced, even_if_same=True)

    assert forced is not None
    assert int(forced["through"].sum()) == 127
