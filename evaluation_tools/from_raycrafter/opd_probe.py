"""RayCrafter's per-ray optical path against Zemax's, for the ideal-lens probe (raycrafter #217).

Zemax's Paraxial surface adds a phase that depends on its OPD mode: mode 1 "integrates the actual
phase introduced by the surface" (what RayCrafter's export writes), mode 0 uses the parabasal
ray's sphere. ``make_zemax_reference.py`` runs a design with ``also_paraxial_opd_mode_0`` in both,
and saves every ray's OPD at the image (``rays_at_image.csv``) and for a sagittal-only fan
(``rays_at_image_sagittal_fan.csv``). Here RayCrafter's phase is read at Zemax's own pupil points
(``raycrafter.core.wavefront.trace_pupil_points``; its phase is minus Zemax's ``opd``, in waves,
both about the chief ray) and the root-mean-square difference is taken over the rays that get
through, for every field and each Zemax mode.

RayCrafter fits the slopes of the rays it traces with a polynomial of the lowest degree that
follows them (up to ``POLYNOMIAL_DEGREE``, raycrafter #233), so its phase at a ray depends on which
other rays are traced with it, beyond the fit's tolerance: the fan's points are traced together
with the full set, never alone (a single line of rays does not fix a two-dimensional fit).
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import numpy as np
from raycrafter import Bench
from raycrafter.core import ideal_lens_path
from raycrafter.core.wavefront import trace_pupil_points

from evaluation_tools.from_zemax import zemax_reference as zemax

MODE_1 = "as_exported"
MODE_0 = "as_exported_paraxial_opd_mode_0"
ALL_RAYS = "rays_at_image.csv"
SAGITTAL_FAN = "rays_at_image_sagittal_fan.csv"
CHECK_DEGREES = (4, 10, 12)  # highest degrees allowed in the diagnostic: too low, then enough
KEY_DIGITS = 9  # pupil coordinates are matched to this many decimals


@contextmanager
def highest_polynomial_degree(degree: int) -> Iterator[None]:
    """RayCrafter's ideal-lens path with the polynomial fitted to the arriving slopes allowed
    only up to this degree, for the ``with`` block (RayCrafter takes the lowest degree that
    follows the slopes, up to ``POLYNOMIAL_DEGREE``): a diagnostic of how much of a difference
    is the fit."""
    original = ideal_lens_path.POLYNOMIAL_DEGREE
    ideal_lens_path.POLYNOMIAL_DEGREE = degree
    try:
        yield
    finally:
        ideal_lens_path.POLYNOMIAL_DEGREE = original


def _key(px: np.ndarray, py: np.ndarray) -> list[tuple[float, float]]:
    """Pupil points as hashable keys, rounded."""
    return [(round(float(x), KEY_DIGITS), round(float(y), KEY_DIGITS)) for x, y in zip(px, py)]


def _rms(values: np.ndarray) -> float:
    """Root-mean-square, NaN for none."""
    return float(np.sqrt(np.mean(values**2))) if values.size else float("nan")


def phase_waves(bench: Bench, index: int, px: np.ndarray, py: np.ndarray) -> dict[tuple, float]:
    """RayCrafter's phase (waves, about the chief ray) of the rays of one field through the pupil
    points, for those that get through, by rounded pupil point."""
    state = bench.state()
    wave = trace_pupil_points(state, [state.fields[index]], px, py)[0]
    waves = wave.phase_mm / (wave.wavelength_nm * 1e-6)
    return dict(zip(_key(wave.pupil_x, wave.pupil_y), waves))


def _difference(ours: dict[tuple, float], theirs: dict[str, np.ndarray], keep: np.ndarray) -> float:
    """The RMS difference (waves) of RayCrafter's phase from minus Zemax's OPD, over the rays of
    ``theirs`` picked by ``keep`` that get through in both programs."""
    through = keep & (theirs["vignetteCode"] == 0) & np.isfinite(theirs["opd"])
    keys = _key(theirs["px"][through], theirs["py"][through])
    pairs = [(ours[key], opd) for key, opd in zip(keys, theirs["opd"][through]) if key in ours]
    if not pairs:
        return float("nan")
    mine, zemax_opd = np.array(pairs).T
    return _rms(mine + zemax_opd)


def _traced_together(
    bench: Bench, index: int, full: dict[str, np.ndarray], fan: dict[str, np.ndarray]
) -> dict[tuple, float]:
    """RayCrafter's phase of the full set of Zemax's pupil points and the sagittal fan's, traced
    together."""
    return phase_waves(
        bench,
        index,
        np.concatenate([full["px"], fan["px"]]),
        np.concatenate([full["py"], fan["py"]]),
    )


def probe(bench: Bench, design_dir: Path) -> dict[str, Any] | None:
    """RayCrafter's per-ray phase against Zemax's mode 1 and mode 0, every field; None where the
    design has no sagittal fan (it is not a probe).

    Returns
    -------
    dict
        ``fields`` (one entry per field: ``field``, ``zemax_opd_rms_waves``, ``mode_1`` and
        ``mode_0`` each with ``all_rays``, ``tangential_fan`` and ``sagittal_fan`` RMS differences
        in waves, ``zemax_mode_1_minus_mode_0_rms_waves``), ``highest_polynomial_degree`` (RayCrafter's
        limit, ``POLYNOMIAL_DEGREE``) and ``degree_check`` (for each of ``CHECK_DEGREES``, the
        limit set to it: the RMS over ``all_rays`` and the ``tangential_fan`` against mode 1 at
        every field, which shows how much of a difference is the polynomial fit).
    """
    reference = zemax.reference_folder(design_dir)
    if not (reference / MODE_1 / SAGITTAL_FAN).exists():
        return None
    rays = {
        name: {
            "full": zemax.rays_by(reference / name / ALL_RAYS, "field"),
            "fan": zemax.rays_by(reference / name / SAGITTAL_FAN, "field"),
        }
        for name in (MODE_1, MODE_0)
        if (reference / name).is_dir()
    }
    fields = list(rays[MODE_1]["full"])
    result: dict[str, Any] = {
        "fields": [],
        "highest_polynomial_degree": ideal_lens_path.POLYNOMIAL_DEGREE,
        "degree_check": {},
    }
    for index, field in enumerate(fields):
        full, fan = rays[MODE_1]["full"][field], rays[MODE_1]["fan"][field]
        ours = _traced_together(bench, index, full, fan)
        entry: dict[str, Any] = {"field": field}
        for name, label in ((MODE_1, "mode_1"), (MODE_0, "mode_0")):
            if name not in rays:
                continue
            theirs, theirs_fan = rays[name]["full"][field], rays[name]["fan"][field]
            everything = np.ones(len(theirs["px"]), dtype=bool)
            entry[label] = {
                "all_rays": _difference(ours, theirs, everything),
                "tangential_fan": _difference(ours, theirs, np.abs(theirs["px"]) < 1e-12),
                "sagittal_fan": _difference(ours, theirs_fan, np.ones(len(theirs_fan["px"]), bool)),
            }
        through = (full["vignetteCode"] == 0) & np.isfinite(full["opd"])
        entry["zemax_opd_rms_waves"] = _rms(full["opd"][through])
        if MODE_0 in rays:
            other = rays[MODE_0]["full"][field]
            entry["zemax_mode_1_minus_mode_0_rms_waves"] = _rms(
                (full["opd"] - other["opd"])[through]
            )
        result["fields"].append(entry)
    for degree in CHECK_DEGREES:
        with highest_polynomial_degree(degree):
            result["degree_check"][str(degree)] = {"all_rays": [], "tangential_fan": []}
            for index, field in enumerate(fields):
                full, fan = rays[MODE_1]["full"][field], rays[MODE_1]["fan"][field]
                ours = _traced_together(bench, index, full, fan)
                everything = np.ones(len(full["px"]), dtype=bool)
                found = result["degree_check"][str(degree)]
                found["all_rays"].append(_difference(ours, full, everything))
                found["tangential_fan"].append(_difference(ours, full, np.abs(full["px"]) < 1e-12))
    return result
