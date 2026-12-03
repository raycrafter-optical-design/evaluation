"""Readers of Zemax's Huygens, FFT PSF and wavefront-map output (evaluation #84 and #86)."""

from __future__ import annotations

import numpy as np
import pytest

from evaluation_tools.from_zemax import zemax_reference as zemax


def write_grid(path, values: np.ndarray) -> None:
    lines = ["# description: test", "# min_x: -1", "# dx: 1"]
    lines += [",".join("nan" if np.isnan(v) else f"{v:.12g}" for v in row) for row in values]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def disc(size: int) -> np.ndarray:
    line = np.linspace(-1, 1, size)
    x, y = np.meshgrid(line, line)
    return np.hypot(x, y) <= 1


def test_the_huygens_pixel_is_read_from_the_text(tmp_path):
    text = tmp_path / "huygens_psf.txt"
    text.write_text("0.5550 µm at 2.0 (deg).\nData spacing is 4.000 µm.\n", encoding="utf-8")
    assert zemax.huygens_pixel_um(text) == 4.0
    text.write_text("nothing\n", encoding="utf-8")
    with pytest.raises(ValueError):
        zemax.huygens_pixel_um(text)


def test_a_perfect_wavefront_map_has_a_strehl_ratio_of_one_and_tilt_does_not_change_it(tmp_path):
    inside = disc(32)
    line = np.linspace(-1, 1, 32)
    x, _ = np.meshgrid(line, line)
    for tilt_waves in (0.0, 3.0):
        values = np.where(inside, tilt_waves * x, np.nan)
        write_grid(tmp_path / "wavefront_map_grid.csv", values)
        assert zemax.wavefront_map_strehl(tmp_path / "wavefront_map_grid.csv") == pytest.approx(
            1.0, abs=2e-3
        )


def test_a_small_aberration_has_the_strehl_ratio_of_marechal(tmp_path):
    # 0.05 waves rms of spherical aberration: S = exp(-(2 pi sigma)^2) = 0.906
    line = np.linspace(-1, 1, 64)
    x, y = np.meshgrid(line, line)
    radius_squared = x**2 + y**2
    raw = radius_squared**2 - radius_squared + 1 / 6  # zero mean over the disc
    inside = disc(64)
    sigma = np.sqrt(np.mean(raw[inside] ** 2))
    values = np.where(inside, 0.05 * raw / sigma, np.nan)
    write_grid(tmp_path / "wavefront_map_grid.csv", values)
    found = zemax.wavefront_map_strehl(tmp_path / "wavefront_map_grid.csv")
    assert found == pytest.approx(np.exp(-((2 * np.pi * 0.05) ** 2)), abs=5e-3)


def test_an_empty_wavefront_map_has_no_light_and_no_strehl_ratio(tmp_path):
    write_grid(tmp_path / "wavefront_map_grid.csv", np.full((8, 8), np.nan))
    assert not zemax.wavefront_map_has_light(tmp_path / "wavefront_map_grid.csv")
    with pytest.raises(ValueError, match="no wavefront"):
        zemax.wavefront_map_strehl(tmp_path / "wavefront_map_grid.csv")


def rays_on(px: np.ndarray, py: np.ndarray, l_of, m_of) -> dict[str, np.ndarray]:
    return {
        "px": px,
        "py": py,
        "L": l_of(px, py),
        "M": m_of(px, py),
        "vignetteCode": np.zeros_like(px),
    }


def test_a_linear_pupil_mapping_has_no_residual_and_a_curved_one_has_some():
    line = np.linspace(-1, 1, 21)
    px, py = (each.ravel() for each in np.meshgrid(line, line))
    linear = rays_on(px, py, lambda x, y: 0.3 * x + 0.01, lambda x, y: 0.3 * y)
    assert zemax.pupil_mapping_residual(linear) == pytest.approx(0.0, abs=1e-12)
    curved = rays_on(px, py, lambda x, y: 0.3 * x + 0.03 * x**3, lambda x, y: 0.3 * y)
    # the plane fit leaves a few percent of the half range of L
    assert 0.01 < zemax.pupil_mapping_residual(curved) < 0.2


def test_rays_that_are_stopped_do_not_count_in_the_pupil_mapping():
    line = np.linspace(-1, 1, 21)
    px, py = (each.ravel() for each in np.meshgrid(line, line))
    rays = rays_on(px, py, lambda x, y: 0.3 * x, lambda x, y: 0.3 * y)
    rays["L"] = rays["L"].copy()
    rays["L"][0] = 5.0  # a wild value, on a ray that is stopped
    rays["vignetteCode"] = rays["vignetteCode"].copy()
    rays["vignetteCode"][0] = 1
    assert zemax.pupil_mapping_residual(rays) == pytest.approx(0.0, abs=1e-12)
    assert math_is_nan(zemax.pupil_mapping_residual({**rays, "vignetteCode": rays["px"] * 0 + 1}))


def math_is_nan(value: float) -> bool:
    return value != value


def test_zemax_own_fft_and_huygens_mtf_difference_is_the_largest_per_direction():
    frequency = np.array([0.0, 10.0, 20.0, 30.0])
    fft = {
        "Tangential": (frequency, np.array([1.0, 0.9, 0.8, 0.7])),
        "Sagittal": (frequency, np.array([1.0, 0.9, 0.8, 0.7])),
    }
    huygens = {
        "Tangential": (frequency[:3], np.array([1.0, 0.8, 0.7])),  # ends at 20: 30 is left out
        "Sagittal": (frequency[:3], np.array([1.0, 0.9, 0.8])),
    }
    result = zemax.fft_huygens_difference(fft, huygens)
    assert result["tangential"] == pytest.approx(0.1)
    assert result["sagittal"] == pytest.approx(0.0, abs=1e-12)
