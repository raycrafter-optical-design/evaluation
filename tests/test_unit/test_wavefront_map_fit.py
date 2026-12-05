"""RayCrafter's wavefront map is fitted as Zemax's is (raycrafter #243, Rob's decision of
2026-12-04): a plane in pupil coordinates taken out of both maps."""

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from raycrafter.core.wavefront_map import MAP_PIXELS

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


def with_traced(monkeypatch, wave: SimpleNamespace) -> SimpleNamespace:
    """Make ``raycrafter_map_rms_waves`` trace ``wave``; record the rays across and edge rays."""
    asked = SimpleNamespace(samples=None, edge_rays=None)

    def trace(state, lights, samples, edge_rays=False):
        asked.samples, asked.edge_rays = samples, edge_rays
        return [wave]

    monkeypatch.setattr(wavefront_map_fit, "trace_wavefronts", trace)
    monkeypatch.setattr(wavefront_map_fit, "evaluated_state", lambda state: state)
    monkeypatch.setattr(
        wavefront_map_fit,
        "replace",
        lambda obj, **kw: obj if "selected_field_index" in kw else SimpleNamespace(**vars(obj)),
    )
    return asked


def test_raycrafters_map_is_traced_as_its_window_does_with_edge_rays(monkeypatch):
    # Round 10: RayCrafter's default (65 across, edge rays, #261) replaces 513 rays across.
    wave = SimpleNamespace(
        unavailable_reason="",
        is_collimated=False,
        has_image=True,
        rms_waves=0.05,
        tilt_in_pupil=False,
        amplitude=np.ones(3),
        rim=None,
    )
    asked = with_traced(monkeypatch, wave)
    bench = SimpleNamespace(state=lambda: SimpleNamespace(selected_field="light"))

    ours = wavefront_map_fit.raycrafter_map_rms_waves(bench, 0)

    assert (asked.samples, asked.edge_rays) == (MAP_PIXELS, True)
    assert ours == 0.05


@dataclass
class Lit:
    """The two things ``evenly_lit`` changes on a wave, and its rim."""

    amplitude: np.ndarray
    rim: "Lit | None" = None


def test_every_point_of_raycrafters_map_weighs_alike_as_zemaxs():
    # A Gaussian beam's amplitudes (raycrafter #244) are set to one, the rim's too, as in the
    # RMS of Zemax's Wavefront Map (review of #139).
    wave = Lit(np.array([1.0, 0.6, 0.37]), rim=Lit(np.array([0.37, 0.37])))

    even = wavefront_map_fit.evenly_lit(wave)

    assert even.amplitude.tolist() == [1.0, 1.0, 1.0]
    assert even.rim.amplitude.tolist() == [1.0, 1.0]
    assert wave.amplitude[1] == 0.6  # the traced wave itself is left as it was


def test_no_map_is_nan(monkeypatch):
    wave = SimpleNamespace(unavailable_reason="blocked")
    with_traced(monkeypatch, wave)
    bench = SimpleNamespace(state=lambda: SimpleNamespace(selected_field="light"))

    assert np.isnan(wavefront_map_fit.raycrafter_map_rms_waves(bench, 0))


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


def test_us005899585_at_15p12_mm_is_converged_with_the_default_sampling(us005899585):
    """Round 9: 0.9925 waves (1.8 % below Zemax's 1.0111) at 65 rays across without edge rays,
    1.0089 at 513. Round 10: the default 65 with edge rays (raycrafter #261) is 1.0109, within
    0.3 % of the converged value, so the 513-ray trace is not needed."""
    bench, found = us005899585
    index, zemax_rms = found[15.12]

    ours = wavefront_map_fit.raycrafter_map_rms_waves(bench, index)

    assert zemax_rms == pytest.approx(1.0111, abs=1e-4)
    assert ours == pytest.approx(1.0089, rel=3e-3)  # the converged value
    assert ours == pytest.approx(zemax_rms, rel=3e-3)
