"""Zemax's own two numbers for one quantity, where RayCrafter sits against them, and how the plots
and pages show it (``zemax_spread``, ``mtf_plot``, ``strehl_plot``, ``pages/zemax_spread``)."""

from __future__ import annotations

import math
from types import SimpleNamespace

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest

from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.mtf_plot import plot_zemax_mtf, widest_gap
from evaluation_tools.pages import landing, tolerances
from evaluation_tools.pages import zemax_spread as page
from evaluation_tools.strehl_plot import draw_strehl_spread, strehl_spread_figure
from evaluation_tools.zemax_spread import (
    band_position,
    mtf_two_methods,
    strehl_numbers,
    strehl_spread,
)

FREQUENCY = np.linspace(0, 100, 101)


def curves(offset: float) -> dict:
    """Both azimuths of a straight-line MTF falling from 1, lowered by ``offset`` at the end."""
    values = 1 - (0.5 + offset) * FREQUENCY / 100
    return {"Tangential": (FREQUENCY, values), "Sagittal": (FREQUENCY, values)}


def raycrafter_mtf(offset: float) -> SimpleNamespace:
    """RayCrafter's MTF on a coarser grid, lowered by ``offset`` at the end."""
    frequency = np.linspace(0, 100, 21)
    values = 1 - (0.5 + offset) * frequency / 100
    return SimpleNamespace(frequency=frequency, tangential=values, sagittal=values)


# ------------------------------------------------------------------------- the numbers ---
def test_two_methods_are_read_where_the_zemax_curves_differ_most():
    fft, huygens = curves(0.0), curves(0.1)
    records = mtf_two_methods(raycrafter_mtf(0.05), fft, huygens)
    tangential = records["tangential"]
    assert tangential["frequency_per_mm"] == 100.0  # the straight lines part furthest at the end
    assert tangential["zemax_fft"] == pytest.approx(0.5)
    assert tangential["zemax_huygens"] == pytest.approx(0.4)
    assert tangential["raycrafter"] == pytest.approx(0.45)
    assert tangential["gap"] == pytest.approx(0.1)
    # The same number as the one the rows score (``fft_huygens_difference``).
    assert tangential["gap"] == pytest.approx(
        zemax.fft_huygens_difference(fft, huygens)["tangential"]
    )


def test_raycrafter_has_no_value_beyond_its_highest_frequency():
    short = raycrafter_mtf(0.05)
    short.frequency = short.frequency[:10]
    records = mtf_two_methods(short, curves(0.0), curves(0.1))
    assert math.isnan(records["tangential"]["raycrafter"])


@pytest.mark.parametrize(
    ("value", "where", "outside_by", "nearest"),
    [
        (0.45, "inside", 0.0, 0.05),
        (0.505, "beside", 0.005, 0.005),
        (0.55, "outside", 0.05, 0.05),
        (0.3, "outside", 0.1, 0.1),
    ],
)
def test_band_position(value, where, outside_by, nearest):
    position = band_position(value, 0.5, 0.4, limit=0.02)
    assert position["where"] == where
    assert position["outside_by"] == pytest.approx(outside_by)
    assert position["nearest_curve"] == pytest.approx(nearest)


def test_band_position_of_a_missing_value_is_unknown():
    assert band_position(math.nan, 0.5, 0.4, 0.02)["where"] == "unknown"


def test_strehl_numbers_are_those_zemax_made():
    entry = {"zemax": 0.328, "zemax_wavefront_map_strehl": 0.308, "raycrafter": 0.404}
    assert strehl_numbers(entry) == {"Zemax Huygens PSF": 0.328, "Zemax Wavefront Map": 0.308}
    assert strehl_spread(entry) == pytest.approx(0.02)
    entry["zemax_fft_psf_peak"] = 0.35
    assert strehl_spread(entry) == pytest.approx(0.042)
    assert strehl_spread({"zemax": 0.5}) == 0.0  # one number: nothing to spread


# --------------------------------------------------------------------------- the plots ---
def test_mtf_plot_shows_both_zemax_curves_the_band_and_names_raycrafter():
    figure, axes = plt.subplots()
    axes.plot(FREQUENCY, 1 - 0.55 * FREQUENCY / 100, label="tangential")
    plot_zemax_mtf(axes, curves(0.0), curves(0.1), every=10, huygens_every=10)
    labels = [text.get_text() for text in axes.legend().get_texts()]
    plt.close(figure)
    assert "RayCrafter, tangential" in labels
    assert "Zemax FFT, tangential" in labels and "Zemax Huygens, sagittal" in labels
    band = [text for text in labels if text.startswith("Band between Zemax FFT and Huygens")]
    assert band and "0.100 apart" in band[0] and f"{tolerances.MTF.partial:g} scale S" in band[0]
    assert widest_gap(curves(0.0), curves(0.1)) == pytest.approx(0.1)


def test_mtf_plot_without_a_huygens_curve_has_no_band():
    figure, axes = plt.subplots()
    plot_zemax_mtf(axes, curves(0.0))
    labels = [text.get_text() for text in axes.legend().get_texts()]
    plt.close(figure)
    assert labels == ["Zemax, tangential", "Zemax, sagittal"]


FIELDS = [
    (0.0, {"zemax": 0.997, "zemax_wavefront_map_strehl": 0.997, "raycrafter": 0.996}),
    (
        10.0,
        {
            "zemax": 0.328,
            "zemax_wavefront_map_strehl": 0.268,
            "zemax_fft_psf_peak": 0.35,
            "raycrafter": 0.404,
        },
    ),
]


def test_strehl_plot_is_written_only_where_zemax_disagrees(tmp_path):
    drawn = strehl_spread_figure(FIELDS, "deg", "title", tmp_path)
    assert drawn == {"strehl_zemax_spread": "figs/strehl_zemax_spread.png"}
    assert (tmp_path / drawn["strehl_zemax_spread"]).stat().st_size > 1000
    agreeing = [(0.0, {"zemax": 0.9, "zemax_wavefront_map_strehl": 0.905, "raycrafter": 0.9})]
    assert strehl_spread_figure(agreeing, "deg", "title", tmp_path / "other") == {}
    assert not (tmp_path / "other").exists()


def test_strehl_plot_draws_a_single_field(tmp_path):
    path = draw_strehl_spread(FIELDS[1:], "deg", "one field", tmp_path / "one.png")
    assert path.stat().st_size > 1000


# ---------------------------------------------------------------------------- the text ---
def two_methods(raycrafter: float) -> dict:
    record = {
        "frequency_per_mm": 84.0,
        "zemax_fft": 0.9,
        "zemax_huygens": 0.75,
        "raycrafter": raycrafter,
        "gap": 0.15,
    }
    return {"tangential": record, "sagittal": record}


def field_of_raycrafter(angle: float, raycrafter: float, outside: float, strehl: dict) -> dict:
    return {
        "field": angle,
        "mtf": {
            "tangential": 0.05,
            "sagittal": 0.05,
            "huygens": {"tangential": 0.09, "sagittal": 0.09, "frequencies_compared": 3},
            "zemax_fft_vs_huygens": {"tangential": 0.15, "sagittal": 0.15},
            "outside_zemax_range": {"tangential": outside, "sagittal": outside},
            "zemax_two_methods": two_methods(raycrafter),
        },
        "strehl": strehl,
    }


RESULTS = {
    "field_unit": "deg",
    "figs": {"mtf_field_2": "figs/mtf_field_2.png", "strehl_zemax_spread": "figs/s.png"},
    "fields": [
        field_of_raycrafter(0.0, 0.82, 0.0, FIELDS[0][1]),
        field_of_raycrafter(10.0, 0.5, 0.25, FIELDS[1][1]),
    ],
}
ROWS = [
    {"label": "MTF (one wavelength), every field", "result": "fail", "note": "a note."},
    {"label": "MTF (all wavelengths), every field", "result": "fail", "note": ""},
    {"label": "Strehl ratio, every field", "result": "fail", "note": "Strehl note"},
    {"label": "RMS wavefront against field", "result": "partial", "note": ""},
    {"label": "RMS spot against field", "result": "fail", "note": "spot"},
    {"label": "MTF (one wavelength), other", "result": "match", "note": "fine"},
]


def test_summary_finds_the_fields_where_zemax_disagrees_with_itself():
    summary = page.summarise(RESULTS)
    assert [f["label"] for f in summary["mtf_over"]] == ["0 deg", "10 deg"]
    assert [f["label"] for f in summary["strehl_over"]] == ["10 deg"]


def test_summary_reads_a_design_made_in_zemax_too():
    results = {
        "own_fields": {
            "field_unit": "deg",
            "fields": [
                {
                    "field_deg": 7.0,
                    "mtf_worst_difference": {"tangential": 0.04, "sagittal": 0.04},
                    "huygens_mtf_worst_difference": {"tangential": 0.06, "sagittal": 0.06},
                    "zemax_fft_vs_huygens_mtf": {"tangential": 0.09, "sagittal": 0.09},
                    "huygens_mtf_outside_zemax_range": {"tangential": 0.0, "sagittal": 0.0},
                    "zemax_two_methods_mtf": two_methods(0.8),
                    "strehl": FIELDS[0][1],
                }
            ],
        }
    }
    summary = page.summarise(results)
    assert summary["fields"][0]["label"] == "7 deg"
    assert summary["fields"][0]["mtf"]["raycrafter_vs_fft"] == 0.04
    assert [f["label"] for f in summary["mtf_over"]] == ["7 deg"]
    assert summary["strehl_over"] == []


def test_a_results_file_without_the_two_methods_has_no_mtf_record():
    older = {"field_unit": "deg", "fields": [{"field": 0.0, "mtf": {"tangential": 0.1}}]}
    assert page.summarise(older) is None


def test_notes_give_both_zemax_values_and_where_raycrafter_sits():
    rows = page.annotate_rows(ROWS, page.summarise(RESULTS))
    mtf = rows[0]["note"]
    assert "differ by up to 0.150 (S 0.03)" in mtf
    assert "a band, not a line" in mtf
    assert "a note" in mtf  # what the row said before stays
    assert "one-wavelength row" in rows[1]["note"]
    strehl = rows[2]["note"]
    assert strehl.startswith("Strehl note. Zemax's own Strehl numbers differ by more than")
    assert "see Zemax against itself" in strehl
    assert "one RMS wavefront number per field" in rows[3]["note"]
    assert rows[4]["note"] == "spot"  # a row of another quantity is left alone
    assert rows[5]["note"] == "fine"  # a match is left alone


def test_annotating_changes_no_verdict():
    rows = page.annotate_rows(ROWS, page.summarise(RESULTS))
    assert [(r["label"], r["result"]) for r in rows] == [(r["label"], r["result"]) for r in ROWS]


def test_nothing_is_added_where_zemax_agrees_with_itself():
    results = {
        "field_unit": "deg",
        "fields": [{"field": 0.0, "strehl": {"zemax": 0.9, "zemax_wavefront_map_strehl": 0.905}}],
    }
    summary = page.summarise(results)
    assert page.annotate_rows(ROWS, summary) is ROWS
    assert page.affected(summary, ROWS) == []


def test_a_design_is_affected_only_where_a_row_of_the_quantity_is_not_a_match():
    summary = page.summarise(RESULTS)
    assert page.affected(summary, ROWS) == ["mtf", "strehl"]
    matching = [dict(r, result="match") for r in ROWS]
    assert page.affected(summary, matching) == []
    unscored = [{"label": "MTF (one wavelength), not comparable", "result": None, "note": ""}]
    assert page.affected(summary, unscored) == ["mtf"]  # "not comparable" is not a match


def test_the_box_says_it_in_plain_words_with_the_size_against_the_limit():
    parts = page.parts_for(RESULTS, ROWS)
    box = " ".join(parts["callout"].split())  # the markup wraps its lines
    assert "Zemax disagrees with itself here" in box
    assert "differ by more than the scale S" in box
    assert "up to <strong>0.150</strong>" in box and "5.0 times" in box
    assert 'href="#spread-mtf-field-2"' in box  # the plot it links to is one the section draws
    assert 'href="#spread-strehl"' in box
    assert 'id="spread-mtf-field-2"' in parts["section"]
    assert 'id="spread-strehl"' in parts["section"]
    assert "../raycrafter_analysis/figs/mtf_field_2.png" in parts["section"]
    assert "RMS wavefront" in box and "one number per field" in box
    assert (
        "Zemax disagrees with itself: FFT and Huygens MTFs differ by up to 0.150"
        in parts["landing"]
    )


def test_the_box_says_when_only_the_mtf_is_zemax_spread_and_the_strehl_is_not():
    results = {**RESULTS, "fields": [dict(f, strehl=FIELDS[0][1]) for f in RESULTS["fields"]]}
    box = page.parts_for(results, ROWS)["callout"]
    assert "Zemax's own numbers agree with each other" in box
    assert "spread-strehl" not in box


def test_box_and_section_go_where_they_are_seen():
    page_html = '<header></header><p class="lede">The lede <b>text</b>.</p><main></main>'
    assert page.insert_callout(page_html, "<BOX>").index("<BOX>") == page_html.index("</p>") + 4
    # In a page's header, under the lede and its line of versions
    header = '<header class="top"><p class="lede">L.</p><div class="meta">v</div>\n</header>'
    assert page.insert_callout(header, "<BOX>").endswith(
        '<div class="meta">v</div>\n<BOX></header>'
    )
    body = '<section id="verdict">a</section><section id="plots">b</section>'
    assert (
        page.insert_section(body, "<S>")
        == '<section id="verdict">a</section><S><section id="plots">b</section>'
    )
    with pytest.raises(ValueError):
        page.insert_callout("<p>no lede</p>", "<BOX>")


def test_the_landing_page_carries_the_note_beside_the_design():
    entry = {
        "design": {"title": "A design", "summary": "what it is"},
        "kind": "from_raycrafter",
        "dir_name": "a_design",
        "raycrafter_counts": {"match": 1, "partial": 0, "fail": 1},
        "zemax_spread": "Zemax disagrees with itself: FFT and Huygens MTFs differ by up to 0.150",
    }
    row = landing.glance_row_html(entry)
    assert "a_design/HTML_summary/index.html#zemax-disagrees" in row
    assert "Zemax disagrees with itself" in row
    assert "Zemax disagrees" not in landing.glance_row_html(dict(entry, zemax_spread=""))


def test_the_section_holds_both_zemax_values_and_where_raycrafter_sits_at_each_field():
    # The rows' notes only point here (they were long); the numbers per field are in this table.
    section = " ".join(page.parts_for(RESULTS, ROWS)["section"].split())
    assert "0.900" in section and "0.750" in section
    assert "0.150" in section
    assert "inside the band, 0.070 from the nearer Zemax value" in section
    assert "outside the band by 0.250, more than the scale S" in section
    assert "0.328" in section and "0.268" in section and "0.350" in section
