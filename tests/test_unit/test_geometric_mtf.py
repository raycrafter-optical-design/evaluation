"""RayCrafter's geometric MTF and its Strehl ratio of about 0 against Zemax's Geometric MTF
(raycrafter #551, checked by #560; `compare_raycrafter.geometric_mtf_and_strehl_bound`)."""

from __future__ import annotations

import numpy as np
import pytest


class FakeResult:
    """What ``geometric_mtf_and_strehl_bound`` reads of RayCrafter's MTF and PSF."""

    def __init__(self, **values):
        self.__dict__.update(values)


class FakeBench:
    """A RayCrafter whose geometric MTF falls linearly to 0 at 10 cycles/mm, with a Strehl
    bound (``None``: a RayCrafter before #551, whose PSF has no bound)."""

    def __init__(self, bound):
        self.bound = bound

    def mtf(self, index, geometric=False):
        frequency = np.linspace(0.0, 10.0, 11)
        values = 1.0 - frequency / 10.0
        return FakeResult(
            frequency=frequency,
            tangential=values,
            sagittal=values,
            geometric=geometric,
            unavailable_reason="",
        )

    def psf(self, index):
        if self.bound is None:
            return FakeResult(strehl=float("nan"))
        return FakeResult(strehl=0.0, strehl_bound=self.bound)


def write_curves(folder, offset):
    """A Zemax ``geometric_mtf_curves.csv``: the fake bench's line, raised by ``offset``."""
    lines = ["plot,description,curve,x_label,x,y"]
    for name in ("Tangential", "Sagittal"):
        for x in np.linspace(0.0, 30.0, 61):
            lines.append(
                f"0,Field: 1.0000 (deg),{name},Spatial Frequency,{x},{max(0.0, 1 - x / 10) + offset}"
            )
    (folder / "geometric_mtf_curves.csv").write_text("\n".join(lines) + "\n")


def test_raycrafters_geometric_mtf_is_scored_against_zemaxs_with_its_strehl_bound(tmp_path):
    # raycrafter #560: the pass is within 0.03 at each frequency.
    from evaluation_tools.from_zemax.compare_raycrafter import geometric_mtf_and_strehl_bound

    assert geometric_mtf_and_strehl_bound(FakeBench(0.00056), 1, tmp_path) == {}  # no Zemax MTF
    write_curves(tmp_path, 0.02)
    found = geometric_mtf_and_strehl_bound(FakeBench(0.00056), 1, tmp_path)
    assert found["geometric_mtf_is_geometric"] is True
    assert found["geometric_mtf_worst_difference"] == pytest.approx(
        {"tangential": 0.02, "sagittal": 0.02}
    )
    assert found["strehl_about_zero"] == {"raycrafter": 0.0, "raycrafter_bound": 0.00056}
    assert "strehl_about_zero" not in geometric_mtf_and_strehl_bound(FakeBench(None), 1, tmp_path)


class BenchBefore551(FakeBench):
    """A RayCrafter before #551: its ``mtf`` takes no ``geometric`` argument."""

    def mtf(self, index):
        return super().mtf(index)


def test_a_raycrafter_without_a_geometric_mtf_is_left_uncompared(tmp_path):
    # The pin before #551 must not stop the design's whole comparison with a TypeError.
    from evaluation_tools.from_zemax.compare_raycrafter import geometric_mtf_and_strehl_bound

    write_curves(tmp_path, 0.0)
    found = geometric_mtf_and_strehl_bound(BenchBefore551(None), 1, tmp_path)
    assert set(found) == {"geometric_mtf_not_compared"}
