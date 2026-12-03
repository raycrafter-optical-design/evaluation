"""Read a design's ``Zemax_reference_output/`` (written by ``make_zemax_reference.py``).

Imports neither Optiland nor RayCrafter: both comparisons read Zemax's numbers through here.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import numpy as np

from evaluation_tools.from_zemax.zemax_settings import OUTPUT_FOLDER, angle_label

RAY_COLUMNS = ("px", "py", "X", "Y", "Z", "L", "M", "N", "opd", "vignetteCode")


def reference_folder(design_dir: Path) -> Path:
    """Where Zemax's output for a design is."""
    return design_dir / OUTPUT_FOLDER


def read_table(path: Path) -> list[dict[str, float]]:
    """The rows of a CSV of numbers; an empty cell is NaN."""
    with path.open(encoding="utf-8", newline="") as stream:
        return [
            {key: float(value) if value else float("nan") for key, value in row.items()}
            for row in csv.DictReader(stream)
        ]


def column(rows: list[dict[str, float]], name: str) -> np.ndarray:
    """One column of a table, as an array."""
    return np.array([row[name] for row in rows])


def field_unit(rows: list[dict[str, float]]) -> str:
    """The unit of a table's fields: ``"deg"`` for beam angles, ``"mm"`` for heights."""
    return "deg" if "field_y_deg" in rows[0] else "mm"


def field_values(rows: list[dict[str, float]]) -> np.ndarray:
    """The y field of every row, in the table's ``field_unit``."""
    return column(rows, f"field_y_{field_unit(rows)}")


def traced_surfaces(description: dict) -> list[dict]:
    """The surfaces of a ``system.json`` that a loaded model has: coordinate breaks are
    absorbed into their neighbours, and surfaces Zemax ignores are not there."""
    return [
        surface
        for surface in description["surfaces"]
        if surface["type"] != "Coordinate Break" and surface.get("ignored") != "True"
    ]


def rays_by(path: Path, key: str) -> dict[float, dict[str, np.ndarray]]:
    """The rays of a ``rays_at_image.csv``, for each value of ``key``.

    ``key`` is ``configuration`` or ``field``.
    """
    groups: dict[float, list[dict[str, float]]] = {}
    for row in read_table(path):
        groups.setdefault(row[key], []).append(row)
    return {
        value: {name: column(rows, name) for name in RAY_COLUMNS} for value, rows in groups.items()
    }


def curves(path: Path) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """The curves of a ``*_curves.csv``: ``{curve: (x, y)}``.

    Where several plots share the file (the two fans), the name starts with the first word of
    the plot's description, e.g. ``"Tangential: 0.920000"``.
    """
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    several = len({row["description"] for row in rows}) > 1
    found: dict[str, list[tuple[float, float]]] = {}
    for row in rows:
        first_word = row["description"].split()[0] if several else ""
        name = f"{first_word}: {row['curve']}" if several else row["curve"]
        y = float(row["y"]) if row["y"] else float("nan")
        found.setdefault(name.strip(), []).append((float(row["x"]), y))
    return {name: tuple(np.array(points).T) for name, points in found.items()}


def grid(path: Path) -> np.ndarray:
    """The values of a ``*_grid.csv``."""
    return np.loadtxt(path, delimiter=",", comments="#")


def zernike_coefficients(path: Path) -> np.ndarray:
    """The standard Zernike coefficients (waves) of a ``zernike_standard.txt``."""
    found = re.findall(r"(?m)^Z\s+\d+\s+(-?[\d.]+)\s*:", path.read_text(encoding="utf-8"))
    return np.array([float(value) for value in found])


def huygens_strehl(path: Path) -> float:
    """The Strehl ratio (three decimals) of a ``huygens_psf.txt``."""
    return float(re.search(r"Strehl ratio:\s*([\d.]+)", path.read_text(encoding="utf-8")).group(1))


def fft_psf_strehl(path: Path) -> float | None:
    """The Strehl ratio of an ``fft_psf.txt``, or None where Zemax gives none (the aberrations
    are then too large for it)."""
    found = re.search(r"(?i)Strehl ratio:\s*([\d.]+)", path.read_text(encoding="utf-8"))
    return float(found.group(1)) if found else None


def seidel_totals(path: Path) -> np.ndarray:
    """Zemax's total S1 to S5 of a ``seidel.txt`` (six decimals)."""
    line = re.search(r"(?m)^TOT\s+(.*)$", path.read_text(encoding="utf-8")).group(1)
    return np.array([float(value) for value in line.split()[:5]])


def grid_distortion_percent(path: Path) -> np.ndarray:
    """Every point's distortion (percent) of a ``grid_distortion.txt``."""
    text = path.read_text(encoding="utf-8")
    return np.array([float(v) for v in re.findall(r"(?m)(-?[\d.]+(?:E[+-]\d+)?)\s*%\s*$", text)])


def field_folder(design_dir: Path, system: str, field: float, unit: str = "deg") -> Path:
    """The folder of one field's analyses; ``unit`` is the table's ``field_unit``."""
    return reference_folder(design_dir) / system / f"field_{angle_label(field)}_{unit}"


def galvo_folder(design_dir: Path, angle_deg: float, system: str = "as_authored") -> Path:
    """The folder of one galvo angle's analyses."""
    return reference_folder(design_dir) / system / f"galvo_{angle_label(angle_deg)}_deg"


def spot_rms_mm(path: Path) -> float:
    """The RMS spot radius of a ``spot.txt`` (Zemax's Spot Diagram listing), in mm.

    Unlike ``configurations.csv``, it counts only the rays that get through the apertures
    (twinkle_excitation: surface 1's 2 mm aperture stops 270 of 331 rays; evaluation #70).
    """
    match = re.search(r"RMS Spot Radius\s*:\s*([-+0-9.Ee]+)\s*(µm|mm)", path.read_text("utf-8"))
    if not match:
        raise ValueError(f"no RMS spot radius in {path}")
    value = float(match.group(1))
    return value / 1000 if match.group(2) == "µm" else value


def without_piston_and_tilt(
    opd: np.ndarray, px: np.ndarray, py: np.ndarray, weight: np.ndarray | None = None
) -> np.ndarray:
    """What is left of an OPD once the best plane (piston and tilt) is taken from it.

    Its RMS is what Zemax calls the RMS wavefront referenced to the centroid.
    """
    root = np.ones_like(px) if weight is None else np.sqrt(weight)
    matrix = np.stack([np.ones_like(px), px, py], axis=1)
    coefficients, *_ = np.linalg.lstsq(matrix * root[:, None], opd * root, rcond=None)
    return opd - matrix @ coefficients


def grid_header(path: Path, key: str) -> str:
    """One header value of a ``*_grid.csv``."""
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.startswith(f"# {key}:"):
                return line.split(":", 1)[1].strip()
    raise KeyError(key)


def wavefront_map_rms_waves(path: Path) -> float:
    """The RMS of a ``wavefront_map_grid.csv`` (Zemax's Wavefront Map), piston and tilt removed,
    in waves.

    The map is referenced to the chief ray, and the RMS its listing prints (four decimals) keeps
    the tilt. Taking the best plane out gives the centroid reference of Zemax's RMS operands,
    and of RayCrafter's RMS wavefront (mean and tilt removed). Every point inside the pupil
    weighs alike, as the points are evenly spaced over it; points outside it are NaN.
    """
    values = grid(path)
    if not np.isfinite(values).any():
        raise ValueError(f"no wavefront in {path}")
    rows, columns = np.indices(values.shape)
    px = float(grid_header(path, "min_x")) + columns * float(grid_header(path, "dx"))
    py = float(grid_header(path, "min_y")) + rows * float(grid_header(path, "dy"))
    inside = np.isfinite(values)
    residual = without_piston_and_tilt(values[inside], px[inside], py[inside])
    return float(np.sqrt(np.mean(residual**2)))
