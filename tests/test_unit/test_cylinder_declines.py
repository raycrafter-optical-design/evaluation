"""What RayCrafter declines for a cylindrical lens (raycrafter #365) is a row with no verdict and
RayCrafter's reason, not a crash or a Fail row (cylinder_pcx, cylinder_crossed_pair)."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from raycrafter import Bench

from evaluation_tools.from_raycrafter.compare_zemax import Comparison
from evaluation_tools.from_raycrafter.spot_convergence import is_not_yet_refusal
from evaluation_tools.from_zemax.zemax_settings import find_design
from evaluation_tools.pages.raycrafter_image_rows import distortion_rows, wavefront_scan_row
from evaluation_tools.pages.raycrafter_rows import field_curvature_rows

REASON = "Not yet for cylindrical lenses"


@pytest.mark.parametrize("design", ["cylinder_pcx", "cylinder_crossed_pair"])
def test_raycrafter_gives_these_analyses_for_the_cylinder_designs(design):
    # RayCrafter gives distortion and field curvature for cylinders from raycrafter #401 on, each
    # section's: their rows are comparisons (``compare_zemax``). The declined rows below stay for
    # a design whose RayCrafter still declines them.
    bench = Bench(empty=True)
    bench.load_project(find_design(design) / f"{design}.raycrafter")
    assert bench.distortion().unavailable_reason == ""
    assert bench.field_curvature().unavailable_reason == ""
    sweep = bench.wavefront_vs_field(0, max_angle_deg=1.0, points=3)
    # RayCrafter gives the wavefront of cylinders from raycrafter #400 on: either is right here,
    # so this holds on both sides of the pin's move past it.
    if sweep.unavailable_reason:
        assert sweep.unavailable_reason == REASON and sweep.rms_waves.size == 0
    else:
        assert np.isfinite(sweep.rms_waves).all()


def test_a_declined_distortion_is_a_row_with_no_verdict():
    (row,) = distortion_rows({"declined": REASON}, "deg", afocal=False)
    assert row["result"] is None and REASON in row["note"]


def test_a_declined_field_curvature_is_a_row_with_no_verdict():
    (row,) = field_curvature_rows({"field_curvature": {"declined": REASON}, "fields": []})
    assert row["result"] is None and REASON in row["note"]
    assert field_curvature_rows({"fields": []}) == []


def test_a_declined_wavefront_scan_is_a_row_with_no_verdict_and_the_reason():
    scan = {"zemax": [0.1, 0.2], "raycrafter": [None, None], "declined": REASON}
    row = wavefront_scan_row(scan, paraxial=False)
    assert row["result"] is None and REASON in row["note"]


OTHER_REASON = "No light reaches the image"


def test_only_a_not_yet_refusal_makes_a_row_with_no_verdict():
    assert is_not_yet_refusal(REASON)
    assert not is_not_yet_refusal(OTHER_REASON) and not is_not_yet_refusal("")
    # Any other reason for no field curvature keeps its old result: no row.
    assert field_curvature_rows({"field_curvature": {"declined": OTHER_REASON}, "fields": []}) == []


def fake_comparison(wavefront_reason: str, distortion_reason: str) -> SimpleNamespace:
    """What ``Comparison.field_scan`` and ``Comparison.distortion`` read of ``self``."""
    sweep = SimpleNamespace(
        unavailable_reason=wavefront_reason,
        rms_waves=np.empty((0, 0)) if wavefront_reason == REASON else np.array([[0.1, np.nan]]),
    )
    bench = SimpleNamespace(
        wavefront_vs_field=lambda *args, **kwargs: sweep,
        distortion=lambda: SimpleNamespace(unavailable_reason=distortion_reason),
        rms_vs_field=lambda *args, **kwargs: SimpleNamespace(rms_radius=[[0.0, 0.0]]),
    )
    scan = [
        {"field_y_deg": 0.0, "rms_wavefront_centroid_waves": 0.1, "rms_spot_centroid_mm": 0.0},
        {"field_y_deg": 1.0, "rms_wavefront_centroid_waves": 0.2, "rms_spot_centroid_mm": 0.0},
    ]
    return SimpleNamespace(
        bench=bench, scan=scan, largest=1.0, afocal=True, folder=Path("/nonexistent")
    )


def test_the_cylinder_refusal_is_recorded_as_declined():
    comparison = fake_comparison(REASON, REASON)
    scan = Comparison.field_scan(comparison)["rms_wavefront_waves"]
    assert scan["raycrafter"] == [None, None] and scan["declined"] == REASON
    assert Comparison.distortion(comparison) == {"declined": REASON}


def test_another_reason_keeps_the_old_result():
    comparison = fake_comparison(OTHER_REASON, OTHER_REASON)
    scan = Comparison.field_scan(comparison)["rms_wavefront_waves"]
    assert "declined" not in scan and scan["raycrafter"][0] == 0.1
    # Distortion goes on to compare as before (here it then looks for Zemax's grid file).
    with pytest.raises(FileNotFoundError):
        Comparison.distortion(comparison)
