"""The Diesel2p design's checks that need no Zemax: the glasses and lenses typed again from the
paper, and the exported file traced by plain vector refraction."""

from __future__ import annotations

import math

import numpy as np
import pytest

from evaluation_tools.from_raycrafter import (
    diesel2p_snell_check,
    diesel2p_wave_check,
    diffracted_stop,
    zmx_plain_trace,
)

# The run with an evenly lit beam is in superseded/, which a sparse checkout may leave out
reads_the_even_beam = pytest.mark.skipif(
    not (diesel2p_wave_check.EVEN_BEAM / "diesel2p.zmx").exists(), reason="superseded/ is left out"
)

# The makers' catalogue values: n_d and V_d
CATALOGUE = {
    "S-PHM52": (1.61800, 63.3),
    "S-LAH53": (1.80610, 40.9),
    "S-TIH6": (1.80518, 25.4),
    "S-TIH53": (1.84666, 23.8),
    "S-FPL51": (1.49700, 81.5),
    "N-SF57": (1.84666, 23.8),
    "N-BK7": (1.51680, 64.2),
    "N-SK2": (1.60738, 56.7),
    "LF5": (1.58144, 40.9),
}

# One mirror that turns the light down, then a singlet's back face: a break before and after the
# mirror, and a second configuration with the mirror turned further about the same axis.
FOLDED = """VERS 240000 3 0
ENPD 2.0
SURF 0
  TYPE STANDARD
  CURV 0.0
  DISZ INFINITY
SURF 1
  TYPE STANDARD
  STOP
  CURV 0.0
  DISZ 10.0
SURF 2
  TYPE COORDBRK
  CURV 0.0
  PARM 3 -45.0
  DISZ 0
SURF 3
  TYPE STANDARD
  CURV 0.0
  GLAS MIRROR 0 0 1.5 40
  SQAP 5.0 5.0 0
  DISZ 0
SURF 4
  TYPE COORDBRK
  CURV 0.0
  PARM 3 -45.0
  DISZ -20.0
SURF 5
  TYPE STANDARD
  CURV 0.0
  CLAP 0 4.0
  DISZ 0
MNUM 2 1
PRAM   2   1 -4.500000000000E+01 0 3 0 1 1 1.0 0.0 0 "" 0
PRAM   2   2 -4.400000000000E+01 0 3 0 1 1 1.0 0.0 0 "" 0
"""


def test_the_glass_formulas_give_the_makers_catalogue_values(monkeypatch):
    lines = {}
    for name, wavelength_um in (("d", 0.5875618), ("F", 0.4861327), ("C", 0.6562725)):
        monkeypatch.setattr(diesel2p_snell_check, "WAVELENGTH_UM", wavelength_um)
        lines[name] = {glass: diesel2p_snell_check.refractive_index(glass) for glass in CATALOGUE}
    for glass, (index_d, abbe) in CATALOGUE.items():
        assert lines["d"][glass] == pytest.approx(index_d, abs=1e-5)
        dispersion = lines["F"][glass] - lines["C"][glass]
        assert (lines["d"][glass] - 1.0) / dispersion == pytest.approx(abbe, abs=0.1)


def test_the_printed_tables_traced_again_are_raycrafters_diesel2p():
    assert diesel2p_snell_check.main() == 0


def test_the_exported_file_has_raycrafters_rays_in_every_configuration():
    entries = zmx_plain_trace.compare_with_raycrafter("diesel2p")
    assert len(entries) == 9
    assert max(entry["worst_mm"] for entry in entries) < zmx_plain_trace.AGREE_MM
    assert [entry["differ"] for entry in entries] == [0] * 9
    # The corners of the scan, and only they, lose light
    for entry in entries:
        assert (entry["through"] < 331) == all(entry["angles_deg"])


def test_the_plain_trace_follows_a_mirror_its_breaks_and_its_configurations():
    file = zmx_plain_trace.read_file(FOLDED)
    x_mm, y_mm = np.array([0.0, 1.0, 4.5]), np.array([0.0, 0.5, 0.0])

    points, through, stopped_at, *_ = zmx_plain_trace.trace(
        zmx_plain_trace.in_configuration(file, 1), x_mm, y_mm
    )
    np.testing.assert_allclose(points[:, 0], x_mm, atol=1e-12)
    np.testing.assert_allclose(np.abs(points[:, 1]), y_mm, atol=1e-12)
    assert through.tolist() == [True, True, False]
    assert stopped_at[5].tolist() == [False, False, True]  # outside the round opening

    points, *_ = zmx_plain_trace.trace(zmx_plain_trace.in_configuration(file, 2), x_mm, y_mm)
    # The mirror and all behind it turn by 1 degree, the light by 2: it leaves 1 degree off
    assert abs(points[0, 1]) == pytest.approx(20.0 * math.tan(math.radians(1.0)), rel=1e-9)


def test_the_plain_trace_refuses_what_it_does_not_follow():
    with pytest.raises(ValueError, match="not followed"):
        zmx_plain_trace.read_file(FOLDED.replace("TYPE STANDARD\n  STOP", "TYPE TOROIDAL\n  STOP"))


@reads_the_even_beam
def test_the_plane_waves_mtf_is_that_of_the_beams_na_and_a_little_below_a_perfect_lens():
    """``diesel2p_wave_check``: 1 at 0, nothing past 2 NA / wavelength, under the limit between."""
    end_per_mm = 2 * 0.5229478 / 0.91e-3
    limit = 2 / np.pi * (np.arccos(0.5) - 0.5 * np.sqrt(0.75))
    start, middle, past = diesel2p_wave_check.plane_wave_mtf(
        end_per_mm * np.array([0.0, 0.5, 1.001])
    )

    assert start == pytest.approx(1.0, abs=1e-6) and past == 0.0
    assert 0.85 * limit < middle < limit  # a Strehl ratio of 0.92


@reads_the_even_beam
def test_zemaxs_pixels_miss_the_peak_at_a_side_position_but_not_at_rest():
    peak, on_pixels = diesel2p_wave_check.strehl_ratios(diesel2p_wave_check.traced_pupil(5))
    assert peak == pytest.approx(on_pixels, abs=1e-4)

    peak, on_pixels = diesel2p_wave_check.strehl_ratios(diesel2p_wave_check.traced_pupil(6))
    assert peak - on_pixels > 0.03


@reads_the_even_beam
@pytest.mark.parametrize("configuration", diesel2p_wave_check.SIDES)
def test_zemaxs_strehl_ratio_at_the_side_positions_is_its_highest_pixel(configuration):
    """The PSF of a plain trace at Zemax's pixels is Zemax's, and more so with the reference sphere
    turned round (evaluation #84); at the peak it is not."""
    found = diesel2p_wave_check.zemax_pixels_differ(configuration)
    turned = diesel2p_wave_check.zemax_pixels_differ(configuration, reversed_sphere=True)

    assert found["worst_difference"] < 0.01
    assert turned["worst_difference"] < min(0.005, found["worst_difference"])


@reads_the_even_beam
def test_the_lenses_act_on_the_light_at_their_front_focal_plane():
    """What ``diffracted_stop`` needs: rays at an angle get the direction and the phase of those
    along the axis that cross that plane at the same height."""
    lens = diesel2p_wave_check.lens_as_a_plane()

    assert lens.front_focus_mm == pytest.approx(99.5, abs=0.05)
    assert lens.cosines_differ < 1e-4 and lens.waves_differ < 2e-3


def test_a_defocused_disc_carried_by_diffraction_has_goodmans_mtf():
    """An f = 7.649 mm ideal lens, 0.012 mm from its focus. The disc's image is a sharp disc, whose
    MTF at any plane is exact; carried the wrong way the MTF is 0.007 off."""
    focal_mm, distance_mm, radius_mm, wavelength_mm, off_focus_mm = 7.649, 99.5, 4.0, 0.91e-3, 0.012
    pupil_mm = focal_mm**2 / distance_mm  # beyond the focus
    disc_mm, away_mm = radius_mm / focal_mm * pupil_mm, pupil_mm - off_focus_mm
    rim_waves = disc_mm**2 / (2 * wavelength_mm) * (1 / away_mm - 1 / pupil_mm)
    frequencies = np.arange(100.0, 1100.0, 200.0)

    line = np.linspace(-1, 1, 1001)
    x, y = np.meshgrid(line, line)
    exact = []
    for frequency in frequencies:
        half = 0.5 * wavelength_mm * away_mm * frequency / disc_mm
        both = np.hypot(np.abs(x) + half, y) <= 1
        total = np.sum(both * np.exp(8j * np.pi * rim_waves * half * x))
        exact.append(abs(total) / np.sum(np.hypot(x, y) <= 1))

    def carried(sent_mm: float) -> np.ndarray:
        return diffracted_stop.mtf(
            frequencies,
            radius_mm,
            sent_mm,
            wavelength_mm,
            1.3 * radius_mm,
            lambda height_mm: height_mm / focal_mm,
            lambda height_mm: -off_focus_mm * (height_mm / focal_mm) ** 2 / (2 * wavelength_mm),
        )

    assert carried(distance_mm) == pytest.approx(exact, abs=0.002)
    assert np.abs(carried(-distance_mm) - exact).max() > 0.004


@reads_the_even_beam
def test_the_edge_carried_by_diffraction_is_above_the_programs_mtfs_at_rest():
    frequencies = np.array([160.0])
    lens = diesel2p_wave_check.lens_as_a_plane()
    diffracted = diesel2p_wave_check.diffracted_mtf(frequencies, lens)

    assert diffracted - diesel2p_wave_check.plane_wave_mtf(frequencies) > 0.025
    assert diffracted - diesel2p_wave_check.raycrafter_mtf(frequencies, None) > 0.015


def test_a_glass_written_as_a_model_glass_goes_by_the_name_in_its_comment():
    block = """SURF 1
  COMM {comment}
  TYPE STANDARD
  CURV 0.0
  GLAS ___BLANK 1 0 1.4978 82.9 0.03 0 0 0 0 0
  DISZ 1.0
"""
    text = "ENPD 2.0\n" + "".join(
        block.format(comment=comment)
        for comment in (
            "RayCrafter material E-FKH1",
            "RayCrafter material WATER - RayCrafter medium",
        )
    )
    glasses = [surface.glass for surface in zmx_plain_trace.read_file(text).surfaces]
    assert glasses == ["E-FKH1", "___BLANK"]
