"""The ray set of a light guide (a fibre end), made from the definition of the source.

Zemax traces this set through a design's exported file (``from_zemax/zemax_light_guide.py``), and
RayCrafter traces the same set through its own optic (``light_guide_throughput.py``), so that the
two can be compared ray by ray as well as in total.

The source is a disc, the guide's core, of radius ``R`` on the plane z = 0, each point of which
emits light of the same radiance in every direction within the guide's NA. So:

* the position is uniform by area on the disc: ``r = R sqrt(u1)``, ``phi = 2 pi u2``;
* the direction sines ``(L, M)`` are uniform in the disc of radius NA: ``sqrt(L^2 + M^2) =
  NA sqrt(u3)`` at azimuth ``2 pi u4``, and ``N = sqrt(1 - L^2 - M^2)`` (in air).

(Even radiance means power per unit solid angle proportional to cos(theta), which is uniform in
the direction sines.) The four numbers ``u1`` to ``u4`` of ray ``k`` are the ``k``-th point of a
scrambled Sobol sequence in four dimensions with a fixed seed, ``2**18`` of them. It is NOT what
Zemax's own pupil sampling would give: that spreads rays evenly across the pupil plane, that is
in tan(theta), where a guide's radiance is even in sin(theta); the two differ by cos^4(theta)
(raycrafter #330).

The file (``light_guide_rays.npz`` in a design's folder) holds ``x_mm``, ``y_mm``, ``L`` and ``M``
as float32 (4 MB; the rounding is 1e-7 of a mm, far below anything compared) and the numbers
that made it; ``N`` is worked out from ``L`` and ``M`` in float64 when the file is read, so every
program traces the same rays. Only numpy is needed to read it; scipy only to make it.
"""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path
from typing import Any

import numpy as np

RAYS_FILE = "light_guide_rays.npz"
SEED = 20261213
COUNT_EXPONENT = 18  # 2**18 = 262144 rays
RAY_COUNT = 2**COUNT_EXPONENT
SOURCE_Z_MM = 0.0  # the rays start on the guide's face, which is surface 0 of the exported file


def make_rays(
    core_diameter_mm: float,
    numerical_aperture: float,
    seed: int = SEED,
    count_exponent: int = COUNT_EXPONENT,
) -> dict[str, np.ndarray]:
    """The rays of a guide: position uniform by area on its core, direction sines uniform in the
    disc of radius NA (module description). Float64, before they are rounded for the file.

    Parameters
    ----------
    core_diameter_mm : float
        The core's diameter.
    numerical_aperture : float
        The guide's NA, in air: the largest direction sine.
    seed : int
        The scrambling of the Sobol sequence.
    count_exponent : int
        ``2 ** count_exponent`` rays.

    Returns
    -------
    dict of numpy.ndarray
        ``x_mm``, ``y_mm``, ``L`` and ``M`` (``N`` is ``sqrt(1 - L**2 - M**2)``; ``rays_from``).
    """
    from scipy.stats import qmc  # only for making a set; reading one needs numpy alone

    sequence = qmc.Sobol(d=4, scramble=True, seed=seed)
    first, second, third, fourth = sequence.random_base2(count_exponent).T
    radius_mm = 0.5 * core_diameter_mm * np.sqrt(first)
    position_angle = 2.0 * np.pi * second
    sine = numerical_aperture * np.sqrt(third)
    direction_angle = 2.0 * np.pi * fourth
    return {
        "x_mm": radius_mm * np.cos(position_angle),
        "y_mm": radius_mm * np.sin(position_angle),
        "L": sine * np.cos(direction_angle),
        "M": sine * np.sin(direction_angle),
    }


def write_rays(
    path: Path, core_diameter_mm: float, numerical_aperture: float, seed: int = SEED
) -> str:
    """Make a guide's rays and write them (float32) to ``path``; return the file's SHA-256."""
    rays = make_rays(core_diameter_mm, numerical_aperture, seed)
    write_npz(
        path,
        {
            "x_mm": rays["x_mm"].astype(np.float32),
            "y_mm": rays["y_mm"].astype(np.float32),
            "L": rays["L"].astype(np.float32),
            "M": rays["M"].astype(np.float32),
            "core_diameter_mm": np.asarray(core_diameter_mm),
            "numerical_aperture": np.asarray(numerical_aperture),
            "seed": np.asarray(seed),
        },
    )
    return file_sha256(path)


def write_npz(path: Path, arrays: dict[str, np.ndarray]) -> None:
    """Write arrays as a compressed ``.npz`` whose bytes depend only on them: ``numpy.savez``
    stamps each member with the time, so the same rays would give a different SHA-256 each time."""
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, values in arrays.items():
            member = zipfile.ZipInfo(f"{name}.npy", date_time=(1980, 1, 1, 0, 0, 0))
            member.compress_type = zipfile.ZIP_DEFLATED
            with archive.open(member, "w", force_zip64=True) as stream:
                np.lib.format.write_array(stream, np.asarray(values), allow_pickle=False)


def file_sha256(path: Path) -> str:
    """The SHA-256 of a file, as hexadecimal."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rays_from(x_mm: Any, y_mm: Any, L: Any, M: Any) -> dict[str, np.ndarray]:
    """Float64 rays in the frame of the guide's face (z = 0) with ``N`` worked out from ``L`` and
    ``M``; the form in which Zemax and RayCrafter are both given them."""
    x, y, l_cos, m_cos = (np.asarray(each, dtype=np.float64) for each in (x_mm, y_mm, L, M))
    return {
        "x": x,
        "y": y,
        "z": np.full(x.shape, SOURCE_Z_MM),
        "L": l_cos,
        "M": m_cos,
        "N": np.sqrt(1.0 - l_cos**2 - m_cos**2),
    }


def load_rays(path: Path) -> dict[str, np.ndarray]:
    """The rays of a file (``x``, ``y``, ``z``, ``L``, ``M``, ``N``, float64) and, under their own
    names, the numbers that made it (``core_diameter_mm``, ``numerical_aperture``, ``seed``)."""
    with np.load(path, allow_pickle=False) as data:
        rays = rays_from(data["x_mm"], data["y_mm"], data["L"], data["M"])
        for name in ("core_diameter_mm", "numerical_aperture", "seed"):
            rays[name] = np.asarray(data[name]).item()
    return rays
