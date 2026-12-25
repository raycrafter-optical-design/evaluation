"""The on-axis Strehl ratio converged from Zemax's own OPD (evaluation #287, #288), against
answers known in closed form, and its checks on synthetic Zemax output."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy.integrate import trapezoid
from scipy.special import fresnel, j0

from evaluation_tools.from_zemax.converged_strehl import (
    converged_axial_strehl,
    radial_strehl,
    rim_of_light,
    zemax_map_coordinates,
)


def defocus_strehl(waves: float) -> float:
    """Closed form: W = w rho^2 over a uniform disc gives |(e^{2 pi i w} - 1) / (2 pi i w)|^2,
    sinc^2(pi w), at the centre."""
    return (math.sin(math.pi * waves) / (math.pi * waves)) ** 2


def spherical_strehl(waves: float) -> float:
    """Closed form: W = w rho^4. With u = rho^2 the centre's field is the integral of
    exp(2 pi i w u^2) du over 0..1, a Fresnel integral: sqrt(1 / (4 w)) (C(x) + i S(x)) with
    x = 2 sqrt(w)."""
    s, c = fresnel(2 * math.sqrt(waves))
    return (c**2 + s**2) / (4 * waves)


def test_a_pure_defocus_gives_sinc_squared():
    for waves in (0.05, 0.2, 0.35):
        result = radial_strehl(lambda rho, w=waves: w * rho**2)
        assert math.isclose(result["at_centre"], defocus_strehl(waves), rel_tol=1e-9)
        assert result["strehl"] >= result["at_centre"]
    # small enough that the peak is the centre: the largest value is that
    assert math.isclose(radial_strehl(lambda rho: 0.2 * rho**2)["strehl"], defocus_strehl(0.2))


def test_pure_spherical_aberration_gives_the_fresnel_integral():
    for waves in (0.1, 0.25, 0.5):
        result = radial_strehl(lambda rho, w=waves: w * rho**4)
        assert math.isclose(result["at_centre"], spherical_strehl(waves), rel_tol=1e-9)


def test_a_wave_of_defocus_is_dark_at_the_centre_and_brightest_on_a_ring():
    # sinc^2(pi) = 0: the centre is dark, so the Strehl ratio, read at the brightest point as
    # Zemax and RayCrafter read it, is on a ring (evaluation #288, the brightest pixel)
    result = radial_strehl(lambda rho: 1.0 * rho**2)
    assert result["at_centre"] < 1e-12
    assert result["peak_v"] > 0
    # the ring's peak, worked out independently (a fine trapezoid sum, over a fine grid of v)
    rho = np.linspace(0, 1, 20001)

    def intensity(v: float) -> float:
        field = np.exp(2j * np.pi * rho**2) * j0(v * rho) * 2 * rho
        return abs(trapezoid(field, rho)) ** 2

    brute = max(intensity(v) for v in np.linspace(0, 20, 4001))
    assert math.isclose(result["strehl"], brute, rel_tol=1e-4)


def test_a_cut_pupil_is_integrated_to_its_rim_and_the_amplitude_is_used():
    # A rim at 0.5 of the pupil with W = w rho^2: the same as defocus w/4 over its own disc
    result = radial_strehl(lambda rho: 0.8 * rho**2, rim=0.5)
    assert math.isclose(result["at_centre"], defocus_strehl(0.2), rel_tol=1e-9)
    # A flat wavefront is perfect whatever the amplitude
    assert math.isclose(
        radial_strehl(lambda rho: 0 * rho, amplitude=lambda rho: np.exp(-(rho**2)))["strehl"], 1
    )


def test_the_map_grid_is_zemax_s_with_the_rim_points_kept():
    coordinate = zemax_map_coordinates(64)
    assert coordinate[32] == 0 and math.isclose(coordinate[63], 1) and coordinate[0] < -1


def even_light(rho: float) -> float:
    """sin(angle) for which an even pupil weighs evenly (J constant): the sine
    condition. The closed forms of an even pupil then hold. NA 0.3."""
    return 0.3 * rho


def tangent_law(rho: float) -> float:
    """sin(angle) of a paraxial (ideal) lens, tan(angle) = rho: NA 0.707 at the rim."""
    return rho / math.hypot(1, rho)


RAYS_HEADER = "field,field_x_deg,field_y_deg,px,py,X,Y,Z,L,M,N,opd,ErrorCode,vignetteCode"


def zemax_output(
    folder: Path, wave, rim: float = 1.0, fan_halves_differ: float = 0.0, sine=even_light
) -> Path:
    """A minimal field folder of Zemax output with the wavefront ``wave(rho)`` (waves) cut at
    ``rim``: Huygens PSF text, OPD fans and a 64 x 64 Wavefront Map, ``system.json``, and the
    rays, from a sphere of radius 100 mm at sin(angle) = ``sine(rho)`` to its centre."""
    details = folder / "field_+0_deg"
    details.mkdir(parents=True)
    system = {"apodization": "Uniform", "surfaces": [{"type": "Standard", "material": ""}]}
    (folder / "system.json").write_text(json.dumps(system), encoding="utf-8")
    (folder / "fields.csv").write_text(
        "field,field_x_deg,field_y_deg,exit_pupil_position_mm,chief_x_mm,chief_y_mm,chief_z_mm,"
        "chief_l,chief_m,chief_n\n1,0,0,-100,0,0,0,0,0,1\n",
        encoding="utf-8",
    )
    rays = [RAYS_HEADER]
    for rho in np.linspace(-1, 1, 41).tolist():
        cosine_m = -sine(rho)
        stopped = 3 if abs(rho) > rim + 1e-12 else 0
        rays.append(f"1,0,0,0,{rho},0,0,0,0,{cosine_m},{math.sqrt(1 - cosine_m**2)},0,0,{stopped}")
    (folder / "rays_at_image.csv").write_text("\n".join(rays) + "\n", encoding="utf-8")
    (details / "huygens_psf.txt").write_text(
        "Listing of Huygens PSF Data\n\n0.5500 µm at 0.0000 (deg).\nStrehl ratio: 0.500\n",
        encoding="utf-8",
    )
    lines = ["plot,description,curve,x_label,x,y"]
    for plot, kind in ((0, "Tangential"), (1, "Sagittal")):
        for x in np.linspace(-1, 1, 101):
            value = wave(abs(x)) + (fan_halves_differ if plot == 1 else 0.0)
            text = "" if abs(x) > rim + 1e-12 else repr(float(value))
            lines.append(
                f'{plot},"{kind} fan, field number 1 = 0.0000 (deg)",0.550000,Pupil,'
                f"{float(x)!r},{text}"
            )
    (details / "opd_fan_curves.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    coordinate = zemax_map_coordinates(64)
    x, y = np.meshgrid(coordinate, coordinate)
    radius = np.hypot(x, y)
    values = np.where(radius <= rim + 1e-12, wave(radius), np.nan)
    header = "".join(f"# {key}: {value}\n" for key, value in (("nx", 64), ("ny", 64)))
    rows = "\n".join(",".join("nan" if np.isnan(v) else repr(float(v)) for v in r) for r in values)
    (details / "wavefront_map_grid.csv").write_text(header + rows + "\n", encoding="utf-8")
    return details


def test_converged_from_synthetic_zemax_output_is_the_closed_form(tmp_path):
    details = zemax_output(tmp_path / "defocus", lambda rho: 0.2 * rho**2)
    result = converged_axial_strehl(details)
    assert math.isclose(result["zemax_converged_strehl"], defocus_strehl(0.2), rel_tol=1e-6)
    assert result["zemax_converged_rim"] == 1.0 and result["zemax_converged_rim_spread"] == 0.0


def test_the_light_is_conserved_over_the_reference_sphere(tmp_path):
    # Under the tangent law a ring counts by sqrt(J) rho drho = tan(angle) d(angle), which is
    # d(ln(1 + rho^2)) / 2. With W = 0.2 t, t being that quantity from 0 at the centre to 1 at the
    # rim, the closed form is sinc^2(0.2 pi) (raycrafter #580); every ray the same gives another.
    def light(rho):
        return np.log(1 + rho**2) / math.log(2)

    details = zemax_output(tmp_path, lambda rho: 0.2 * light(rho), sine=tangent_law)
    result = converged_axial_strehl(details)
    assert math.isclose(result["zemax_converged_at_centre"], defocus_strehl(0.2), rel_tol=1e-5)
    assert abs(result["zemax_converged_even_weight"] - defocus_strehl(0.2)) > 1e-3


def test_no_converged_value_without_the_rays_that_weigh_the_pupil(tmp_path):
    details = zemax_output(tmp_path, lambda rho: 0.2 * rho**2)
    (tmp_path / "rays_at_image.csv").unlink()
    assert "no rays" in converged_axial_strehl(details)["zemax_converged_not_computed"]


def test_a_cut_pupil_s_rim_is_read_from_the_map_with_how_much_it_moves_the_strehl_ratio(tmp_path):
    details = zemax_output(tmp_path / "cut", lambda rho: 0.5 * rho**4, rim=0.75)
    result = converged_axial_strehl(details)
    coordinate = zemax_map_coordinates(64)
    radius = np.hypot(*np.meshgrid(coordinate, coordinate))
    lower, upper = rim_of_light(np.where(radius <= 1.0, 0.0, np.nan))
    assert lower <= 1.0 < upper  # an uncut map: the light reaches the pupil's own rim
    assert 0.74 < result["zemax_converged_rim"] < 0.76
    assert result["zemax_converged_rim_spread"] > 0
    exact = spherical_strehl(0.5 * 0.75**4)  # w rho^4 over rho <= 0.75 is (w 0.75^4) u^2
    assert abs(result["zemax_converged_strehl"] - exact) < result["zemax_converged_rim_spread"]


def test_no_converged_value_where_the_field_is_not_round_the_axis(tmp_path):
    details = zemax_output(tmp_path / "skew", lambda rho: 0.2 * rho**2, fan_halves_differ=0.01)
    result = converged_axial_strehl(details)
    assert "not round the axis" in result["zemax_converged_not_computed"]


def test_no_converged_value_off_the_axis(tmp_path):
    details = zemax_output(tmp_path / "axis", lambda rho: 0.2 * rho**2)
    moved = details.with_name("field_+2_deg")
    details.rename(moved)
    assert converged_axial_strehl(moved) == {"zemax_converged_not_computed": "not on the axis"}


def test_no_converged_value_where_zemax_could_not_trace_rays_of_the_field(tmp_path):
    # scan_system_SL50_TL200_Cousa: 162 of Zemax's 331 rays on the axis carry an ErrorCode, so
    # the edge of its light is where its trace breaks down, not a rim (evaluation #294)
    details = zemax_output(tmp_path / "lost", lambda rho: 0.2 * rho**2)
    rays = (details.parent / "rays_at_image.csv").read_text(encoding="utf-8")
    rays += "2,0,1,1,0,0,0,0,0,0,1,0,6,0\n"  # another field's lost ray does not count
    lost_ray, stopped_ray = "1,0,0,1,0,0,0,0,0,0,1,0,2,0\n", "1,0,0,1,0,0,0,0,0,0,1,0,0,3\n"
    (details.parent / "rays_at_image.csv").write_text(rays + lost_ray, encoding="utf-8")
    result = converged_axial_strehl(details)
    assert "could not trace 1 of its rays" in result["zemax_converged_not_computed"]
    # a ray stopped by an aperture (vignetteCode) is not lost: the rim is integrated to
    stopped = zemax_output(tmp_path / "stopped", lambda rho: 0.2 * rho**2)
    (stopped.parent / "rays_at_image.csv").write_text(rays + stopped_ray, encoding="utf-8")
    assert "zemax_converged_strehl" in converged_axial_strehl(stopped)


def test_a_configuration_s_folder_reads_the_run_s_system_json_one_folder_up(tmp_path):
    details = zemax_output(tmp_path / "run" / "configuration_3", lambda rho: 0.2 * rho**2)
    (details.parent / "system.json").rename(tmp_path / "run" / "system.json")
    # (a configuration's run has no rays of its own; these are beside the field's folder)
    assert "zemax_converged_strehl" in converged_axial_strehl(details)
