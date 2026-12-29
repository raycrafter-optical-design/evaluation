"""Zernike terms of Zemax's own wavefront inside a circle smaller than its pupil
(``zemax_beam.zernike_inside_circle``): the error where the answer is known, and what it refuses."""

import json
import shutil

import numpy as np
import pytest

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_raycrafter import scan_positions_check as positions
from evaluation_tools.from_raycrafter.zmx_plain_trace import in_configuration, read_file, trace
from evaluation_tools.from_zemax import zemax_beam
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.converged_strehl_off_axis import zernike_wave
from evaluation_tools.pages import definitions
from evaluation_tools.pages.zernike_section import zernike_rows

DESIGNS = REPO_ROOT / "designs" / "from_raycrafter"
SOURCE = "as_exported/field_+0_deg/zernike_standard.txt"
MAP = "wavefront_map_grid.csv"
BEAM = 1 / 1.5  # the 1/e² width of the beams, in the opening's


def listing_of(design):
    return DESIGNS / design / "Zemax_reference_output" / SOURCE


def raycrafter_terms(design):
    path = DESIGNS / design / "raycrafter_analysis" / "zemax_comparison.json"
    return np.array(json.loads(path.read_text(encoding="utf-8"))["zernike"][0]["raycrafter_waves"])


def worst(found, expected):
    """The largest difference of Z2 to Z21."""
    return np.abs(np.asarray(found)[1:21] - np.asarray(expected)[1:21]).max()


def exact_terms(wave, radius):
    """Z1 to Z21 of a wavefront inside a circle, by a sum over the disc that is exact for them."""
    nodes, weights = np.polynomial.legendre.leggauss(24)
    rho, angle = np.meshgrid(np.sqrt((nodes + 1) / 2), 2 * np.pi * np.arange(48) / 48)
    share = np.broadcast_to(weights / 2 / 48, rho.shape).ravel()
    x, y = (rho * np.cos(angle)).ravel(), (rho * np.sin(angle)).ravel()
    values = share * wave(radius * x, radius * y)
    return np.array([zernike_wave(each)(x, y) @ values for each in np.eye(21)])


def copied(design, folder, change=lambda values: values):
    """A copy of a field's listing and map, the map's values changed."""
    shutil.copy(listing_of(design), folder)
    values = change(zemax.grid(listing_of(design).with_name(MAP)))
    np.savetxt(folder / MAP, values, delimiter=",")
    return folder / "zernike_standard.txt"


def test_the_terms_of_a_plain_trace_on_the_maps_points_are_the_exact_ones(tmp_path):
    folder = DESIGNS / "diesel2p"
    beam = positions.beam_of(folder)
    file = read_file((folder / "diesel2p.zmx").read_text(encoding="utf-8"))
    surfaces = in_configuration(file, positions.AT_REST["diesel2p"])
    fields = zemax.read_table(folder / "Zemax_reference_output/as_exported/fields.csv")
    pupil_mm = abs(fields[0]["exit_pupil_position_mm"])

    def wave(x, y):
        rays = trace(surfaces, *(beam.radius_mm * np.append(0.0, each) for each in (x, y)))
        return -positions.waves_on_sphere(rays, pupil_mm, beam.wavelength_mm)[1:]

    def traced(values):
        places = (np.arange(64) - 32) / 31
        x, y = np.meshgrid(places, places)
        lit = np.isfinite(values)
        made = np.full(values.shape, np.nan)
        made[lit] = wave(x[lit], y[lit])
        assert np.abs(made - values)[lit].max() < 1e-6  # Zemax's map is this wavefront
        return made

    found, from_map = zemax_beam.zernike_inside_circle(copied("diesel2p", tmp_path, traced), BEAM)
    assert from_map
    assert worst(found, exact_terms(wave, BEAM)) < 2e-6


@pytest.mark.parametrize(
    "design", ["apodization_gaussian_filled_stop", "two_LSM54_850_back_to_back"]
)
def test_in_the_whole_pupil_they_are_zemaxs_printed_terms(design):
    found, from_map = zemax_beam.zernike_inside_circle(listing_of(design), 1.0)
    assert from_map
    assert worst(found, zemax.zernike_coefficients(listing_of(design))) < 1e-7


@pytest.mark.parametrize("design", ["diesel2p", "scan_system_SL50_TL200_Cousa"])
def test_they_are_raycrafters_in_the_beams_circle_and_in_no_other(design):
    ours = raycrafter_terms(design)
    found, from_map = zemax_beam.zernike_inside_circle(listing_of(design), BEAM)
    assert from_map and worst(found, ours) < 5e-5
    for wrong in (1 / 1.6, 1 / 1.4, 1.0):
        assert worst(zemax_beam.zernike_inside_circle(listing_of(design), wrong)[0], ours) > 1e-3


@pytest.mark.parametrize(
    "change",
    [
        lambda values: np.roll(values[::-1], 1, axis=0),  # upside down
        lambda values: -values,
        lambda values: 1.01 * values,
        lambda values: np.where(np.arange(64) == 32, np.nan, values),  # no light in a column
    ],
)
def test_a_map_that_is_not_the_printed_terms_wavefront_is_not_used(tmp_path, change):
    listing = copied("twinkle", tmp_path, change)
    found, from_map = zemax_beam.zernike_inside_circle(listing, BEAM)
    printed = zemax_beam.zernike_on_smaller_circle(zemax.zernike_coefficients(listing), BEAM)
    assert not from_map
    np.testing.assert_array_equal(found, printed)


def test_a_wrong_term_of_the_diesel2p_still_fails():
    entry = {
        "field": "0 deg",
        "source": SOURCE,
        "zemax_waves": zemax.zernike_coefficients(listing_of("diesel2p"))[:21].tolist(),
        "worst_difference_waves": 0.0178,
        "worst_term": 4,
    }

    def judged(changed_waves):
        ours = raycrafter_terms("diesel2p")
        ours[10] += changed_waves
        entries = [entry | {"raycrafter_waves": ours.tolist()}]
        reference = DESIGNS / "diesel2p" / "Zemax_reference_output"
        rows = definitions.gaussian_zernike(zernike_rows(entries), entries, reference)
        return [each["result"] for each in rows]

    assert judged(0.0) == ["definition", "match"]
    assert judged(0.002) == ["fail", "another view"]  # 0.0023 was what the printed terms left
