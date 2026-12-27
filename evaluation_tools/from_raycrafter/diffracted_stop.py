"""The MTF of a hard-edged beam whose edge is carried to the lenses by diffraction, not by rays.

Zemax and RayCrafter both take the rays' light on some surface near the image and sum it from there.
Where a beam's edge is sharp a long way in front of the lenses, and the wavefront bends fast near
that edge, rays do not say what the light at the lenses is, and the answer depends on the surface.

This works it out without that choice, for a beam on the axis of a round system:

1. the evenly lit disc of the stop goes a distance to the lenses' front focal plane by Fresnel's
   integral (its angular spectrum; exact here: the angles are under 0.01 rad),
2. at the front focal plane each height is one direction at the image (that is what that plane
   is), so there the light gets the traced rays' phase and is laid over itself.

Step 2 needs the rays' direction and phase to depend on the height at that plane alone, whatever
their angle in front of it. ``diesel2p_wave_check.lens_as_a_plane`` measures how well they do.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from scipy.ndimage import map_coordinates

GRID = 2048  # across the beam's plane
GRID_HALF_WIDTH = 2.0  # stop radii
ANGLE_GRID = 1200  # across the image's directions


def diffracted_disc(
    radius_mm: float, distance_mm: float, wavelength_mm: float
) -> tuple[np.ndarray, float]:
    """An evenly lit disc after ``distance_mm``: the field on a square grid, and the grid's step
    (mm). The disc's edge cells count for the share of them inside it."""
    step_mm = 2 * GRID_HALF_WIDTH * radius_mm / GRID
    line = (np.arange(GRID) - GRID // 2) * step_mm
    disc = np.clip((radius_mm - np.hypot(line[:, None], line)) / step_mm + 0.5, 0.0, 1.0)
    frequency = np.fft.fftfreq(GRID, step_mm)
    turn = np.pi * wavelength_mm * distance_mm * (frequency[:, None] ** 2 + frequency**2)
    return np.fft.ifft2(np.fft.fft2(disc) * np.exp(-1j * turn)), step_mm


def mtf(
    frequencies_per_mm: np.ndarray,
    radius_mm: float,
    distance_mm: float,
    wavelength_mm: float,
    reach_mm: float,
    cosine_at: Callable[[np.ndarray], np.ndarray],
    waves_at: Callable[[np.ndarray], np.ndarray],
) -> np.ndarray:
    """The MTF of the disc carried to the front focal plane.

    Parameters
    ----------
    frequencies_per_mm : numpy.ndarray
        Where to give it (cycles/mm).
    radius_mm, distance_mm : float
        The stop's radius, and how far in front of the front focal plane it is.
    wavelength_mm : float
        In vacuum.
    reach_mm : float
        The largest height at the front focal plane whose light the lenses pass.
    cosine_at, waves_at : callable
        The optical direction cosine at the image, and the phase there as a plane wave (waves), of
        the light at a height (mm) of the front focal plane.
    """
    field, step_mm = diffracted_disc(radius_mm, distance_mm, wavelength_mm)
    heights_mm = np.linspace(0.0, reach_mm, 4000)
    cosines = cosine_at(heights_mm)
    line = (np.arange(ANGLE_GRID) - ANGLE_GRID // 2) * 2 * cosines[-1] / ANGLE_GRID
    cosine = np.hypot(line[:, None], line)
    height_mm = np.interp(cosine, cosines, heights_mm)
    # mm of height for each unit of cosine; at the middle, that of the first step
    scale = np.full_like(cosine, heights_mm[1] / cosines[1])
    np.divide(height_mm, cosine, out=scale, where=cosine > 0)
    places = [line[:, None] * scale / step_mm + GRID // 2, line * scale / step_mm + GRID // 2]
    light = map_coordinates(field.real, places) + 1j * map_coordinates(field.imag, places)
    light = np.where(cosine < cosines[-1], light, 0.0) * np.exp(2j * np.pi * waves_at(height_mm))

    # Laid over itself, by the Wiener-Khinchin theorem; one row is one direction of frequency.
    spectrum = np.abs(np.fft.fft2(light, (2 * ANGLE_GRID, 2 * ANGLE_GRID))) ** 2
    overlap = np.abs(np.fft.ifft(spectrum.sum(axis=0))[:ANGLE_GRID])
    shifts = np.arange(ANGLE_GRID) * (line[1] - line[0]) / wavelength_mm
    return np.interp(frequencies_per_mm, shifts, overlap / overlap[0])
