"""The MTF of Zemax's Physical Optics Propagation, from the irradiance it stores (evaluation #160).

``from_zemax/zemax_pop.py`` writes ``Zemax_reference_output/pop/field_<n>_irradiance.csv.gz``: the
irradiance of a uniform beam propagated from the entrance pupil to the image, as ``# key: value``
header lines (``dx_mm``, ``dy_mm``, ``nx``, ``ny``, ...) and then one line for each row of the
grid. This reads it, and works out the MTF the way any PSF gives one: the modulus of the Fourier
transform of the line spread function along y (the tangential MTF) and along x (the sagittal),
each scaled to 1 at zero frequency. Nothing here is scored; the page shows it beside Zemax's FFT
and Huygens MTFs (``pages/zemax_spread.py``, numbers from ``pop_comparison.py``).

The grid is ``[y, x]``: the first axis is y (the field's direction, so the tangential one). That
is how ``zemax_pop.write_irradiance`` writes OpticStudio's data grid; the SMOD4.5 field at 10 deg
shows it, as its centroid is off centre along the first axis (coma lies along the field) and
its pixel is wider there.

NumPy only, so that it can be read and tested anywhere.
"""

from __future__ import annotations

import gzip
from pathlib import Path

import numpy as np


def read_text(path: Path) -> str:
    """The text of a POP file, gzipped (``.csv.gz``, how the run stores it) or plain (``.csv``)."""
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            return stream.read()
    return path.read_text(encoding="utf-8")


def irradiance_files(folder: Path) -> dict[int, Path]:
    """The POP irradiance files of a ``pop/`` folder by field number, ``field_<n>_irradiance.csv.gz``
    or, if only that exists, ``.csv``."""
    found: dict[int, Path] = {}
    for pattern in ("field_*_irradiance.csv", "field_*_irradiance.csv.gz"):  # .gz last: it wins
        for path in folder.glob(pattern):
            found[int(path.name.split("_")[1])] = path
    return dict(sorted(found.items()))


def read_irradiance(path: Path) -> tuple[np.ndarray, dict[str, str]]:
    """The irradiance grid of a POP file and its header.

    Returns
    -------
    tuple
        The grid (rows along y, columns along x) and the ``# key: value`` lines as text.
    """
    header: dict[str, str] = {}
    rows = []
    for line in read_text(path).splitlines():
        if line.startswith("#"):
            key, _, value = line[1:].partition(":")
            header[key.strip()] = value.strip()
        elif line.strip():
            rows.append([float(value) for value in line.split(",")])
    return np.array(rows, dtype=float), header


def mtf_of_irradiance(grid: np.ndarray, dx_mm: float, dy_mm: float) -> dict[str, np.ndarray]:
    """Tangential and sagittal MTF of an irradiance grid.

    Parameters
    ----------
    grid : numpy.ndarray
        Irradiance, rows along y and columns along x.
    dx_mm, dy_mm : float
        The pixel size along x and y.

    Returns
    -------
    dict
        ``frequency_x`` and ``frequency_y`` (cycles/mm), ``sagittal`` (the transform along x) and
        ``tangential`` (along y), each from frequency 0 where it is 1.
    """
    line_along_y = grid.sum(axis=1)
    line_along_x = grid.sum(axis=0)
    tangential = np.abs(np.fft.rfft(line_along_y))
    sagittal = np.abs(np.fft.rfft(line_along_x))
    return {
        "frequency_y": np.fft.rfftfreq(line_along_y.size, d=abs(dy_mm)),
        "frequency_x": np.fft.rfftfreq(line_along_x.size, d=abs(dx_mm)),
        "tangential": tangential / tangential[0],
        "sagittal": sagittal / sagittal[0],
    }


def mtf_at(path: Path, frequency_per_mm: float) -> dict[str, float]:
    """The POP file's tangential and sagittal MTF at one frequency (interpolated; NaN beyond the
    highest frequency the pixel size allows)."""
    grid, header = read_irradiance(path)
    curves = mtf_of_irradiance(grid, float(header["dx_mm"]), float(header["dy_mm"]))
    return {
        name: float(
            np.interp(
                frequency_per_mm,
                curves[axis],
                curves[name],
                right=np.nan,
            )
        )
        for name, axis in (("tangential", "frequency_y"), ("sagittal", "frequency_x"))
    }


def curves_of(path: Path) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """The POP file's MTF as ``zemax_reference.curves`` gives Zemax's: ``Tangential`` and
    ``Sagittal``, each as (frequency in cycles/mm, modulation), up to the highest frequency the
    pixel size allows (the Nyquist frequency)."""
    grid, header = read_irradiance(path)
    found = mtf_of_irradiance(grid, float(header["dx_mm"]), float(header["dy_mm"]))
    return {
        "Tangential": (found["frequency_y"], found["tangential"]),
        "Sagittal": (found["frequency_x"], found["sagittal"]),
    }


def grid_numbers(grid: np.ndarray, header: dict[str, str]) -> dict[str, float]:
    """What decides whether a POP irradiance grid can give an MTF.

    Parameters
    ----------
    grid : numpy.ndarray
        Irradiance, rows along y.
    header : dict
        The file's ``# key: value`` lines (``dx_mm``, ``dy_mm``).

    Returns
    -------
    dict
        ``pixel_um`` (x, y), ``window_um`` (x, y), ``nyquist_per_mm`` (x, y: the highest
        frequency the pixel allows), ``power`` (the grid's sum times the pixel area, in the
        units of an input irradiance of 1 per mm squared) and ``edge_energy_fraction`` (the
        share of the energy in the outer 1/16 of the width on each side, which a wrapped-round
        transform would fold back in).
    """
    dx_mm, dy_mm = float(header["dx_mm"]), float(header["dy_mm"])
    rows, columns = grid.shape
    border_y, border_x = max(rows // 16, 1), max(columns // 16, 1)
    inner = grid[border_y:-border_y, border_x:-border_x]
    return {
        "pixel_um": [1000 * dx_mm, 1000 * dy_mm],
        "window_um": [1000 * dx_mm * columns, 1000 * dy_mm * rows],
        "nyquist_per_mm": [0.5 / dx_mm, 0.5 / dy_mm],
        "power": float(grid.sum() * dx_mm * dy_mm),
        "edge_energy_fraction": float(1.0 - inner.sum() / grid.sum()),
    }
