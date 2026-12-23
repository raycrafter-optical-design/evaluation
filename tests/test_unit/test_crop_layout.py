"""The Zemax layout is cropped to its drawing at page-build time (``pages/crop_layout.py``)."""

import numpy as np
from PIL import Image

from evaluation_tools.pages import crop_layout


def synthetic_page(frame: bool) -> np.ndarray:
    """A 1000 x 1400 white page: a box and a ray in a band, optionally a black page frame."""
    page = np.full((1400, 1000, 3), 255, np.uint8)
    page[600:700, 300:700] = 0
    page[610:690, 310:690] = 255  # the box is an outline
    page[650, 50:300] = (255, 0, 0)  # a ray out to the left edge of the drawing
    if frame:
        page[20:24, 20:980] = 0
        page[1376:1380, 20:980] = 0
        page[20:1380, 20:24] = 0
        page[20:1380, 976:980] = 0
    return page


def test_crop_removes_the_white_rows_and_keeps_every_column() -> None:
    cropped = crop_layout.crop_to_drawing(Image.fromarray(synthetic_page(frame=False)))
    pad = round(crop_layout.PADDING_FRACTION * 1000)
    assert cropped.size == (1000, 100 + 2 * pad)  # the box is 100 rows tall
    pixels = np.asarray(cropped)
    assert (pixels[: pad - 1] == 255).all() and (pixels[-pad + 1 :] == 255).all()
    assert (pixels[pad] < 255).any()  # the first drawn row, uniformly padded


def test_crop_drops_the_page_frame_but_keeps_the_box() -> None:
    cropped = crop_layout.crop_to_drawing(Image.fromarray(synthetic_page(frame=True)))
    pad = round(crop_layout.PADDING_FRACTION * 1000)
    assert cropped.size == (1000, 100 + 2 * pad)
    pixels = np.asarray(cropped)
    assert (pixels[:, :40] == 255).all() and (pixels[:, 960:] == 255).all()  # no frame columns
    assert (pixels[pad, 300:700] == 0).all()  # the box's top edge


def test_box_alone_is_not_taken_for_a_frame() -> None:
    page = np.full((1400, 1000, 3), 255, np.uint8)
    page[300:1100, 20:980] = 0  # a huge filled rectangle in the middle, not in the outer tenth
    assert crop_layout.frame_inside(crop_layout.ink_mask(page)) == (0, 1400, 0, 1000)


def test_blank_picture_is_returned_unchanged() -> None:
    blank = Image.new("RGB", (100, 140), "white")
    assert crop_layout.crop_to_drawing(blank).size == (100, 140)


def test_cropped_layout_writes_a_copy_and_leaves_the_source(tmp_path) -> None:
    source = tmp_path / "Zemax_layouts" / "cross_section.png"
    source.parent.mkdir()
    Image.fromarray(synthetic_page(frame=False)).save(source)
    before = source.read_bytes()
    written = crop_layout.cropped_layout(source, tmp_path / "HTML_summary")
    assert written == tmp_path / "HTML_summary" / crop_layout.CROPPED_NAME
    with Image.open(written) as image:
        assert image.size[1] < 1400
    assert source.read_bytes() == before


def test_a_view_shown_alone_is_cut_to_its_ink_on_every_side_without_the_axis_triad() -> None:
    page = np.full((1000, 1400, 3), 255, np.uint8)
    page[400:500, 600:900] = 0  # the drawing
    page[930:970, 20:60] = 0  # Zemax's axis triad, bottom left
    cropped = crop_layout.crop_to_ink(Image.fromarray(page))
    pad = round(crop_layout.PADDING_FRACTION * 1400)
    assert cropped.size == (300 + 2 * pad, 100 + 2 * pad)
