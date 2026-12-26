"""Read a design's ``Zemax_reference_output/`` (written by ``make_zemax_reference.py``).

Imports neither Optiland nor RayCrafter: both comparisons read Zemax's numbers through here.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

import numpy as np
from scipy.interpolate import CubicSpline

from evaluation_tools.from_zemax.zemax_glass import zmx_text
from evaluation_tools.from_zemax.zemax_settings import OUTPUT_FOLDER, angle_label

RAY_COLUMNS = ("px", "py", "X", "Y", "Z", "L", "M", "N", "opd", "vignetteCode")

# Zemax's printed MTF table is read in place of its plotted series where it is at least this many
# times finer (in frequency step) and the series' points lie on it to TABLE_AGREES: the series is
# then the table resampled (``mtf_to_compare``; evaluation #263, #275). In the committed runs
# every table at least 3 times finer lies within 1e-4 of its series; the 14 fields whose series
# is 1.1e-3 to 0.04 off its table all have a table less than 1.5 times finer, and TABLE_AGREES
# alone keeps the series there. TABLE_FINER is a margin both reviews asked for, not a line the
# data draws: the 113 tables 1.5 to 3 times finer all lie within 5e-4 of their series too, and
# keep the series (read there, curved_mirror_parabola_f5's MTF would go 0.00497 to 0.00508,
# over the 0.005 match limit: a verdict for the operator, evaluation #316).
TABLE_FINER = 3.0
TABLE_AGREES = 1e-3
PRINTED_TABLE = "printed table"
PLOTTED_SERIES = "plotted series"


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


def apodization_intensity(description: dict, px: np.ndarray, py: np.ndarray) -> np.ndarray:
    """The intensity Zemax's apodization (``system.json``) gives each normalised pupil point.

    Gaussian with factor ``G``: amplitude ``exp(-G r**2)``, so intensity ``exp(-2 G r**2)``. It
    is what Zemax's RMS spot operand weights each ray by (``RSCE``; checked against its own rays
    on the black-box lenses and SMOD4.5, 2026-12-05). Uniform, or Gaussian with factor 0 (as
    Zemax itself takes it): 1 everywhere.

    Raises
    ------
    ValueError
        If the apodization is Gaussian and the run did not record its factor: give it with
        ``with_apodization_factor``, from the lens file, rather than guess.
    """
    if description.get("apodization") != "Gaussian":
        return np.ones_like(np.asarray(px, dtype=float))
    factor = description.get("apodization_factor")
    if factor is None:
        raise ValueError(
            "Gaussian apodization without its factor in system.json (an older run): re-run "
            "Zemax, or take it from the lens file (with_apodization_factor)"
        )
    if factor <= 0:
        return np.ones_like(np.asarray(px, dtype=float))
    return np.exp(-2.0 * float(factor) * (np.asarray(px) ** 2 + np.asarray(py) ** 2))


def with_apodization_factor(description: dict, zmx: Path) -> dict:
    """``description`` (``system.json``) with the apodization factor of the lens file ``zmx``
    (its ``GFAC factor type`` line) where the run did not record it; otherwise unchanged."""
    if description.get("apodization_factor") is not None:
        return description
    match = re.search(r"^GFAC\s+(\S+)", zmx_text(zmx.read_bytes()), re.MULTILINE)
    if match is None:
        return description
    return description | {"apodization_factor": float(match.group(1))}


def rays_by(path: Path, key: str) -> dict[float, dict[str, np.ndarray]]:
    """The rays of a ``rays_at_image.csv``, for each value of ``key``.

    ``key`` is ``configuration`` or ``field``. ``reaches_image`` says which rays Zemax traced
    to the image: a ray lost on the way has an error code, and its numbers there mean nothing. A
    black box gives an error for the rays its own rims stop (FTH100-1064 at 20 deg), where an
    aperture gives a ray traced on and a ``vignetteCode``.
    """
    groups: dict[float, list[dict[str, float]]] = {}
    for row in read_table(path):
        groups.setdefault(row[key], []).append(row)
    return {
        value: {name: column(rows, name) for name in RAY_COLUMNS}
        | {"reaches_image": np.array([row.get("ErrorCode", 0.0) == 0 for row in rows])}
        for value, rows in groups.items()
    }


def field_scan(path: Path) -> list[dict[str, float]]:
    """The rows of a ``field_scan*.csv``, with NaN where Zemax's RMS operands failed.

    They give exactly 0, for the spot and the wavefront alike, where a ray they need has an
    error (FTH100-1064 from 17 deg, where its box stops the first rays). That is not a value to
    compare with.
    """
    rows = read_table(path)
    for row in rows:
        names = [name for name in row if name.startswith("rms_")]
        if names and all(row[name] == 0 for name in names):
            row.update(dict.fromkeys(names, float("nan")))
    return rows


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


def mtf_text(path: Path) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """The MTF of one field as Zemax prints it in its text output (``geometric_mtf.txt``, and
    ``fft_mtf.txt`` and ``huygens_mtf.txt`` through ``mtf_to_compare``):
    ``{"Tangential": (frequency, value), "Sagittal": (frequency, value)}``, at Zemax's own
    frequencies, with the values as printed (signed).

    The table starts after the header line ``Spatial Frequency<tab>Tangential<tab>Sagittal``.
    The ``*_curves.csv`` beside it is Zemax's plot series, drawn between these frequencies.
    """
    rows: list[list[float]] = []
    in_table = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("Spatial Frequency\t"):
            in_table = True
        elif in_table and line.strip():
            rows.append([float(value) for value in line.split()])
    if not rows:
        raise ValueError(f"no MTF table in {path}")
    table = np.array(rows)
    return {"Tangential": (table[:, 0], table[:, 1]), "Sagittal": (table[:, 0], table[:, 2])}


def mtf_to_compare(details: Path, method: str) -> tuple[dict[str, tuple], dict[str, str]]:
    """Zemax's FFT or Huygens MTF of one field, as the comparisons read it: its printed table
    (``<method>_mtf.txt``) where that is the same curve as its plotted series
    (``<method>_mtf_curves.csv``), only finer; else the plotted series.

    The plotted series is Zemax's curve resampled for drawing. Where it is much coarser than the
    table, reading it linearly between its points runs straight across a null of the MTF and
    makes a difference that is not there (evaluation #263: 0.0117 where the table gives 0.0038).
    The table is read only where it is at least ``TABLE_FINER`` times finer and every point of
    the series lies within ``TABLE_AGREES`` of a cubic spline through it, as far as the series
    goes: then the series holds nothing the table does not (evaluation #275). Elsewhere the
    series, which every comparison read until then, is kept: where the two differ by more (some
    FFT runs, up to 0.04), they are not the same curve sampled twice.

    Parameters
    ----------
    details : pathlib.Path
        The field's folder of Zemax analyses.
    method : str
        ``"fft"`` or ``"huygens"``.

    Returns
    -------
    tuple of (dict, dict)
        The curves, ``{"Tangential": (frequency, value), "Sagittal": (...)}`` as ``curves()``
        gives them, and which was read: ``{"read": PRINTED_TABLE or PLOTTED_SERIES}``, with
        ``"why"`` where the series is kept beside a table.
    """
    series = curves(details / f"{method}_mtf_curves.csv")
    table_path = details / f"{method}_mtf.txt"
    if not table_path.exists():
        return series, {"read": PLOTTED_SERIES, "why": "no printed table"}
    try:
        table = mtf_text(table_path)
    except ValueError:  # an afocal run prints angular frequencies, under another header
        return series, {"read": PLOTTED_SERIES, "why": "no table in cycles/mm"}
    for name in ("Tangential", "Sagittal"):
        table_frequency, table_values = table[name]
        series_frequency, series_values = series[name]
        finer = np.median(np.diff(series_frequency)) / np.median(np.diff(table_frequency))
        if finer < TABLE_FINER:
            return series, {"read": PLOTTED_SERIES, "why": f"table only {finer:.2f} times finer"}
        if table_frequency[-1] < series_frequency[-1] - 1e-9:
            return series, {"read": PLOTTED_SERIES, "why": "table ends before the series"}
        spline = CubicSpline(table_frequency, table_values)
        apart = float(np.max(np.abs(spline(series_frequency) - series_values)))
        if apart > TABLE_AGREES:
            return series, {"read": PLOTTED_SERIES, "why": f"series {apart:.1e} off the table"}
    return table, {"read": PRINTED_TABLE}


def axis_in_degrees(path: Path) -> bool:
    """Whether the x axis of a ``*_curves.csv`` is an angle in degrees (its ``x_label``).

    The field axis of a plot need not be in the file's own field unit: for fields given as real
    image heights, Zemax draws field curvature and distortion against the field angle, and warns
    of it in the text ("Field units have been changed from real image height to field angle").
    """
    with path.open(encoding="utf-8", newline="") as stream:
        return "(deg)" in next(csv.DictReader(stream)).get("x_label", "")


def grid(path: Path) -> np.ndarray:
    """The values of a ``*_grid.csv``."""
    return np.loadtxt(path, delimiter=",", comments="#")


def zernike_coefficients(path: Path) -> np.ndarray:
    """The standard Zernike coefficients (waves) of a ``zernike_standard.txt``."""
    found = re.findall(r"(?m)^Z\s+\d+\s+(-?[\d.]+)\s*:", path.read_text(encoding="utf-8"))
    return np.array([float(value) for value in found])


def largest_zernike_waves(coefficients: np.ndarray) -> float:
    """The size of Zemax's largest term of Z2 to Z21 (waves): the terms and the yardstick
    RayCrafter's Zernike rows use (piston is no aberration)."""
    return float(np.max(np.abs(coefficients[1:21])))


def rms_opd_waves(rays: dict[str, np.ndarray]) -> float:
    """The RMS of Zemax's OPD (waves, about the chief ray) over the rays that get through; 0 for
    none, which leaves a tolerance at its fixed limit."""
    through = (rays["vignetteCode"] == 0) & np.isfinite(rays["opd"])
    return float(np.sqrt(np.mean(rays["opd"][through] ** 2))) if through.any() else 0.0


def huygens_strehl(path: Path) -> float:
    """The Strehl ratio (three decimals) of a ``huygens_psf.txt``."""
    return float(re.search(r"Strehl ratio:\s*([\d.]+)", path.read_text(encoding="utf-8")).group(1))


def fft_psf_strehl(path: Path) -> float | None:
    """The Strehl ratio of an ``fft_psf.txt``, or None where Zemax gives none (the aberrations
    are then too large for it)."""
    found = re.search(r"(?i)Strehl ratio:\s*([\d.]+)", path.read_text(encoding="utf-8"))
    return float(found.group(1)) if found else None


def huygens_pixel_um(path: Path) -> float:
    """The pixel size (um) of a ``huygens_psf.txt``'s grid ("Data spacing is 4.000 um")."""
    found = re.search(r"Data spacing is\s*([\d.]+)\s*µm", path.read_text(encoding="utf-8"))
    if not found:
        raise ValueError(f"no data spacing in {path}")
    return float(found.group(1))


def fft_psf_peak(path: Path) -> float:
    """The largest value of an ``fft_psf_grid.csv`` (Zemax's FFT PSF), read as a Strehl ratio.

    ``fft_psf.txt`` prints no Strehl ratio, and says only "Values are not normalized". The scale
    is such that a diffraction-limited PSF peaks at 1: on the axis of every design with an FFT
    PSF, where the wavefront is nearly perfect, the largest value is within 0.0002 of the peak
    computed from Zemax's own Wavefront Map (``wavefront_map_strehl``), and equal to its
    Huygens Strehl ratio to the three decimals that prints. What this cannot be is an exact
    Strehl ratio: Zemax gives no unaberrated PSF of the same sampling to divide by, so the scale
    is read off the axis, and the peak is a pixel of the 256 x 256 grid (2 um), which can sit
    below the true peak: the tilted fields differ from the map's peak by 0.0007 on a Strehl of
    0.09 and by 0.0016 on 0.21.
    """
    return float(np.nanmax(grid(path)))


def wavefront_map_strehl(path: Path, padding: int = 512) -> float:
    """The Strehl ratio of a ``wavefront_map_grid.csv`` (Zemax's Wavefront Map, in waves), the
    peak of the diffraction image of the pupil with that phase and a uniform amplitude.

    The map is referenced to the chief ray, so it keeps the tilt, and the peak is searched over
    the image: the pupil is zero-padded to ``padding`` pixels square, and the largest value of
    its FFT, divided by what a perfect wavefront gives, is the Strehl ratio. Points outside the
    pupil are NaN. Raises ``ValueError`` where the map holds no light.
    """
    values = grid(path)
    inside = np.isfinite(values)
    if not inside.any():
        raise ValueError(f"no wavefront in {path}")
    amplitude = np.where(inside, np.exp(2j * np.pi * np.where(inside, values, 0.0)), 0.0)
    image = np.abs(np.fft.fft2(amplitude, s=(padding, padding))) ** 2
    return float(image.max() / inside.sum() ** 2)


def wavefront_map_has_light(path: Path) -> bool:
    """Whether a ``wavefront_map_grid.csv`` has any point inside the pupil (a field whose rays
    are all stopped has a map of NaN only)."""
    return bool(np.isfinite(grid(path)).any())


def pupil_mapping_residual(rays: dict[str, np.ndarray]) -> float:
    """How far Zemax's pupil mapping departs from a plane: the largest residual of a plane fit
    of the direction cosines L and M at the image on the pupil coordinates (px, py), over half
    the range of that cosine, for the rays that get through (evaluation #86).

    Zemax's FFT MTF takes the pupil index as linear in the direction cosine, so a field where
    this is over ``tolerances.PUPIL_MAPPING_UNEVEN`` (0.005) is one where that method is not
    exact. Returns NaN if too few rays get through.
    """
    kept = (rays["vignetteCode"] == 0) & np.isfinite(rays["L"]) & np.isfinite(rays["M"])
    if kept.sum() < 4:
        return float("nan")
    px, py = rays["px"][kept], rays["py"][kept]
    matrix = np.column_stack([np.ones_like(px), px, py])
    worst = 0.0
    for name in ("L", "M"):
        values = rays[name][kept]
        half_range = (values.max() - values.min()) / 2
        if half_range <= 0:
            continue
        coefficients, *_ = np.linalg.lstsq(matrix, values, rcond=None)
        worst = max(worst, float(np.abs(values - matrix @ coefficients).max() / half_range))
    return worst


# Zemax's Footprint Diagram text (OpticStudio's "Listing of Footprint Data"; one written by Zemax is
# in designs/from_raycrafter/clipped_negative_lens/thorlabs_file/Zemax_reference_output/) prints
# "Ray X Minimum     =\t -6.521473E-03" and so on, and "Maximum Radius". The short forms are read
# too.
FOOTPRINT_LABELS = {
    "x_min_mm": r"Ray X Min(?:imum)?",
    "x_max_mm": r"Ray X Max(?:imum)?",
    "y_min_mm": r"Ray Y Min(?:imum)?",
    "y_max_mm": r"Ray Y Max(?:imum)?",
    "max_radius_mm": r"Max(?:imum)? Radius",
}


def footprint_text_numbers(path: Path) -> dict[str, float]:
    """The numbers Zemax prints on its Footprint Diagram, from ``footprint_surface_<n>.txt``.

    Keys: ``x_min_mm``, ``x_max_mm``, ``y_min_mm``, ``y_max_mm``, ``max_radius_mm``
    (``FOOTPRINT_LABELS``), ``surface`` (the ``Surface: 18`` line) where it prints one and, if it
    prints one, ``aperture_diameter_mm`` (``Aperture Diameter: 20.0000``). Raises ``ValueError``
    if a ray limit or the largest radius is missing, so that a text of another layout is not half
    read.
    """
    text = path.read_text(encoding="utf-8")
    number = r"\s*[=:]?\s*(-?\d+(?:\.\d*)?(?:[eE][-+]?\d+)?)"
    found: dict[str, float] = {}
    for key, label in FOOTPRINT_LABELS.items():
        match = re.search(label + number, text)
        if match is None:
            raise ValueError(f"{path}: no {label!r}")
        found[key] = float(match.group(1))
    surface = re.search(r"(?m)^Surface\s*:?\s*(\d+)", text)
    if surface is not None:
        found["surface"] = int(surface.group(1))
    diameter = re.search(r"Aperture Diameter" + number, text)
    if diameter is not None:
        found["aperture_diameter_mm"] = float(diameter.group(1))
    return found


FOOTPRINT_RAY_COLUMNS = ("field", "px", "py", "X", "Y", "ErrorCode", "vignetteCode")


def footprint_rim_rays(path: Path) -> dict[int, dict[str, np.ndarray]]:
    """The rim rays of ``footprint_rim_rays_surface_<n>.csv``, for each field (numbered from 1)."""
    groups: dict[int, list[dict[str, float]]] = {}
    for row in read_table(path):
        groups.setdefault(int(row["field"]), []).append(row)
    return {
        field: {name: column(rows, name) for name in FOOTPRINT_RAY_COLUMNS}
        for field, rows in groups.items()
    }


def reaches_surface(rays: dict[str, np.ndarray], surface: int) -> np.ndarray:
    """Which rim rays reach ``surface``: traced without error and not stopped before it
    (a ``vignetteCode`` of 0, or of the surface itself, a ray its own aperture cuts off)."""
    return (
        (rays["ErrorCode"] == 0)
        & np.isin(rays["vignetteCode"], (0, surface))
        & np.isfinite(rays["X"])
        & np.isfinite(rays["Y"])
    )


def passes_surface(rays: dict[str, np.ndarray]) -> np.ndarray:
    """Which rim rays get through every surface up to and including the one they were traced to
    (``footprint_rim_rays``): those that reach it, less the ones its own aperture cuts off."""
    return reaches_surface(rays, 0)


def footprint_rim_extent(fields: dict[int, dict[str, np.ndarray]]) -> dict[str, float]:
    """The ray limits and largest radius of the rim rays of all fields at a surface, from
    ``footprint_rim_rays``, those that get through it (``passes_surface``). Empty if none do."""
    x = np.concatenate([rays["X"][passes_surface(rays)] for rays in fields.values()])
    y = np.concatenate([rays["Y"][passes_surface(rays)] for rays in fields.values()])
    if not x.size:
        return {}
    return {
        "x_min_mm": float(x.min()),
        "x_max_mm": float(x.max()),
        "y_min_mm": float(y.min()),
        "y_max_mm": float(y.max()),
        "max_radius_mm": float(np.hypot(x, y).max()),
    }


def pupil_density_spread(rays: dict[str, np.ndarray], neighbours: int = 9) -> float:
    """How unevenly Zemax's rays fill the direction-cosine disc: the largest over the smallest
    ``|J|`` of the rays that get through, ``J = d(L, M) / d(px, py)`` (evaluation #86).

    ``J`` is the area of direction-cosine space (the pupil's angular spectrum) that a unit of the
    pupil's area is sent to. The density of rays in direction cosine, which the Huygens MTF
    weights the pupil by, is ``1 / J``. Where the spread is large, the pupil's weighting is what
    separates Zemax's two MTF methods (the FFT MTF weights it by ``J^0``, the Huygens MTF by
    ``J^-1``, and an energy-conserving one by ``J^-1/2``).

    ``J`` of each ray is taken from the plane that a least-squares fit puts through it and its
    nearest neighbours (``neighbours`` rays in all, itself included): it needs no function to be
    chosen, and agrees with the Jacobian of a degree-6 polynomial fit of the whole pupil to a few
    percent on the designs here. The spread of a perfect lens or a quadratic wavefront is 1.

    Returns NaN if fewer than ``neighbours`` rays get through.
    """
    from scipy.spatial import cKDTree

    kept = (rays["vignetteCode"] == 0) & np.isfinite(rays["L"]) & np.isfinite(rays["M"])
    if kept.sum() < neighbours:
        return float("nan")
    pupil = np.column_stack([rays["px"][kept], rays["py"][kept]])
    _, nearest = cKDTree(pupil).query(pupil, k=neighbours)
    offsets = pupil[nearest] - pupil[:, None, :]  # (n, k, 2): neighbours about each ray
    design = np.concatenate([np.ones(offsets.shape[:2] + (1,)), offsets], axis=2)  # (n, k, 3)
    pseudo_inverse = np.linalg.pinv(design)  # (n, 3, k)
    slopes_l = np.einsum("nik,nk->ni", pseudo_inverse, rays["L"][kept][nearest])[:, 1:]
    slopes_m = np.einsum("nik,nk->ni", pseudo_inverse, rays["M"][kept][nearest])[:, 1:]
    jacobian = np.abs(slopes_l[:, 0] * slopes_m[:, 1] - slopes_l[:, 1] * slopes_m[:, 0])
    if jacobian.min() <= 0:
        return float("inf")
    return float(jacobian.max() / jacobian.min())


def outside_zemax_range(ours: Any, fft_curves: dict, huygens_curves: dict) -> dict[str, float]:
    """How far RayCrafter's MTF lies outside the band between Zemax's FFT and Huygens MTFs
    (each azimuth, at the frequencies of ``ours`` up to the highest both Zemax curves reach).

    They are those of Zemax's FFT MTF where RayCrafter's is worked out there
    (``mtf_at_zemax_frequencies``). RayCrafter's own coarser curve is never interpolated onto
    Zemax's frequencies: where the MTF falls steeply that makes a gap that is not there.

    Parameters
    ----------
    ours : object
        RayCrafter's MTF: ``frequency``, ``tangential`` and ``sagittal``.
    fft_curves, huygens_curves : dict
        ``curves()`` of ``fft_mtf_curves.csv`` and ``huygens_mtf_curves.csv``.

    Returns
    -------
    dict
        ``{"tangential": ..., "sagittal": ...}``: the largest amount by which RayCrafter is above
        the higher or below the lower of Zemax's two curves; 0 where it lies between them
        everywhere.
    """
    gaps = {}
    for name in ("tangential", "sagittal"):
        fft_frequency, fft_values = fft_curves[name.capitalize()]
        huygens_frequency, huygens_values = huygens_curves[name.capitalize()]
        highest = min(fft_frequency[-1], huygens_frequency[-1])
        inside = ours.frequency <= highest
        mine = getattr(ours, name)[inside]
        first = np.interp(ours.frequency[inside], fft_frequency, fft_values)
        second = np.interp(ours.frequency[inside], huygens_frequency, huygens_values)
        low, high = np.minimum(first, second), np.maximum(first, second)
        gaps[name] = float(np.maximum(np.maximum(low - mine, mine - high), 0.0).max())
    return gaps


def fft_huygens_difference(fft_curves: dict, huygens_curves: dict) -> dict[str, float]:
    """How far Zemax's own FFT MTF and Huygens MTF of a field differ: the largest absolute
    difference of each direction over the frequencies where both have a value (evaluation #86).

    Parameters
    ----------
    fft_curves, huygens_curves : dict
        ``curves()`` of ``fft_mtf_curves.csv`` and ``huygens_mtf_curves.csv``.

    Returns
    -------
    dict
        ``{"tangential": ..., "sagittal": ...}``.
    """
    differences = {}
    for name in ("Tangential", "Sagittal"):
        fft_frequency, fft_values = fft_curves[name]
        huygens_frequency, huygens_values = huygens_curves[name]
        inside = fft_frequency <= huygens_frequency[-1]
        interpolated = np.interp(fft_frequency[inside], huygens_frequency, huygens_values)
        differences[name.lower()] = float(np.abs(interpolated - fft_values[inside]).max())
    return differences


def seidel_totals(path: Path) -> np.ndarray:
    """Zemax's total S1 to S5 of a ``seidel.txt`` (six decimals)."""
    line = re.search(r"(?m)^TOT\s+(.*)$", path.read_text(encoding="utf-8")).group(1)
    return np.array([float(value) for value in line.split()[:5]])


def seidel_warning(path: Path) -> str:
    """Zemax's warnings in a ``seidel.txt`` that a surface it cannot handle "may invalidate the
    results" (e.g. a black box), joined; "" if there are none."""
    found = re.findall(
        r"(?m)^(Surface \d+ is an unsupported type.*)$", path.read_text(encoding="utf-8")
    )
    return " ".join(line.strip() for line in found)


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


def map_rms_waves(values: np.ndarray, px: np.ndarray, py: np.ndarray) -> float:
    """The RMS (waves) of a wavefront map's points once the best plane is taken from them.

    The one fit both programs' maps go through (raycrafter #243, Rob's decision of 2026-12-04):
    a least-squares plane (piston and tilt) over the pupil coordinates, every point that has a
    value weighing alike. NaN marks a point with no light.

    Parameters
    ----------
    values : numpy.ndarray
        The map, in waves, one row per pupil y and one column per pupil x.
    px, py : numpy.ndarray
        The pupil x of each column and the pupil y of each row (any evenly spaced coordinates:
        a plane stays a plane under a scale and a shift, so the residual does not depend on them).
    """
    grid_x, grid_y = np.meshgrid(px, py)
    inside = np.isfinite(values)
    if not inside.any():
        raise ValueError("no wavefront in the map")
    residual = without_piston_and_tilt(values[inside], grid_x[inside], grid_y[inside])
    return float(np.sqrt(np.mean(residual**2)))


def wavefront_map_rms_waves(path: Path) -> float:
    """The RMS of a ``wavefront_map_grid.csv`` (Zemax's Wavefront Map), piston and tilt removed,
    in waves, by ``map_rms_waves``.

    The map is referenced to the chief ray, and the RMS its listing prints (four decimals) keeps
    the tilt. RayCrafter's own map is fitted the same way (``wavefront_map_fit``), so the two
    numbers are of one convention; neither is Zemax's RMS operand or RayCrafter's reported RMS
    wavefront for a focused image, which take the tilt out in the rays' direction cosines
    (raycrafter #243; the map alone has no cosines to do that with). Every point inside the pupil
    weighs alike, as the points are evenly spaced over it; points outside it are NaN.

    Where the points are (review of round 9; it does not change this RMS, which no scale or
    shift of either axis does). The chief ray is point ``n // 2`` of each axis (Zemax's listing:
    "Center point is: Col 33, Row 32" of 64, the row counted from the top), so the header's
    ``min_x`` of -1 with ``dx`` of 2/63 is not where the points lie. The map is, by all the
    evidence, drawn in exit-pupil coordinates (the window's Use Exit Pupil is left at Zemax's
    default; not checked in Zemax itself): on US005899585, registering it against RayCrafter's
    wavefront in entrance-pupil fractions gives a scale of 0.99 along x at every field and
    0.99, 0.88 and 0.69 along y at 0, 15.12 and 21.6 mm. So RayCrafter traced at these grid
    coordinates, as entrance-pupil fractions, meets other rays (round 9 found 2.3 % on the axis
    that way), while ray fans and spots, whose pupil coordinates are the entrance pupil's in
    both programs, pair exactly.
    """
    values = grid(path)
    if not np.isfinite(values).any():
        raise ValueError(f"no wavefront in {path}")
    px = float(grid_header(path, "min_x")) + np.arange(values.shape[1]) * float(
        grid_header(path, "dx")
    )
    py = float(grid_header(path, "min_y")) + np.arange(values.shape[0]) * float(
        grid_header(path, "dy")
    )
    return map_rms_waves(values, px, py)
