"""The run-6 Zemax output (extra fields, Geometric MTF) is read from the real files."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.extra_fields import read_extra_fields, stopped
from evaluation_tools.mtf_plot import plot_zemax_mtf

ROOT = Path(__file__).resolve().parents[2] / "designs"
KEPLER = ROOT / "from_raycrafter/keplerian_telescope_no_eye/Zemax_reference_output/as_exported"
US = ROOT / "from_zemax/US005899585_Example01P/Zemax_reference_output/own_fields"
ACL = ROOT / "from_raycrafter/asphere_ACL2520U/Zemax_reference_output/as_exported"


def test_keplerian_extra_fields_are_the_two_angles_with_their_rays():
    extras = read_extra_fields(KEPLER)
    assert [extra["field"] for extra in extras] == [0.75, 1.2]
    assert extras[0]["numbers"]["rms_wavefront_centroid_waves"] > 0
    assert len(extras[0]["rays"]["px"]) == 331
    assert stopped(extras[0]["rays"]) == 0


def test_us005899585_extra_fields_are_the_heights_16_to_21_mm():
    extras = read_extra_fields(US)
    assert [extra["field"] for extra in extras] == [16.0, 17.0, 18.0, 19.0, 20.0, 21.0]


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
