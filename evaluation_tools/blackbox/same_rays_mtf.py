"""Why RayCrafter's MTF and Zemax's differ for a lens with its stop inside (``same_rays.py``).

Each is worked out again here from Zemax's own rays (directions, and optical path across the stop):

* Zemax's, with the shortcut its FFT MTF takes (evaluation #263): directions linear across the stop;
* RayCrafter's, with the true directions and RayCrafter's filling: even where a round beam enters;
* the MTF of Zemax's filling without the shortcut, which neither program gives.

If the first two come out, they are the whole difference. Nothing here is scored.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from raycrafter import Bench

from evaluation_tools.blackbox.same_rays import Launcher, matching_pupil_points
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.compare_raycrafter import field_index
from evaluation_tools.from_zemax.raycrafter_rays_focus import zemax_rays_at_image

ORDER = 11  # of the polynomials through the rays
SAMPLES = 420  # across the pupil
MARGIN = 1.06  # how much wider than the pupil the grid is
STEP = 1e-5  # of the pupil's radius, for the density of the light


def terms(at: np.ndarray) -> np.ndarray:
    """The terms of a polynomial of order ``ORDER`` at points (n, 2)."""
    powers = [(i, j) for i in range(ORDER + 1) for j in range(ORDER + 1 - i)]
    return np.column_stack([at[:, 0] ** i * at[:, 1] ** j for i, j in powers])


def fitted(at: np.ndarray, values: np.ndarray) -> np.ndarray:
    """The coefficients of the polynomial through ``values`` at ``at``."""
    return np.linalg.lstsq(terms(at), values, rcond=None)[0]


def density(coefficients: np.ndarray, at: np.ndarray) -> np.ndarray:
    """How much area of the mapped plane each unit of area at ``at`` stands for."""
    slopes = [
        (terms(at + step) @ coefficients - terms(at - step) @ coefficients) / (2 * STEP)
        for step in (np.array([STEP, 0.0]), np.array([0.0, STEP]))
    ]
    return np.abs(slopes[0][:, 0] * slopes[1][:, 1] - slopes[0][:, 1] * slopes[1][:, 0])


def overlap(amplitude: np.ndarray, waves: np.ndarray, lit: np.ndarray) -> np.ndarray:
    """The modulus of the pupil's overlap with itself, moved by each number of samples in y and x."""
    pupil = np.where(lit, amplitude * np.exp(2j * np.pi * waves), 0).reshape(SAMPLES, SAMPLES)
    padded = np.zeros((3 * SAMPLES, 3 * SAMPLES), complex)
    padded[:SAMPLES, :SAMPLES] = pupil
    moved = np.abs(np.fft.fft2(np.abs(np.fft.fft2(padded)) ** 2))
    return moved / moved[0, 0]


def along(
    moved: np.ndarray, axis: int, half_width: float, frequency: np.ndarray, um: float
) -> np.ndarray:
    """The MTF at each frequency (cycles/mm) along y (``axis`` 1) or x (0), from an ``overlap`` of a
    pupil whose radius is ``half_width`` in direction cosines times index."""
    line = moved[:, 0] if axis else moved[0, :]
    step = 2 * MARGIN * half_width / (SAMPLES - 1)
    half = 3 * SAMPLES // 2
    return np.interp(frequency * um * 1e-3 / step, np.arange(half), line[:half])


def compare_field(
    bench: Bench, index: int, traced: dict, description: dict, details: Path, um: float
) -> dict[str, float]:
    """The largest MTF differences of one field, tangential and sagittal (``compare``)."""
    slopes = zemax_rays_at_image(traced, description)[:, 2:]
    medium = float(description["surfaces"][-1]["index"])
    cosines = medium * slopes / np.sqrt(1 + (slopes**2).sum(1))[:, None]
    stop = np.column_stack([traced["px"], traced["py"]])
    chief = int(np.argmin(np.hypot(*stop.T)))
    entry = matching_pupil_points(Launcher(bench, index, um), slopes, stop)
    waves = traced["opd"] - traced["opd"][chief]
    radius = float(np.abs(cosines - cosines[chief]).max())
    direction = (cosines - cosines[chief]) / radius

    side = np.linspace(-MARGIN, MARGIN, SAMPLES)
    grid = np.column_stack([each.ravel() for each in np.meshgrid(side, side)])
    to_stop, to_entry = fitted(direction, stop), fitted(direction, entry)
    in_stop = np.hypot(*(terms(grid) @ to_stop).T) <= 1
    in_beam = np.hypot(*(terms(grid) @ to_entry).T) <= 1
    path = terms(grid) @ fitted(direction, waves)
    even_in_stop = overlap(np.sqrt(density(to_stop, grid)), path, in_stop)
    even_in_beam = overlap(np.sqrt(density(to_entry, grid)), path, in_stop & in_beam)
    linear = overlap(np.ones(len(grid)), terms(grid) @ fitted(stop, waves), np.hypot(*grid.T) <= 1)

    theirs, _ = zemax.mtf_to_compare(details, "fft")
    ours = bench.mtf(index)
    worst = {"zemax_shortcut": 0.0, "raycrafter_filling": 0.0, "zemax_true": 0.0, "own": 0.0}
    for axis, name in ((1, "Tangential"), (0, "Sagittal")):
        frequency, modulation = (np.asarray(each) for each in theirs[name])
        raycrafter = np.interp(frequency, ours.frequency, getattr(ours, name.lower()))
        across = cosines[np.argmax(stop[:, axis]), axis] - cosines[np.argmin(stop[:, axis]), axis]
        shortcut = along(linear, axis, abs(across) / 2, frequency, um)
        filling = along(even_in_beam, axis, radius, frequency, um)
        true = along(even_in_stop, axis, radius, frequency, um)
        for key, one, other in (
            ("zemax_shortcut", modulation, shortcut),
            ("raycrafter_filling", raycrafter, filling),
            ("zemax_true", modulation, true),
            ("own", raycrafter, modulation),
        ):
            worst[key] = max(worst[key], float(np.nanmax(np.abs(one - other))))
    return worst


def compare(bench: Bench, design_dir: Path, system: str) -> dict[str, float]:
    """The largest MTF differences over the fields of a run.

    Returns
    -------
    dict
        ``zemax_shortcut``: Zemax's from the one worked out with its shortcut. ``raycrafter_filling``:
        RayCrafter's from the one worked out with its filling. ``zemax_true``: Zemax's from that of its
        own filling without the shortcut. ``own``: RayCrafter's from Zemax's.
    """
    folder = zemax.reference_folder(design_dir) / system
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    um = next(w["wavelength"] for w in description["wavelengths_um"] if w["primary"])
    rays = zemax.rays_by(folder / "rays_at_image.csv", "field")
    found = []
    for number in zemax.read_table(folder / "fields.csv"):
        angle = float(number["field_y_deg"])
        details = zemax.field_folder(design_dir, system, angle, "deg")
        index = field_index(bench, angle, 1000 * um, 1e-6)
        found.append(compare_field(bench, index, rays[number["field"]], description, details, um))
    return {key: max(each[key] for each in found) for key in found[0]}
