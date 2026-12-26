"""Which of Zemax's two listings of its MTF is compared (evaluation #263, #275): its printed table
(``*_mtf.txt``) where that is its plotted series (``*_mtf_curves.csv``), only finer; else the
plotted series."""

from __future__ import annotations

import csv
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from evaluation_tools.from_raycrafter.compare_zemax import Comparison
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.pages.diffraction_rows import mtf_row_by_field, zemax_curve_note
from evaluation_tools.pages.rows import DETAIL_MARK, detail_of, summary_of


def mtf(frequency: np.ndarray) -> np.ndarray:
    """An MTF with a null at 27.5 cycles/mm, as at finite_object_distortion's 4 mm field."""
    return np.abs(np.cos(np.pi * frequency / 55.0)) * np.exp(-frequency / 60.0)


def write_listing(
    folder: Path, table_step: float, series_step: float, off: float = 0.0, header: str = ""
) -> Path:
    """A field folder with Zemax's two listings of an FFT MTF: the printed table every
    ``table_step`` and the plotted series every ``series_step`` (``off`` added to it)."""
    folder.mkdir(parents=True, exist_ok=True)
    table = np.arange(0.0, 60.0 + 1e-9, table_step)
    lines = [
        "Diffraction MTF",
        "",
        "Field: 0.0000 mm",
        header or "Spatial Frequency\t  Tangential\t    Sagittal",
    ]
    lines += [f"{f:17.6f}\t{v:12.6f}\t{v:12.6f}" for f, v in zip(table, mtf(table))]
    (folder / "fft_mtf.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    series = np.arange(0.0, 60.0 + 1e-9, series_step)
    with (folder / "fft_mtf_curves.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["plot", "description", "curve", "x_label", "x", "y"])
        for curve in ("Tangential", "Sagittal"):
            for f, v in zip(series, mtf(series) + off):
                writer.writerow([0, "Field: 0.0000 mm", curve, "Spatial Frequency", f, v])
    return folder


def test_a_finer_table_on_the_same_curve_is_read_and_removes_the_line_across_the_null(tmp_path):
    folder = write_listing(tmp_path / "field", table_step=0.2, series_step=1.0)
    read, which = zemax.mtf_to_compare(folder, "fft")
    assert which == {"read": zemax.PRINTED_TABLE}

    # At the null, the series' straight line across it is 0.018 off the curve and the table's
    # 0.0036 (evaluation #263: 0.0136 from the series against a null near 0)
    at = np.array([27.5])
    series = zemax.curves(folder / "fft_mtf_curves.csv")["Tangential"]
    assert abs(np.interp(at, *series)[0] - mtf(at)[0]) > 0.015
    assert abs(np.interp(at, *read["Tangential"])[0] - mtf(at)[0]) < 0.004


def test_a_table_less_than_three_times_finer_is_not_read(tmp_path):
    """oap_built_90deg, oap_stop_pivot_MPD129 and curved_mirror_sphere_f5 (1.3 to 1.4 times)."""
    folder = write_listing(tmp_path / "field", table_step=0.5, series_step=1.0)
    read, which = zemax.mtf_to_compare(folder, "fft")
    assert which["read"] == zemax.PLOTTED_SERIES and "2.00 times finer" in which["why"]
    assert len(read["Tangential"][0]) == 61


def test_a_series_off_its_table_keeps_the_series(tmp_path):
    """Where the two are not the same curve sampled twice, the table is not read: the series is
    what every comparison read before (evaluation #275)."""
    folder = write_listing(tmp_path / "field", table_step=0.2, series_step=1.0, off=2e-3)
    read, which = zemax.mtf_to_compare(folder, "fft")
    assert which["read"] == zemax.PLOTTED_SERIES and "off the table" in which["why"]
    assert read["Tangential"][1][1] == mtf(np.array([1.0]))[0] + 2e-3


def test_no_table_or_an_afocal_one_keeps_the_series(tmp_path):
    afocal = write_listing(
        tmp_path / "afocal", 0.2, 1.0, header="Angular Frequency\t  Tangential\t    Sagittal"
    )
    assert zemax.mtf_to_compare(afocal, "fft")[1]["read"] == zemax.PLOTTED_SERIES
    alone = write_listing(tmp_path / "alone", 0.2, 1.0)
    (alone / "fft_mtf.txt").unlink()
    assert zemax.mtf_to_compare(alone, "fft")[1] == {
        "read": zemax.PLOTTED_SERIES,
        "why": "no printed table",
    }


def test_the_row_says_in_its_detail_which_listing_was_read():
    fields = [
        {"field": "0 mm", "difference": 0.004, "zemax_curve": zemax.PRINTED_TABLE},
        {"field": "1 mm", "difference": 0.003, "zemax_curve": zemax.PLOTTED_SERIES},
    ]
    note = mtf_row_by_field("MTF", fields)["note"]
    assert "printed table at 0 mm" in detail_of(note)
    assert "plotted series at 1 mm" in detail_of(note)
    assert "printed" not in summary_of(note)  # the verdict and its numbers stay up front

    one = zemax_curve_note([{"field": "0 mm", "zemax_curve": zemax.PLOTTED_SERIES}])
    assert one == f"{DETAIL_MARK}Zemax's curve is read from its plotted series (evaluation #263)."
    assert zemax_curve_note([{"field": "0 mm"}]) == ""  # an older comparison says nothing


def test_the_cutoff_is_read_from_the_plotted_series_where_the_mtf_is_read_from_the_table():
    """finite_object_distortion, 0 mm (evaluation #263, #293): the table ends 299.8: 7.5e-5,
    300.0: 9.0e-5, two samples at nothing on a null; the series puts one sample there, which the
    #293 check declines. Read from the table, 300 would be taken for Zemax's cutoff against
    RayCrafter's 344: a false Fail of 14.9 %."""
    ours = SimpleNamespace(
        frequency=np.linspace(0.0, 344.0, 101),
        unavailable_reason="",
    )
    ours.tangential = ours.sagittal = np.clip(1 - ours.frequency / 344.0, 0.0, None)
    ours.limit_tangential = ours.limit_sagittal = ours.tangential  # its curve ends at the cutoff
    table_frequency = np.array([0.0, 288.0, 299.4, 299.6, 299.8, 300.0])
    table_values = np.array([1.0, 5e-3, 4.8e-4, 1.4e-4, 7.5e-5, 9.0e-5])
    series_frequency = np.array([0.0, 288.0, 298.0, 299.0, 300.0])
    series_values = np.array([1.0, 5e-3, 1.1e-3, 4.8e-4, 9.0e-5])
    table = {name: (table_frequency, table_values) for name in ("Tangential", "Sagittal")}
    series = {name: (series_frequency, series_values) for name in ("Tangential", "Sagittal")}
    comparison = SimpleNamespace(afocal=False)

    from_table = Comparison.mtf(comparison, ours, table)
    assert from_table["cutoff_per_mm"]["zemax"] == pytest.approx(299.7, abs=0.1)  # the trap
    read = Comparison.mtf(comparison, ours, table, cutoff_from=series)
    assert "cutoff_per_mm" not in read and "#293" in read["cutoff_not_comparable"]
    assert read["tangential"] == from_table["tangential"]  # the difference is the table's
