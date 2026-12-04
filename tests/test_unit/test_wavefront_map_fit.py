"""RayCrafter's wavefront map is fitted as Zemax's is (raycrafter #243, Rob's decision of
2026-12-04): one function, ``zemax_reference.map_rms_waves``, on both maps."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from evaluation_tools.from_raycrafter import wavefront_map_fit
from evaluation_tools.from_zemax import compare_raycrafter
from evaluation_tools.from_zemax import zemax_reference as zemax

US = Path(__file__).parents[2] / "designs" / "from_zemax" / "US005899585_Example01P"


def test_a_plane_is_taken_out_and_the_pupil_coordinates_do_not_matter():
    # A bowl (defocus) over a pupil with a corner cut off (stopped rays are NaN), plus a plane.
    # The same map on coordinates scaled and shifted, as RayCrafter's grid is over the part of
    # the pupil that gets light, has the same RMS.
    axis = np.linspace(-1, 1, 21)
    x, y = np.meshgrid(axis, axis)
    bowl = 0.3 * (x**2 + y**2)
    values = np.where(x + y > 1.2, np.nan, bowl + 0.7 + 1.5 * x - 0.4 * y)

    rms = zemax.map_rms_waves(values, axis, axis)
    rescaled = zemax.map_rms_waves(values, 2.5 * axis + 0.3, 0.6 * axis - 1.0)

    assert rms == pytest.approx(rescaled, rel=1e-9)
    assert rms < 0.3  # the tilt of 1.5 waves is not in it


def fake_wave(opd_waves: np.ndarray, reason: str = "") -> SimpleNamespace:
    """A stand-in for RayCrafter's ``PupilWave`` of a whole square grid, in waves of 1 mm."""
    rows, columns = np.nonzero(np.isfinite(opd_waves))
    return SimpleNamespace(
        unavailable_reason=reason,
        is_collimated=False,
        has_image=True,
        phase_mm=opd_waves[rows, columns],
        wavelength_mm=1.0,
        row=rows,
        column=columns,
    )


def with_traced(monkeypatch, wave: SimpleNamespace) -> SimpleNamespace:
    """Make ``raycrafter_map_rms_waves`` trace ``wave`` and record the rays across it asked for."""
    asked = SimpleNamespace(samples=None)

    def trace(state, lights, samples):
        asked.samples = samples
        return [wave]

    monkeypatch.setattr(wavefront_map_fit, "trace_wavefronts", trace)
    monkeypatch.setattr(wavefront_map_fit, "evaluated_state", lambda state: state)
    monkeypatch.setattr(wavefront_map_fit, "replace", lambda state, **kw: state)
    return asked


def test_raycrafters_map_goes_through_the_same_fit(monkeypatch):
    axis = np.linspace(-1, 1, 9)
    tilt = 2.0 * axis[None, :] + np.zeros((9, 1))
    checker = 0.05 * (-1.0) ** np.add.outer(np.arange(9), np.arange(9))
    asked = with_traced(monkeypatch, fake_wave(tilt + checker))
    bench = SimpleNamespace(state=lambda: SimpleNamespace(selected_field="light"))

    ours = wavefront_map_fit.raycrafter_map_rms_waves(bench, 0, samples_across=9)

    assert asked.samples == 9
    assert ours == pytest.approx(zemax.map_rms_waves(tilt + checker, axis, axis))
    assert ours == pytest.approx(0.05, rel=0.1)


def test_raycrafters_map_is_sampled_finer_than_its_window():
    # Review of round 9: the window's 65 rays across were 1.6 % from converged on a vignetted
    # field (US005899585 at 15.12 mm), more than the row's 1 % fail limit.
    assert wavefront_map_fit.MAP_SAMPLES_ACROSS >= 513


def test_no_map_is_nan(monkeypatch):
    with_traced(monkeypatch, fake_wave(np.full((3, 3), np.nan), reason="blocked"))
    bench = SimpleNamespace(state=lambda: SimpleNamespace(selected_field="light"))

    assert np.isnan(wavefront_map_fit.raycrafter_map_rms_waves(bench, 0, samples_across=3))


@pytest.fixture(scope="module")
def us005899585():
    """RayCrafter's bench of US005899585, and its index and Zemax's map RMS of each field."""
    bench, _ = compare_raycrafter.open_bench(US)
    system = compare_raycrafter.system_of(US)
    folder = zemax.reference_folder(US) / system
    fields, angles = compare_raycrafter.beam_angles_deg(folder)
    unit = zemax.field_unit(zemax.read_table(folder / "fields.csv"))
    found = {}
    for field, angle in zip(fields, angles):
        index = compare_raycrafter.field_index(bench, angle, bench.fields[0].wavelength_nm, 0.1)
        grid = zemax.field_folder(US, system, field, unit) / "wavefront_map_grid.csv"
        found[round(float(field), 2)] = (index, zemax.wavefront_map_rms_waves(grid))
    return bench, found


def test_us005899585_at_21p6_mm_agrees_with_zemaxs_map_when_both_are_fitted_alike(us005899585):
    """The row that failed: RayCrafter's reported 2.46 waves against Zemax's map at 2.32.

    The reported number takes the tilt out in direction cosines, not over the pupil (#243).
    Fitted as Zemax's map is, RayCrafter's own map gives 2.327 waves against Zemax's 2.323.
    """
    bench, found = us005899585
    index, zemax_rms = found[21.6]

    ours = wavefront_map_fit.raycrafter_map_rms_waves(bench, index)

    assert zemax_rms == pytest.approx(2.323, abs=1e-3)
    assert ours == pytest.approx(zemax_rms, rel=3e-3)
    assert bench.psf(index).rms_wavefront_waves == pytest.approx(2.46, abs=0.01)


def test_us005899585_at_15p12_mm_was_raycrafters_sampling(us005899585):
    """Review of round 9: 0.9925 waves (1.8 % below Zemax's 1.0111) at the window's 65 rays
    across, 1.0089 once converged (0.2 %, inside the 0.9 % that a 64 x 64 grid's own placing
    moves the RMS of this field)."""
    bench, found = us005899585
    index, zemax_rms = found[15.12]

    coarse = wavefront_map_fit.raycrafter_map_rms_waves(bench, index, samples_across=65)
    ours = wavefront_map_fit.raycrafter_map_rms_waves(bench, index)

    assert zemax_rms == pytest.approx(1.0111, abs=1e-4)
    assert coarse == pytest.approx(0.9925, abs=1e-3)
    assert ours == pytest.approx(zemax_rms, rel=3e-3)
