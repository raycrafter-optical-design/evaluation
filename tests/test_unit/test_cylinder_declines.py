"""What RayCrafter declines for a cylindrical lens (raycrafter #365) is a row with no verdict and
RayCrafter's reason, not a crash or a Fail row (cylinder_pcx, cylinder_crossed_pair)."""

import pytest
from raycrafter import Bench

from evaluation_tools.from_zemax.zemax_settings import find_design
from evaluation_tools.pages.raycrafter_image_rows import distortion_rows, wavefront_scan_row
from evaluation_tools.pages.raycrafter_rows import field_curvature_rows

REASON = "Not yet for cylindrical lenses"


@pytest.mark.parametrize("design", ["cylinder_pcx", "cylinder_crossed_pair"])
def test_raycrafter_declines_these_analyses_for_the_cylinder_designs(design):
    # If RayCrafter starts giving them, the rows below become comparisons: update the pages.
    bench = Bench(empty=True)
    bench.load_project(find_design(design) / f"{design}.raycrafter")
    assert bench.distortion().unavailable_reason == REASON
    assert bench.field_curvature().unavailable_reason == REASON
    sweep = bench.wavefront_vs_field(0, max_angle_deg=1.0, points=3)
    assert sweep.unavailable_reason == REASON and sweep.rms_waves.size == 0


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
