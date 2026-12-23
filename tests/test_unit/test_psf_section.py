"""RayCrafter's PSF against Zemax's Huygens PSF: the section, its peak and width, and the words
under the figure (``psf_plot``, ``pages/psf_caption``)."""

import numpy as np
import pytest

from evaluation_tools.pages.psf_caption import (
    has_ideal_lens,
    optiland_caption,
    raycrafter_caption,
)
from evaluation_tools.pages.zemax_run_page import figure_html
from evaluation_tools.psf_plot import (
    MAX_PANELS,
    chosen_panels,
    psf_section_figure,
    section_through_peak,
    signed,
)

PIXEL_UM = 0.1


def gaussian_grid(centre_row: float, centre_column: float, sigma_pixels: float, size: int = 65):
    """A Gaussian spot on a grid whose middle pixel (the chief ray's) is ``size // 2``."""
    rows, columns = np.mgrid[0:size, 0:size]
    squared = (rows - centre_row) ** 2 + (columns - centre_column) ** 2
    return np.exp(-squared / (2 * sigma_pixels**2))


def test_the_peak_offset_is_from_the_middle_pixel_in_micrometres_and_below_a_pixel() -> None:
    grid = gaussian_grid(32 + 2.4, 32, sigma_pixels=5.0)

    section = section_through_peak(grid, PIXEL_UM)

    assert section.peak_offset_um == pytest.approx(0.24, abs=0.005)  # not the pixel's 0.2
    assert section.position_um[32] == 0.0


def test_the_width_is_the_full_width_at_half_maximum() -> None:
    sigma = 5.0
    section = section_through_peak(gaussian_grid(32, 32, sigma), PIXEL_UM)

    assert section.fwhm_um == pytest.approx(2.3548 * sigma * PIXEL_UM, rel=0.01)


def test_the_section_is_scaled_to_the_peak_of_the_grid() -> None:
    section = section_through_peak(7.0 * gaussian_grid(32, 32, 5.0), PIXEL_UM)

    assert section.values.max() == pytest.approx(1.0)


def test_a_peak_wider_than_the_grid_has_no_width() -> None:
    section = section_through_peak(gaussian_grid(32, 32, sigma_pixels=60.0), PIXEL_UM)

    assert np.isnan(section.fwhm_um)


def test_a_rounded_zero_has_no_minus_sign() -> None:
    assert signed(-0.001) == "+0.00"
    assert signed(-0.126) == "-0.13"


def test_few_fields_are_all_drawn_and_many_are_the_first_middle_and_last() -> None:
    assert chosen_panels(5) == [0, 1, 2, 3, 4]
    assert chosen_panels(MAX_PANELS + 4) == [0, (MAX_PANELS + 4) // 2, MAX_PANELS + 3]


def test_the_figure_is_written_with_a_panel_for_a_field_raycrafter_declines(tmp_path) -> None:
    zemax = section_through_peak(gaussian_grid(32, 32, 5.0), PIXEL_UM)
    panel = {
        "label": "10°",
        "zemax": zemax,
        "zemax_strehl": 0.3,
        "raycrafter": None,
        "raycrafter_strehl": None,
        "equal_amplitude": None,
        "declined": "no image",
    }

    path = psf_section_figure([panel], "title", tmp_path, "psf_section")

    assert (tmp_path / path).stat().st_size > 0


def entry(zemax_fwhm: float, ours_fwhm: float | None, offsets=(0.10, 0.12)) -> dict:
    return {
        "field": "5°",
        "pixel_um": 0.05,
        "zemax": {"peak_offset_um": offsets[0], "fwhm_um": zemax_fwhm, "strehl": 0.9},
        "raycrafter": ours_fwhm
        and {"peak_offset_um": offsets[1], "fwhm_um": ours_fwhm, "strehl": 0.9},
        "raycrafter_equal_amplitude": ours_fwhm
        and {"peak_offset_um": offsets[1], "fwhm_um": zemax_fwhm, "strehl": 0.9},
    }


def test_the_caption_quotes_how_far_apart_the_peaks_and_widths_are() -> None:
    text = raycrafter_caption([entry(0.70, 0.735)])

    assert "within 0.02 µm" in text
    assert "within 5.0 %" in text
    assert "With equal amplitudes the FWHM agrees to within 0.0 %" in text
    assert "Shown, not scored" in text


def test_the_caption_names_the_fields_where_raycrafter_gives_no_psf() -> None:
    text = raycrafter_caption([entry(0.70, None)])

    assert "RayCrafter gives no PSF at 5°" in text


def test_the_optiland_caption_says_optiland_only_and_links_the_ideal_lens_issue_and_the_figure() -> (
    None
):
    text = optiland_caption(True, "fig-psf_section")

    assert text.startswith("Optiland only (not RayCrafter)")
    assert "ideal-lens problem (issue 3)" in text  # named on the page by problem_names
    assert 'href="#fig-psf_section"' in text


def test_the_optiland_caption_has_no_ideal_lens_sentence_for_a_design_without_one() -> None:
    assert "ideal-lens" not in optiland_caption(False, None)
    assert "href" not in optiland_caption(False, None)


def test_a_caption_with_links_is_kept_as_html_and_its_alt_text_is_plain() -> None:
    page = figure_html(
        "raycrafter_analysis", "figs/a.png", "plain", caption_html='<a href="#x">y</a>'
    )

    assert '<figcaption><a href="#x">y</a></figcaption>' in page
    assert 'alt="plain"' in page


def test_a_design_has_an_ideal_lens_when_its_zmx_has_a_paraxial_surface(tmp_path) -> None:
    (tmp_path / "a.zmx").write_text("SURF 1\n  TYPE PARAXIAL\nSURF 2\n  TYPE STANDARD\n")
    assert has_ideal_lens(tmp_path)

    (tmp_path / "a.zmx").write_text("SURF 1\n  TYPE STANDARD\n")
    assert not has_ideal_lens(tmp_path)
