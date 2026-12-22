"""The run-6 Zemax output (extra fields, Geometric MTF) is read from the real files."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from latest_zemax_output import latest_zemax_output

from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.extra_fields import read_extra_fields, stopped
from evaluation_tools.mtf_plot import plot_zemax_mtf

ROOT = Path(__file__).resolve().parents[2] / "designs"
KEPLER = latest_zemax_output(ROOT / "from_raycrafter/keplerian_telescope_no_eye") / "as_exported"
US = ROOT / "from_zemax/US005899585_Example01P/Zemax_reference_output/own_fields"
ACL = latest_zemax_output(ROOT / "from_raycrafter/asphere_ACL2520U") / "as_exported"


def test_keplerian_extra_fields_are_the_two_angles_with_their_rays():
    extras = read_extra_fields(KEPLER)
    assert [extra["field"] for extra in extras] == [0.75, 1.2]
    assert extras[0]["numbers"]["rms_wavefront_centroid_waves"] > 0
    assert len(extras[0]["rays"]["px"]) == 331
    assert stopped(extras[0]["rays"]) == 0


def test_us005899585_extra_fields_are_the_heights_7p4_to_13p9_mm():
    """Run 7: 15 to 27 degrees, where Zemax begins to stop rays (none at 8.0 mm, five at 8.3)."""
    extras = read_extra_fields(US)
    assert [extra["field"] for extra in extras] == [
        7.4,
        7.7,
        8.0,
        8.3,
        8.6,
        8.9,
        9.5,
        10.5,
        12.2,
        13.9,
    ]
    assert [stopped(extra["rays"]) for extra in extras][:5] == [0, 0, 0, 5, 7]


def test_a_folder_without_extra_fields_gives_none():
    assert read_extra_fields(KEPLER.parent.parent) == []


def test_geometric_mtf_curves_are_read_and_drawn():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    folder = next(ACL.glob("field_*_deg"))
    geometric = zemax.curves(folder / "geometric_mtf_curves.csv")
    frequency, values = geometric["Tangential"]
    assert frequency[0] == 0 and values[0] == 1.0
    fft = zemax.curves(folder / "fft_mtf_curves.csv")
    figure, axes = plt.subplots()
    plot_zemax_mtf(axes, fft, geometric_curves=geometric)
    labels = [line.get_label() for line in axes.lines]
    assert "Zemax Geometric, tangential" in labels
    assert np.isfinite(values).all()


def extra(angle: float, zemax_waves: float, raycrafter_waves: float) -> dict:
    """An extra field's entry as compare_zemax writes it (afocal, nothing stopped)."""
    share = {"estimate": 1.0, "low": 1.0, "high": 1.0}
    return {
        "field": angle,
        "chief_ray_mm": {"zemax": 0.1, "raycrafter": 0.1},
        "divergence_urad": {"zemax": 100.0, "raycrafter": 100.0},
        "light_through": {
            "zemax_share": share,
            "raycrafter_vignetting_share": 1.0,
            "zemax_rays_through": 331,
            "zemax_rays_traced": 331,
        },
        "rms_wavefront_waves": {"zemax": zemax_waves, "raycrafter": raycrafter_waves},
    }


def test_an_extra_field_on_the_field_scan_is_not_scored_twice():
    from evaluation_tools.pages.raycrafter_image_rows import extra_field_rows

    scan = {"field_deg": [0.0, 0.75, 1.5], "rms_wavefront_waves": {}}
    on_scan = extra_field_rows([extra(0.75, 2.3187, 2.3440)], afocal=True, scan=scan)
    wavefront = next(entry for entry in on_scan if entry["label"] == "Extra fields: RMS wavefront")
    assert wavefront["result"] is None  # "Not compared": the scan's row scores that point
    assert "RMS wavefront against field" in wavefront["note"] and "2.344" in wavefront["note"]

    off_scan = extra_field_rows([extra(1.2, 5.7018, 5.7487)], afocal=True, scan=scan)
    wavefront = next(entry for entry in off_scan if entry["label"] == "Extra fields: RMS wavefront")
    assert wavefront["result"] == "partial"  # 0.047 waves, under 1 % of 5.70
