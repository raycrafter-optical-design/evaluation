"""Crop Zemax's Cross-Section picture to its drawing, at page-build time.

Zemax saves the 2D layout on a whole portrait page: the drawing sits in a band across the middle
with white above and below. ``Zemax_layouts/cross_section.png`` is a Zemax output and is never
edited; ``cropped_layout`` writes a derived picture beside the page instead.

The crop is vertical only. Zemax draws z = 0 and the image plane at fixed fractions of the
picture's width (``raycrafter_comparison.LAYOUT_LEFT/RIGHT`` copies them for RayCrafter's own
layout) and both pictures are shown at the page's full width, so keeping every column keeps the
two plots at one scale in mm and the lens lines up above and below. Cropping the sides to the ink
would give each picture a different scale.

A frame, if Zemax ever draws one around the page, is removed first: four long dark lines, each
within the outer tenth of the picture. The black box's own outline is not near the page edge in
that way (and needs all four sides), so it is kept.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

INK_BELOW = 200  # a pixel darker than this (of 255) in any channel is ink
FRAME_FRACTION = 0.9  # a frame line is dark over this much of the picture's side
FRAME_ZONE = 0.1  # ... and lies in the outer tenth of the picture
PADDING_FRACTION = 0.02  # white left round the ink, of the picture's width
CROPPED_NAME = "cross_section_cropped.png"


def ink_mask(pixels: np.ndarray) -> np.ndarray:
    """True where a pixel is drawn (not near white); ``pixels`` is (rows, columns, channels)."""
    return (pixels[..., :3] < INK_BELOW).any(axis=-1)


def frame_inside(ink: np.ndarray) -> tuple[int, int, int, int]:
    """(top, bottom, left, right) bounds just inside Zemax's page frame; the whole picture if none.

    ``bottom`` and ``right`` are exclusive. A frame needs a long dark line in the outer tenth of
    all four sides.
    """
    rows, columns = ink.shape
    row_dark = ink.mean(axis=1) >= FRAME_FRACTION
    column_dark = ink.mean(axis=0) >= FRAME_FRACTION
    zone_rows, zone_columns = int(rows * FRAME_ZONE), int(columns * FRAME_ZONE)
    top = np.flatnonzero(row_dark[:zone_rows])
    bottom = np.flatnonzero(row_dark[rows - zone_rows :]) + rows - zone_rows
    left = np.flatnonzero(column_dark[:zone_columns])
    right = np.flatnonzero(column_dark[columns - zone_columns :]) + columns - zone_columns
    if not (len(top) and len(bottom) and len(left) and len(right)):
        return 0, rows, 0, columns
    return top.max() + 1, bottom.min(), left.max() + 1, right.min()


def crop_to_drawing(image: Image.Image) -> Image.Image:
    """The picture without its frame and its blank rows above and below, plus padding.

    Every column is kept (see the module doc). A picture with no ink is returned as it is.
    """
    pixels = np.asarray(image.convert("RGB"))
    ink = ink_mask(pixels)
    top, bottom, left, right = frame_inside(ink)
    inside = ink[top:bottom, left:right]
    drawn_rows = np.flatnonzero(inside.any(axis=1))
    if not len(drawn_rows):
        return image
    padding = round(PADDING_FRACTION * image.width)
    first = max(top + drawn_rows[0] - padding, 0)
    last = min(top + drawn_rows[-1] + 1 + padding, image.height)
    # Rows are cut to the drawing; the frame's columns are blanked, not cut, so scale is kept
    cropped = Image.fromarray(pixels[first:last].copy())
    if (left, right) != (0, image.width) or (top, bottom) != (0, image.height):
        blank = np.asarray(cropped).copy()
        blank[:, :left] = 255
        blank[:, right:] = 255
        blank[: max(top - first, 0)] = 255
        blank[max(bottom - first, 0) :] = 255
        cropped = Image.fromarray(blank)
    return cropped


def cropped_layout(source: Path, folder: Path) -> Path:
    """Write the cropped picture of ``source`` to ``folder / CROPPED_NAME``; return its path."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / CROPPED_NAME
    with Image.open(source) as image:
        crop_to_drawing(image).save(path)
    return path
