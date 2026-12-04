"""Optiland's own field curvature and distortion are read at the file's primary wavelength, as
Zemax's plots are, even where the primary is not the first wavelength (it is the second in
organgrinder_75mm_scan_lens, whose field curvature was 0.12 mm off at the first)."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
from optiland import analysis
from optiland.optic import Optic

from evaluation_tools.from_zemax.compare_optiland import compare_field_curvature

ANGLES_DEG = [0.0, 2.5, 5.0]


def singlet_with_primary_second() -> Optic:
    """A BK7 singlet at f/10 with two wavelengths, the primary one second."""
    optic = Optic()
    optic.surfaces.add(index=0, thickness=np.inf)
    optic.surfaces.add(index=1, thickness=5, radius=50, is_stop=True, material="N-BK7")
    optic.surfaces.add(index=2, thickness=95, radius=-50)
    optic.surfaces.add(index=3)
    optic.set_aperture(aperture_type="EPD", value=10)
    optic.fields.set_type("angle")
    for angle in (0.0, 5.0):
        optic.fields.add(y=angle)
    optic.wavelengths.add(value=0.45)
    optic.wavelengths.add(value=0.65, is_primary=True)
    return optic


def write_flat_curves(folder: Path) -> None:
    """A Zemax field curvature table of zeros (only its angles are used here)."""
    with (folder / "field_curvature_distortion_f_tan_curves.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["plot", "description", "curve", "x_label", "x", "y"])
        for curve in ("Tan Shift", "Sag Shift"):
            for angle in ANGLES_DEG:
                writer.writerow([0, "Field curvature", curve, "Angle", angle, 0.0])


def test_optilands_own_field_curvature_is_at_the_primary_wavelength(tmp_path):
    optic = singlet_with_primary_second()
    write_flat_curves(tmp_path)
    data: dict = {}

    compare_field_curvature(optic, tmp_path, data, largest=ANGLES_DEG[-1])

    own_tangential = data["field_curvature"]["own"][0]
    primary = analysis.FieldCurvature(optic, wavelengths=[0.65], num_points=3).data[0][0]
    first = analysis.FieldCurvature(optic, num_points=3).data[0][0]
    assert np.allclose(own_tangential, np.ravel(primary))
    assert not np.allclose(own_tangential, np.ravel(first), atol=1e-3)  # colour moves the focus
