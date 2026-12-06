"""The MTF of Zemax's Physical Optics Propagation, from the irradiance it stores (evaluation #160).

``from_zemax/zemax_pop.py`` writes ``Zemax_reference_output/pop/field_<n>_irradiance.csv``: the
irradiance of a uniform beam propagated from the entrance pupil to the image, as ``# key: value``
header lines (``dx_mm``, ``dy_mm``, ``nx``, ``ny``, ...) and then one line for each row of the
grid. This reads it, and works out the MTF the way any PSF gives one: the modulus of the Fourier
transform of the line spread function along y (the tangential MTF) and along x (the sagittal),
each scaled to 1 at zero frequency. Nothing here is scored; the page shows it beside Zemax's FFT
and Huygens MTFs (``pages/zemax_spread.py``).

NumPy only, so that it can be read and tested anywhere.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np


def read_irradiance(path: Path) -> tuple[np.ndarray, dict[str, str]]:
    """The irradiance grid of a POP file and its header.

    Returns
    -------
    tuple
        The grid (rows along y, columns along x) and the ``# key: value`` lines as text.
    """
    header: dict[str, str] = {}
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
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
