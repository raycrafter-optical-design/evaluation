"""Readers of Zemax's Huygens, FFT PSF and wavefront-map output (evaluation #84 and #86)."""

from __future__ import annotations

from types import SimpleNamespace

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


def hexapolar_rays(rings: int, mapping) -> dict:
    """Zemax-like rays on a hexapolar pupil, with direction cosines ``mapping(px, py)``."""
    px, py = [0.0], [0.0]
    for ring in range(1, rings + 1):
        for step in range(6 * ring):
            angle = 2 * np.pi * step / (6 * ring)
            px.append(ring / rings * np.cos(angle))
            py.append(ring / rings * np.sin(angle))
    px, py = np.array(px), np.array(py)
    direction_l, direction_m = mapping(px, py)
    return {
        "px": px,
        "py": py,
        "L": direction_l,
        "M": direction_m,
        "vignetteCode": np.zeros(len(px)),
    }


def test_a_linear_pupil_mapping_has_a_density_spread_of_one():
    rays = hexapolar_rays(10, lambda px, py: (0.3 * px, 0.3 * py))
    assert zemax.pupil_density_spread(rays) == pytest.approx(1.0, abs=1e-9)


def test_the_tangent_law_of_an_ideal_lens_at_high_na_has_the_spread_of_its_jacobian():
    # An ideal lens of focal length 1 and half aperture 0.8247 (tan theta = 0.8247 rho): the
    # direction cosines are tan / sqrt(1 + tan^2) of each ray, and J ~ 1 / (1 + tan^2)^2, so the
    # spread is (1 + 0.8247^2)^2 = 2.8 (the review of round 4 measured 2.7 on SMOD's own rays).
    scale = 0.8247

    def tangent_law(px, py):
        tangent = scale * np.hypot(px, py)
        sine = tangent / np.sqrt(1 + tangent**2)
        radius = np.maximum(np.hypot(px, py), 1e-12)
        return sine * px / radius, sine * py / radius

    spread = zemax.pupil_density_spread(hexapolar_rays(12, tangent_law))
    assert spread == pytest.approx((1 + scale**2) ** 2, rel=0.08)


def test_stopped_rays_are_left_out_of_the_density_spread_and_few_rays_give_nan():
    rays = hexapolar_rays(6, lambda px, py: (0.3 * px, 0.3 * py))
    rays["vignetteCode"][5:] = 1
    assert np.isnan(zemax.pupil_density_spread(rays))


def test_outside_zemax_range_is_zero_between_the_curves_and_the_gap_beyond_them():
    frequency = np.linspace(0, 100, 11)
    fft = {
        "Tangential": (frequency, 1 - frequency / 100),
        "Sagittal": (frequency, 1 - frequency / 100),
    }
    huygens = {
        name: (frequency, 0.9 * (1 - frequency / 100)) for name in ("Tangential", "Sagittal")
    }
    between = SimpleNamespace(
        frequency=frequency,
        tangential=0.95 * (1 - frequency / 100),
        sagittal=0.95 * (1 - frequency / 100),
    )
    assert zemax.outside_zemax_range(between, fft, huygens) == {"tangential": 0.0, "sagittal": 0.0}
    above = SimpleNamespace(
        frequency=frequency,
        tangential=1 - frequency / 100 + 0.03,
        sagittal=0.8 * (1 - frequency / 100),
    )
    gaps = zemax.outside_zemax_range(above, fft, huygens)
    assert gaps["tangential"] == pytest.approx(0.03)
    assert gaps["sagittal"] == pytest.approx(0.1)


def test_a_coarse_curve_on_a_steep_fall_is_not_outside_a_fine_one_it_equals():
    """RayCrafter's MTF is sampled coarsely, Zemax's finely: the comparison is at RayCrafter's
    frequencies, or the straight line between its first points would stand outside Zemax's
    steeply falling curve (ACL2520U at 1 deg, where a gap of 0.07 appeared that was not there)."""
    fine = np.linspace(0, 1600, 300)
    steep = np.exp(-fine / 40)
    coarse = np.linspace(0, 1600, 100)
    curves = {name: (fine, steep) for name in ("Tangential", "Sagittal")}
    ours = SimpleNamespace(
        frequency=coarse, tangential=np.exp(-coarse / 40), sagittal=np.exp(-coarse / 40)
    )
    gaps = zemax.outside_zemax_range(ours, curves, curves)
    assert max(gaps.values()) < 2e-3  # only the chords of the fine curve
