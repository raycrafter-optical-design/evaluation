"""A black-box design's Zemax system rebuilt in Optiland (``surrogate_system``), and the
apodization weighting the comparison with Zemax uses, on a synthetic lens."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pytest
from test_blackbox_surrogate import synthetic

from evaluation_tools.blackbox import surrogate_system
from evaluation_tools.blackbox.optiland_import import build_optic
from evaluation_tools.from_zemax import compare_optiland, compare_optiland_wavefront

# The synthetic lens: input plane at 0, output plane at 10 mm, image at 60 mm (as in its file).
# Zemax-like surfaces: object, stop (input plane), a dummy, the box, output plane, image.
SURFACE_Z_MM = {1: 0.0, 2: 3.0, 3: 5.0, 4: 10.0, 5: 60.0}
BOX = 3


def zemax_folder(tmp_path: Path, apodization: str = "Uniform", image_z_mm: float = 60.0) -> Path:
    """A system folder as ``make_zemax_reference.py`` writes it, for the synthetic lens."""
    folder = tmp_path / "own_fields"
    folder.mkdir()
    types = {BOX: "Black Box Lens"}
    surfaces = [
        {"surface": number, "type": types.get(number, "Standard"), "is_stop": number == 1}
        for number in range(6)
    ]
    description = {
        "aperture_type": "EntrancePupilDiameter",
        "aperture_value": 4.0,
        "field_type": "Angle",
        "fields": [{"x": 0.0, "y": 0.0}, {"x": 0.0, "y": 5.0}],
        "wavelengths_um": [{"wavelength": 0.8, "primary": True}],
        "apodization": apodization,
        "apodization_factor": 1.0 if apodization == "Gaussian" else 0.0,
        "surfaces": surfaces,
    }
    (folder / "system.json").write_text(json.dumps(description), encoding="utf-8")
    positions = {**SURFACE_Z_MM, 5: image_z_mm}
    with (folder / "surfaces.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, ["field", "surface", "global_x_mm", "global_y_mm", "global_z_mm"]
        )
        writer.writeheader()
        for field in (1, 2):
            for number, z in positions.items():
                writer.writerow(
                    {
                        "field": field,
                        "surface": number,
                        "global_x_mm": 0,
                        "global_y_mm": 0,
                        "global_z_mm": z,
                    }
                )
    return folder


def image_points(optic, hy: float, px: np.ndarray, py: np.ndarray) -> np.ndarray:
    """Where rays of one field land on the last surface."""
    optic.trace_generic(np.zeros_like(px), np.zeros_like(px) + hy, px, py, 0.8)
    return np.column_stack([optic.surfaces.x[-1], optic.surfaces.y[-1]])


def test_the_box_traces_the_same_from_where_zemax_puts_it(tmp_path):
    surrogate = synthetic()
    rebuilt = surrogate_system.build_like_zemax(surrogate, zemax_folder(tmp_path))
    alone = build_optic(surrogate, 4.0, [0.0, 5.0], 0.8)  # the box on the input plane
    assert len(rebuilt.surfaces) == 6

    angle = np.linspace(0, 2 * np.pi, 13)
    px, py = 0.9 * np.cos(angle), 0.9 * np.sin(angle)
    for hy in (0.0, 1.0):
        np.testing.assert_allclose(
            image_points(rebuilt, hy, px, py), image_points(alone, hy, px, py), atol=1e-9
        )


def test_a_system_that_does_not_fit_the_surrogate_is_refused(tmp_path):
    with pytest.raises(ValueError, match="image"):
        surrogate_system.build_like_zemax(synthetic(), zemax_folder(tmp_path, image_z_mm=61.0))


def test_zemax_gaussian_apodization_becomes_the_same_intensity():
    # Zemax's factor 1: intensity exp(-2 r**2), so 1/e**2 at the rim
    sigma = surrogate_system.gaussian_sigma(1.0)
    assert sigma == pytest.approx(0.5)
    assert np.exp(-1.0 / (2 * sigma**2)) == pytest.approx(np.exp(-2.0))


def test_the_strehl_reference_of_a_perfect_gaussian_pupil(tmp_path):
    optic = surrogate_system.build_like_zemax(
        synthetic(), zemax_folder(tmp_path, apodization="Gaussian")
    )
    # mean amplitude exp(-r**2) over the unit disc is 1 - 1/e
    expected = (1 - np.exp(-1.0)) ** 2
    reference = compare_optiland_wavefront.apodization_strehl_reference(optic)
    assert reference == pytest.approx(expected, rel=2e-3)


def test_rms_spot_is_weighted_by_the_apodization_and_unchanged_without(tmp_path):
    uniform_dir, gaussian_dir = tmp_path / "uniform", tmp_path / "gaussian"
    uniform_dir.mkdir()
    gaussian_dir.mkdir()
    uniform = surrogate_system.build_like_zemax(synthetic(), zemax_folder(uniform_dir))
    gaussian = surrogate_system.build_like_zemax(
        synthetic(), zemax_folder(gaussian_dir, apodization="Gaussian")
    )
    assert compare_optiland_wavefront.apodization_strehl_reference(uniform) == 1.0

    quadrature = compare_optiland.QUADRATURE
    px, py, weight = quadrature["px"], quadrature["py"], quadrature["weight"]
    x, y = image_points(uniform, 1.0, px, py).T

    def rms(weights: np.ndarray) -> float:
        weights = weights / weights.sum()
        return float(np.sqrt(weights @ ((x - weights @ x) ** 2 + (y - weights @ y) ** 2)))

    assert compare_optiland.rms_spot(uniform, 1.0) == pytest.approx(rms(weight), rel=1e-12)
    intensity = np.exp(-2.0 * (px**2 + py**2))
    assert compare_optiland.rms_spot(gaussian, 1.0) == pytest.approx(
        rms(weight * intensity), rel=1e-9
    )
