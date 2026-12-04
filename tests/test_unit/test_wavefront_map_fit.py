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


def test_raycrafters_map_goes_through_the_same_fit(monkeypatch):
    axis = np.linspace(-1, 1, 9)
    tilt = 2.0 * axis[None, :] + np.zeros((9, 1))
    checker = 0.05 * (-1.0) ** np.add.outer(np.arange(9), np.arange(9))
    result = SimpleNamespace(
        unavailable_reason="", opd_waves=tilt + checker, pupil_x=axis, pupil_y=axis
    )
    monkeypatch.setattr(wavefront_map_fit, "compute_wavefront_map", lambda state: result)
    monkeypatch.setattr(wavefront_map_fit, "evaluated_state", lambda state: state)
    bench = SimpleNamespace(state=lambda: SimpleNamespace(selected_field_index=0))
    monkeypatch.setattr(wavefront_map_fit, "replace", lambda state, **kw: state)

    ours = wavefront_map_fit.raycrafter_map_rms_waves(bench, 0)

    assert ours == pytest.approx(zemax.map_rms_waves(tilt + checker, axis, axis))
    assert ours == pytest.approx(0.05, rel=0.1)


def test_no_map_is_nan(monkeypatch):
    result = SimpleNamespace(
        unavailable_reason="blocked", opd_waves=np.empty((0, 0)), pupil_x=[], pupil_y=[]
    )
    monkeypatch.setattr(wavefront_map_fit, "compute_wavefront_map", lambda state: result)
    monkeypatch.setattr(wavefront_map_fit, "evaluated_state", lambda state: state)
    monkeypatch.setattr(wavefront_map_fit, "replace", lambda state, **kw: state)
    bench = SimpleNamespace(state=lambda: None)

    assert np.isnan(wavefront_map_fit.raycrafter_map_rms_waves(bench, 0))


def test_us005899585_at_21p6_mm_agrees_with_zemaxs_map_when_both_are_fitted_alike():
    """The row that failed: RayCrafter's reported 2.46 waves against Zemax's map at 2.32.

    The reported number takes the tilt out in direction cosines, not over the pupil (#243).
    Fitted as Zemax's map is, RayCrafter's own map gives 2.321 waves against Zemax's 2.323.
    """
    bench, _ = compare_raycrafter.open_bench(US)
    folder = zemax.reference_folder(US) / compare_raycrafter.system_of(US)
    fields, angles = compare_raycrafter.beam_angles_deg(folder)
    unit = zemax.field_unit(zemax.read_table(folder / "fields.csv"))
    index = compare_raycrafter.field_index(bench, angles[-1], bench.fields[0].wavelength_nm, 0.1)
    zemax_map = zemax.field_folder(US, compare_raycrafter.system_of(US), fields[-1], unit)
    zemax_rms = zemax.wavefront_map_rms_waves(zemax_map / "wavefront_map_grid.csv")

    ours = wavefront_map_fit.raycrafter_map_rms_waves(bench, index)

    assert fields[-1] == pytest.approx(21.6)
    assert zemax_rms == pytest.approx(2.323, abs=1e-3)
    assert ours == pytest.approx(zemax_rms, rel=2e-3)
    assert bench.psf(index).rms_wavefront_waves == pytest.approx(2.46, abs=0.01)
