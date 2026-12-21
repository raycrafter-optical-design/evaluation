"""Zemax's pupil points in RayCrafter's pupil where the export widened Zemax's (raycrafter #375)."""

import json
from pathlib import Path

import numpy as np
import pytest
from raycrafter import Bench
from raycrafter.core import scanners

from evaluation_tools.from_raycrafter import scanned_pupil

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
