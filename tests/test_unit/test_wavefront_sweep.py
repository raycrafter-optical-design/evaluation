"""RayCrafter's wavefront at chosen angles is that of its own sweep, wherever the two meet."""

import numpy as np
import pytest
from raycrafter import Bench

from evaluation_tools.from_zemax.wavefront_sweep import wavefront_at_angles


@pytest.fixture(scope="module")
def bench() -> Bench:
    """RayCrafter's default design, in focus."""
    bench = Bench()
    bench.autofocus()
    return bench


def test_the_angles_asked_for_agree_with_the_sweep_in_equal_steps(bench: Bench):
    sweep = bench.wavefront_vs_field(0, max_angle_deg=4.0, points=5)
    chosen = wavefront_at_angles(bench, 0, [4.0, 0.0, -1.0, 3.0, 3.0])
    assert chosen.angles_deg.tolist() == [0.0, 1.0, 3.0, 4.0]
    assert chosen.wavelengths_nm == sweep.wavelengths_nm
    for name in ("rms_waves", "strehl", "strehl_bound"):
        expected = np.asarray(getattr(sweep, name), dtype=float)[:, [0, 1, 3, 4]]
        np.testing.assert_allclose(getattr(chosen, name), expected, rtol=1e-6, atol=1e-9)


def test_the_axis_alone_is_no_sweep(bench: Bench):
    with pytest.raises(ValueError, match="no angle but the axis"):
        wavefront_at_angles(bench, 0, [0.0])
