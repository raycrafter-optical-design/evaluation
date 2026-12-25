"""The Strehl ratio converged from Zemax's own OPD off the axis (evaluation #275, raycrafter #465):
against closed forms, on synthetic Zemax output whose Huygens PSF is summed here by brute force,
and each guard where it must refuse."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.converged_strehl import field_row
from evaluation_tools.from_zemax.converged_strehl_off_axis import (
    converged_off_axis_strehl,
    zemax_pupil_grid,
    zernike_term,
    zernike_wave,
)

NUMERICAL_APERTURE = 0.05
WAVELENGTH_UM = 0.55
PIXEL_UM = 1.0
EXIT_PUPIL_MM = -100.0


def cosines_at(px, py, squeeze: float = 0.0):
    """The rays' cosines, towards the axis: the sine condition, for which J is constant and the
    closed forms of an even pupil hold; ``squeeze`` crowds or spreads the rim."""
    scale = -NUMERICAL_APERTURE * (1 + squeeze * (px**2 + py**2))
    return scale * px, scale * py


def huygens_by_brute_force(coefficients: list[float], rho_most: float) -> np.ndarray:
    """|sum exp(-2 pi i W) exp(2 pi i u.r / wavelength)|² on 16 x 16 pixels, over a 1/63 pupil grid
    out to ``rho_most``, with u from ``cosines_at``."""
    step = 1 / 63
    k = np.arange(-64, 64) * step
    px, py = (values.ravel() for values in np.meshgrid(k, k))
    lit = np.hypot(px, py) <= rho_most + 1e-12
    px, py = px[lit], py[lit]
    wave = zernike_wave(np.array(coefficients))(px, py)
    along_x, along_y = cosines_at(px, py)
    image = np.zeros((16, 16))
    for row in range(16):
        for column in range(16):
            x, y = (column + 1 - 9) * PIXEL_UM, (row + 1 - 9) * PIXEL_UM
            path = (along_x * x + along_y * y) / WAVELENGTH_UM
            image[row, column] = abs(np.exp(2j * np.pi * (path - wave)).sum()) ** 2 / px.size**2
    return image


def zemax_output(
    folder: Path,
    coefficients: list[float],
    huygens: np.ndarray | None = None,
    fit_error: float = 1e-5,
    stopped_rays: int = 0,
    squeeze: float = 0.0,
    surface_type: str = "Standard",
) -> Path:
    """A minimal off-axis field of Zemax output: its Zernike terms (waves), rays aimed at the
    chief ray's point from a sphere of radius 100 mm (their cosines ``squeeze``d towards the rim),
    and a Huygens PSF (by default #287's rule: the outer half spacing left out)."""
    details = folder / "field_+2_deg"
    details.mkdir(parents=True)
    system = {
        "apodization": "Uniform",
        "afocal_image_space": False,
        "wavelengths_um": [{"wavelength": WAVELENGTH_UM, "primary": True}],
        "surfaces": [{"type": surface_type, "material": "", "index": 1.0}],
    }
    (folder / "system.json").write_text(json.dumps(system), encoding="utf-8")
    chief = "chief_x_mm,chief_y_mm,chief_z_mm,chief_l,chief_m,chief_n"
    (folder / "fields.csv").write_text(
        f"field,field_x_deg,field_y_deg,exit_pupil_position_mm,{chief}\n"
        f"2,0,2,{EXIT_PUPIL_MM},0,3.5,0,0,0,1\n",
        encoding="utf-8",
    )
    lines = ["field,field_x_deg,field_y_deg,px,py,X,Y,Z,L,M,N,opd,ErrorCode,vignetteCode"]
    places = np.linspace(-1, 1, 17)
    rays = [
        (float(px), float(py)) for px in places for py in places if math.hypot(px, py) <= 1 + 1e-9
    ]
    for number, (px, py) in enumerate(rays):
        cosines = [float(value) for value in cosines_at(px, py, squeeze)]
        axial = math.sqrt(1 - cosines[0] ** 2 - cosines[1] ** 2)
        code = 3 if number < stopped_rays else 0
        lines.append(
            f"2,0,2,{px!r},{py!r},0,3.5,0,{cosines[0]!r},{cosines[1]!r},{axial!r},0,0,{code}"
        )
    (folder / "rays_at_image.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    terms = "".join(
        f"Z {j:3d}\t{value:14.8f}\t:\t  term\n" for j, value in enumerate(coefficients, start=1)
    )
    (details / "zernike_standard.txt").write_text(
        f"Wavelength                   :\t{WAVELENGTH_UM:.4f} µm\n"
        f"RMS fit error                :\t    {fit_error:.8f} waves\n{terms}",
        encoding="utf-8",
    )
    grid = huygens_by_brute_force(coefficients, 1 - 0.5 / 63) if huygens is None else huygens
    (details / "huygens_psf.txt").write_text(
        f"{WAVELENGTH_UM:.4f} µm at 2.0000 (deg).\nData spacing is {PIXEL_UM:.3f} µm.\n"
        f"Data area is {16 * PIXEL_UM:.3f} by {16 * PIXEL_UM:.3f} µm.\n"
        f"Strehl ratio: {grid.max():.3f}\nPupil grid size: 128 by 128\n"
        "Image grid size: 16 by 16\nCenter point is: 9, 9\n",
        encoding="utf-8",
    )
    np.savetxt(details / "huygens_psf_grid.csv", grid, delimiter=",")
    return details


ABERRATION_MM = 0.15  # the rays' miss at the pupil's rim, large enough to part the two sums


def aberrated_output(folder: Path, huygens_sum: str, mirrors: int, added: list[float]) -> Path:
    """``zemax_output`` with rays that miss the chief ray's point by ``ABERRATION_MM`` rho² (px,
    py), so that the sum over the reference sphere and the planar one (#288) differ. The Huygens
    PSF is of ``huygens_sum``, summed here from each pupil point's own ray; the Zernike file holds
    the COMA wavefront plus ``added``."""
    step = 1 / 63
    k = np.arange(-64, 64) * step
    px, py = (values.ravel() for values in np.meshgrid(k, k))
    lit = np.hypot(px, py) <= 1 - step / 2 + 1e-12
    px, py = px[lit], py[lit]
    turned = (-1) ** mirrors  # Zemax's cosines run against the light after an odd number

    def ray(px, py):
        miss = ABERRATION_MM * (px**2 + py**2)
        place = np.stack([miss * px, miss * py, 0 * px], axis=-1)
        # Turned by miss / radius, so that the sphere's own directions stay even (guard (d))
        along_x, along_y = cosines_at(px, py)
        along_x = along_x + place[..., 0] / abs(EXIT_PUPIL_MM)
        along_y = along_y + place[..., 1] / abs(EXIT_PUPIL_MM)
        light = np.stack([along_x, along_y, np.sqrt(1 - along_x**2 - along_y**2)], axis=-1)
        return place, turned * light

    place, direction = ray(px, py)
    radius = abs(EXIT_PUPIL_MM)
    middle = np.sum(place * direction, axis=-1)
    # The sphere is before the image along the light: after a mirror, at z above it
    distance = middle + turned * np.sqrt(middle**2 - np.sum(place**2, axis=-1) + radius**2)
    wave = zernike_wave(np.array(COMA))(px, py)
    if huygens_sum == "planar":
        behind = distance - turned * radius - middle  # t - t_chief - d.(Q - C), along d
        wave = wave - turned * behind / (WAVELENGTH_UM * 1e-3)
        towards = turned * direction
    else:
        on_sphere = place - distance[:, None] * direction
        towards = -on_sphere / radius
    at = (np.arange(16) + 1 - 9) * PIXEL_UM
    rows = np.exp(2j * np.pi / WAVELENGTH_UM * np.outer(at, towards[:, 1]))
    columns = np.exp(2j * np.pi / WAVELENGTH_UM * np.outer(at, towards[:, 0]))
    image = np.abs((rows * np.exp(-2j * np.pi * wave)) @ columns.T) ** 2 / px.size**2

    terms = [a + b for a, b in zip(COMA, added + [0.0] * (len(COMA) - len(added)), strict=True)]
    details = zemax_output(folder, terms, huygens=image)
    system = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    system["surfaces"] = [
        {"type": "Standard", "material": "MIRROR", "index": 1.0, "radius_mm": -200.0}
    ] * mirrors + system["surfaces"]
    (folder / "system.json").write_text(json.dumps(system), encoding="utf-8")
    fields = (folder / "fields.csv").read_text(encoding="utf-8")
    fields = fields.replace(f",{EXIT_PUPIL_MM},", f",{turned * EXIT_PUPIL_MM},")
    (folder / "fields.csv").write_text(fields, encoding="utf-8")
    lines = (folder / "rays_at_image.csv").read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines[1:], start=1):
        cells = line.split(",")
        place, direction = ray(np.float64(cells[3]), np.float64(cells[4]))
        place = place + [0.0, 3.5, 0.0]  # about the chief ray's point of fields.csv
        cells[5:11] = [repr(float(value)) for value in (*place, *direction)]
        lines[number] = ",".join(cells)
    (folder / "rays_at_image.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return details


@pytest.mark.parametrize("mirrors", [0, 1])
@pytest.mark.parametrize("huygens_sum", ["planar", "spherical"])
def test_zemax_s_psf_may_be_summed_over_the_sphere_or_a_plane(tmp_path, huygens_sum, mirrors):
    result = converged_off_axis_strehl(aberrated_output(tmp_path, huygens_sum, mirrors, []))
    assert result["zemax_converged_grid_sum"] == huygens_sum
    assert result["zemax_converged_grid_rms"] < 1e-5


def test_the_converged_value_is_the_sphere_s_whichever_sum_zemax_made(tmp_path):
    sphere = converged_off_axis_strehl(aberrated_output(tmp_path / "a", "spherical", 0, []))
    plane = converged_off_axis_strehl(aberrated_output(tmp_path / "b", "planar", 0, []))
    assert plane["zemax_converged_strehl"] == sphere["zemax_converged_strehl"]


@pytest.mark.parametrize("huygens_sum", ["planar", "spherical"])
def test_a_wrong_wave_fails_both_sums(tmp_path, huygens_sum):
    details = aberrated_output(tmp_path, huygens_sum, 0, defocus_terms(0.1))
    result = converged_off_axis_strehl(details)
    assert result["zemax_converged_refused_by"] == "its PSF not reproduced"
    assert "over a plane" in result["zemax_converged_not_computed"]


def defocus_terms(waves: float) -> list[float]:
    """Zernike terms of W = waves x rho² (less its piston): Z4 is sqrt(3) (2 rho² - 1)."""
    return [0.0, 0.0, 0.0, waves / (2 * math.sqrt(3))]


COMA = [0.0, 0.02, 0.05, 0.08, 0.0, 0.03, 0.09, 0.0]


def test_the_zernike_terms_are_zemax_s():
    # as Zemax prints them: Z5 sin 2A, Z6 cos 2A, Z7 (3p³ - 2p) sin A, Z11 the first spherical
    assert [zernike_term(j) for j in (1, 2, 3, 4, 5, 6, 7, 8, 11)] == [
        (0, 0, ""),
        (1, 1, "cos"),
        (1, 1, "sin"),
        (2, 0, ""),
        (2, 2, "sin"),
        (2, 2, "cos"),
        (3, 1, "sin"),
        (3, 1, "cos"),
        (4, 0, ""),
    ]
    px, py = np.array([0.3]), np.array([0.4])  # rho 0.5, sin A 0.8
    wave = zernike_wave(np.array([0, 0, 0, 0, 0, 0, 1.0]))(px, py)
    assert math.isclose(wave[0], math.sqrt(8) * (3 * 0.125 - 2 * 0.5) * 0.8)


def test_the_converged_value_is_the_closed_form_and_not_the_huygens_figure(tmp_path):
    details = zemax_output(tmp_path, defocus_terms(0.4))
    result = converged_off_axis_strehl(details)
    exact = (math.sin(0.4 * math.pi) / (0.4 * math.pi)) ** 2
    assert math.isclose(result["zemax_converged_strehl"], exact, abs_tol=1e-6)
    assert math.isclose(result["zemax_converged_peak"], exact, abs_tol=1e-6)
    assert math.isclose(result["zemax_converged_even_weight"], exact, abs_tol=1e-6)
    huygens = np.loadtxt(details / "huygens_psf_grid.csv", delimiter=",").max()
    assert huygens - exact > 0.005  # the grid without its rim is high, by more than a match
    assert result["zemax_converged_grid_rms"] < 1e-6
    assert result["zemax_converged_off_axis"] and result["zemax_converged_rim_spread"] == 0


def test_a_peak_between_two_pixels_is_kept_apart_from_the_brightest_pixel(tmp_path):
    # Z2 = 2 rho cos A: a pure tilt that moves a perfect PSF by half a pixel in x
    tilt = PIXEL_UM / 2 * NUMERICAL_APERTURE / WAVELENGTH_UM / 2
    result = converged_off_axis_strehl(zemax_output(tmp_path, [0.0, tilt]))
    assert math.isclose(result["zemax_converged_peak"], 1.0, abs_tol=1e-6)
    assert 0.9 < result["zemax_converged_strehl"] < 0.999


def test_a_lopsided_wavefront_is_accepted_only_the_right_way_round(tmp_path):
    ours = huygens_by_brute_force(COMA, 1 - 0.5 / 63)
    assert "zemax_converged_strehl" in converged_off_axis_strehl(zemax_output(tmp_path / "a", COMA))
    turned = zemax_output(tmp_path / "b", COMA, huygens=np.roll(ours[::-1, ::-1], 1, axis=(0, 1)))
    assert "zemax_converged_not_computed" in converged_off_axis_strehl(turned)


@pytest.mark.parametrize(
    ("change", "refused_by", "reason"),
    [
        ({"stopped_rays": 1}, "rays stopped", "1 of Zemax's"),
        ({"fit_error": 1.1e-3}, "poor Zernike fit", "1.1e-03 waves"),
        ({"squeeze": 0.05}, "uneven pupil", "density varies 1.2"),
        ({"surface_type": "Paraxial"}, "ideal lens", "raycrafter #510"),
        # Zemax's sum with the rim kept: not the rule, so not the cause it is claimed to be
        ({"huygens": huygens_by_brute_force(COMA, 1.0)}, "its PSF not reproduced", "peak"),
    ],
)
def test_each_guard_refuses(tmp_path, change, refused_by, reason):
    result = converged_off_axis_strehl(zemax_output(tmp_path, COMA, **change))
    assert "zemax_converged_strehl" not in result and result["zemax_converged_off_axis"]
    assert result["zemax_converged_refused_by"] == refused_by
    assert reason in result["zemax_converged_not_computed"]


def test_the_pupil_grid_leaves_out_the_outer_half_spacing():
    x, y = zemax_pupil_grid(128)
    assert np.hypot(x, y).max() <= 1 - 0.5 / 63 + 1e-9 and np.isclose(
        np.sort(np.unique(x))[1], -61 / 63
    )


def test_fold_smod45_stays_on_zemax_s_huygens_figure():
    # Off its axis Zemax's OPD at the ideal objective does not fit Zemax's own rays (raycrafter
    # #510, #199), so it is no referee. Its pupil is uneven as well (2.9 to 3.2).
    folder = REPO_ROOT / "designs/from_raycrafter/fold_SMOD45/Zemax_reference_output/as_exported"
    for field in ("5", "6p5", "7", "10"):
        result = converged_off_axis_strehl(folder / f"field_+{field}_deg")
        assert result["zemax_converged_refused_by"] == "ideal lens"


@pytest.mark.parametrize(
    "folder",
    [
        "from_raycrafter/refractor_ed_4in_f7/Zemax_reference_output/as_exported/field_+0p5_deg",
        "from_raycrafter/refractor_triplet_4in_f7/Zemax_reference_output/as_exported/field_+0p5_deg",
        "from_raycrafter/refractor_triplet_4in_f4/Zemax_reference_output/as_exported/field_+0p5_deg",
        "from_raycrafter/asphere_AL2550G/Zemax_reference_output/as_exported/field_+1_deg",
        "from_zemax/twinkle_scan_lens/Zemax_reference_output/field_sweep_flat_image/field_+11_deg",
    ],
)
def test_the_zernike_wavefront_is_that_of_zemax_s_rays_out_to_the_rim(folder):
    # Zemax's Huygens grid leaves the rim out, so giving its PSF back says nothing about the rim,
    # which is what the converged value adds. Zemax's own rays reach it.
    details = REPO_ROOT / "designs" / folder
    field = field_row(details)["field"]
    rays = [
        ray
        for ray in zemax.read_table(details.parent / "rays_at_image.csv")
        if ray["field"] == field
    ]
    px, py, opd = (np.array([ray[name] for ray in rays]) for name in ("px", "py", "opd"))
    wave = zernike_wave(zemax.zernike_coefficients(details / "zernike_standard.txt"))(px, py)
    departure = wave - opd - np.mean(wave - opd)  # the fit's piston
    assert np.count_nonzero(np.hypot(px, py) > 1 - 0.5 / 63) >= 60
    assert np.max(np.abs(departure)) < 1e-4
