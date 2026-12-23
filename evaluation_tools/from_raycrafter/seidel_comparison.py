"""RayCrafter's Seidel coefficients (``Bench.seidel``) against Zemax's, surface by surface and
summed (raycrafter #381).

For a design whose ``design.json`` has ``"compare_seidel": true``. Zemax's numbers are those of
the ``as_exported/seidel.txt`` every run writes (the ``seidel`` scan), read by
``from_zemax/zemax_seidel.parse_seidel_text`` from its waves table, which gives S to about
1e-9 mm where the mm table gives it to 5e-7.

**Signs.** RayCrafter gives Welford's S1 to S5 with Zemax's signs (``raycrafter.core.seidel``: the
marginal ray rises from the axis at the entrance pupil, a positive S1 is the undercorrected
spherical aberration of a simple positive lens), so the mapping (``RAYCRAFTER_TO_ZEMAX_SIGN``) is
the identity. It is kept as a table so that a change on either side has one place to go, and a
term that agrees only once its sign is turned over is named (``opposite_signs``), so that a sign
slip shows as such and not as a large difference.

**Surfaces.** RayCrafter has a row for each lens or mirror surface; Zemax for every surface of the
file, flat dummies and the image included. Rows that are zero in every term (to Zemax's rounding)
are left out on both sides, and the rest are paired in order if there are as many of each;
otherwise only the sums are compared, and the result says so.

Nothing is reimplemented here: RayCrafter's numbers are ``Bench.seidel``'s.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from raycrafter import Bench

from evaluation_tools.designs import load_json
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.zemax_seidel import TERMS, parse_seidel_text

SYSTEM = "as_exported"
# RayCrafter's sign of each term times this is Zemax's (see the module docstring).
RAYCRAFTER_TO_ZEMAX_SIGN = {"S1": 1.0, "S2": 1.0, "S3": 1.0, "S4": 1.0, "S5": 1.0}
# Below this (mm) a term counts as zero on RayCrafter's side; Zemax's side uses its own rounding.
ZERO_MM = 1e-12


def asks_for_seidel(design_dir: Path) -> bool:
    """Whether the design's ``design.json`` asks for the comparison (``"compare_seidel"``)."""
    path = design_dir / "design.json"
    return path.exists() and bool(load_json(path).get("compare_seidel"))


def zemax_rows(design_dir: Path, system: str = SYSTEM) -> tuple[list[dict[str, Any]], str] | None:
    """Zemax's rows (surfaces, then ``TOT``) and the file they come from; None before a run.
    ``system`` is the folder of the run (a design made in Zemax has ``own_fields`` and others).

    Each row has ``label`` (as the text has it: ``STO``, ``2``, ``IMA``, ``TOT``), ``comment``,
    ``S1_mm`` ... and ``S1_rounding_mm`` ... (``zemax_seidel.parse_seidel_text``).
    """
    folder = zemax.reference_folder(design_dir)
    text = folder / system / "seidel.txt"
    if not text.exists():
        return None
    description = load_json(folder / system / "system.json")
    wavelength_um = next(w["wavelength"] for w in description["wavelengths_um"] if w["primary"])
    rows = parse_seidel_text(text.read_text(encoding="utf-8"), wavelength_um)
    return rows, f"{system}/seidel.txt"


def terms_mm(row: dict[str, Any], key: str = "{}_mm") -> np.ndarray:
    """S1 to S5 of a row (mm)."""
    return np.array([float(row[key.format(term)]) for term in TERMS])


def opposite_signs(label: str, ours: np.ndarray, theirs: np.ndarray, limit: float) -> list[str]:
    """The terms that differ by more than ``limit`` but agree within it with RayCrafter's sign
    turned over: a sign slip, not a different number."""
    return [
        f"{term} of {label}"
        for term, mine, zemaxs in zip(TERMS, ours, theirs)
        if abs(mine - zemaxs) > limit and abs(mine + zemaxs) <= limit
    ]


def compare_seidel(
    design_dir: Path,
    bench: Bench,
    limit_mm: float = 1e-6,
    system: str = SYSTEM,
    asked: bool = False,
) -> dict | None:
    """RayCrafter's Seidel coefficients against Zemax's, or None if the design does not ask.

    Parameters
    ----------
    design_dir : pathlib.Path
        A design made in RayCrafter.
    bench : raycrafter.Bench
        Its bench, as compared with Zemax (field 0's pupil and wavelength are used, with the
        design's largest field, as Zemax uses its primary wavelength and largest field).
    limit_mm : float
        The difference beyond which a sign slip is looked for (the match limit of the rows).
    system : str
        The folder of Zemax's run: ``as_exported`` here, ``own_fields`` or another for a design
        made in Zemax (``from_zemax/same_quantities.py``, evaluation #225).
    asked : bool
        Compare whatever ``design.json`` says (a design made in Zemax is always compared).

    Returns
    -------
    dict or None
        ``not_run`` if Zemax has not been run on the file; ``declined`` with RayCrafter's reason if
        it gives none; else ``source``, ``surfaces`` (each with both programs' S1 to S5 in mm,
        paired where they can be), ``paired``, ``totals``, the worst differences, the sign
        mapping and ``opposite_signs``.
    """
    if not (asked or asks_for_seidel(design_dir)):
        return None
    result: dict[str, Any] = {"signs": RAYCRAFTER_TO_ZEMAX_SIGN}
    seidel = bench.seidel(0)
    if seidel.unavailable_reason:
        result["declined"] = seidel.unavailable_reason
    found = zemax_rows(design_dir, system)
    if found is None:
        result["not_run"] = "Zemax has not been run on this design"
        return result
    if "declined" in result:
        return result
    rows, result["source"] = found
    signs = np.array([RAYCRAFTER_TO_ZEMAX_SIGN[term] for term in TERMS])
    ours = [
        (label, signs * np.asarray(terms[:5], dtype=float))
        for label, terms in zip(seidel.surface_labels, seidel.terms)
        if np.any(np.abs(terms[:5]) > ZERO_MM)
    ]
    theirs = [
        row
        for row in rows
        if row["label"] not in ("IMA", "TOT")
        and np.any(np.abs(terms_mm(row)) > terms_mm(row, "{}_rounding_mm"))
    ]
    total = next(row for row in rows if row["label"] == "TOT")
    result["raycrafter_wavelength_nm"] = seidel.wavelength_nm
    result["paired"] = len(ours) == len(theirs)
    result["surfaces"] = []
    result["opposite_signs"] = []
    worst = []
    if result["paired"]:
        for (label, mine), row in zip(ours, theirs):
            zemaxs = terms_mm(row)
            worst.append(float(np.max(np.abs(mine - zemaxs))))
            result["opposite_signs"] += opposite_signs(label, mine, zemaxs, limit_mm)
            result["surfaces"].append(
                {
                    "raycrafter_label": label,
                    "zemax_surface": row["label"],
                    "zemax_comment": row.get("comment", ""),
                    "raycrafter_mm": mine.tolist(),
                    "zemax_mm": zemaxs.tolist(),
                    "zemax_rounding_mm": terms_mm(row, "{}_rounding_mm").tolist(),
                }
            )
    else:
        result["pairing"] = (
            f"RayCrafter has {len(ours)} surfaces with a Seidel term, Zemax {len(theirs)}: "
            "only the sums are compared"
        )
    sums = signs * np.asarray(np.sum(seidel.terms, axis=0)[:5], dtype=float)
    zemax_sums = terms_mm(total)
    result["totals"] = {
        "raycrafter_mm": sums.tolist(),
        "zemax_mm": zemax_sums.tolist(),
        "zemax_rounding_mm": terms_mm(total, "{}_rounding_mm").tolist(),
    }
    result["opposite_signs"] += opposite_signs("the sums", sums, zemax_sums, limit_mm)
    result["worst_surface_difference_mm"] = max(worst) if worst else None
    result["worst_total_difference_mm"] = float(np.max(np.abs(sums - zemax_sums)))
    return result
