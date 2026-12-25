"""RayCrafter's Seidel coefficients of designs with an ideal (paraxial) lens against Zemax's
Seidel Coefficients window (raycrafter #232, part 3).

For a design whose ``design.json`` has ``"compare_seidel_ideal": true``. Zemax's numbers are those
of the ``as_exported/seidel.txt`` every run writes (the ``seidel`` scan), read by
``from_zemax/zemax_seidel.parse_seidel_text``: S1 to S5 from its waves table (to about 1e-9 mm),
CL and CT from the mm table (to 5e-7 mm). Nothing is reimplemented: RayCrafter's numbers are
``Bench.seidel``'s (a RayCrafter that refuses an ideal lens gives a ``declined`` row).

**What is compared.** Zemax has a row for every surface of the file (flat dummies and the image
included, a Paraxial surface among them); RayCrafter has one for each lens surface and each ideal
lens, in the order of the light, and none for a flat surface with air on both sides (a stop at the
source plane, say). Zemax's rows of those surfaces are left out of the pairing if every term is
zero to its printing (evaluation #320); one with a term that is not stays in. The rest are paired
in order when Zemax has as many rows (before IMA and TOT) as RayCrafter has; otherwise only the
sums are compared.

- the real surfaces' rows, term by term (S1 to S5, CL, CT);
- the sums over the real surfaces alone (Zemax's own sums less its Paraxial rows);
- the sums as each program gives them, Paraxial rows in;
- the Paraxial rows themselves, which are reported, not scored: RayCrafter gives an ideal lens
  S1 to S5 of 0 (its colour in a medium apart), and OpticStudio's help lists a Paraxial surface
  among those its Seidel analysis does not describe adequately (earlier runs of this repository
  warn "unsupported type" and print zeros). What Zemax prints there is not RayCrafter's trace
  going wrong, but it is named on the page.

**The limit.** Each term must be within 1 % of the larger of the two values or 1e-6 mm,
whichever is more: ``difference_in_allowances`` is the worst difference in units of that allowance
(1 or less is a match). **Signs.** RayCrafter's terms are compared as they are (the identity).
A term that disagrees but agrees with its sign turned over is named a sign slip, never a pass.
In the earlier runs of this repository (refractor_achromat_12in_f4, the triplets, the SCTs,
virtual_stop_US08964096-2) RayCrafter's CL and CT had Zemax's opposite sign; RayCrafter uses
Zemax's since raycrafter 9f839931 (#232), so a colour sign slip means a RayCrafter older than that.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from raycrafter import Bench

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.seidel_comparison import zemax_rows
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.zemax_seidel import COLOUR_TERMS, TERMS

ALL_TERMS = TERMS + COLOUR_TERMS
RELATIVE_LIMIT = 0.01
ABSOLUTE_LIMIT_MM = 1e-6
# Below this (mm) a term counts as zero on RayCrafter's side.
ZERO_MM = 1e-12


def asks_for_ideal_seidel(design_dir: Path) -> bool:
    """Whether the design's ``design.json`` asks for the comparison."""
    path = design_dir / "design.json"
    return path.exists() and bool(load_json(path).get("compare_seidel_ideal"))


def terms_of(row: dict[str, Any]) -> np.ndarray:
    """S1 to S5, CL and CT of a row of Zemax's table (mm)."""
    return np.array([float(row[f"{term}_mm"]) for term in ALL_TERMS])


def allowance_mm(ours: np.ndarray, theirs: np.ndarray) -> np.ndarray:
    """What each term may differ by: 1 % of the larger value, or 1e-6 mm if that is more."""
    return np.maximum(RELATIVE_LIMIT * np.maximum(np.abs(ours), np.abs(theirs)), ABSOLUTE_LIMIT_MM)


def difference_in_allowances(ours: np.ndarray, theirs: np.ndarray) -> float:
    """The worst difference of any term, in units of its allowance (1 or less matches)."""
    return float(np.max(np.abs(ours - theirs) / allowance_mm(ours, theirs)))


def sign_slips(label: str, ours: np.ndarray, theirs: np.ndarray) -> list[str]:
    """The terms that differ by more than their allowance but agree within it with RayCrafter's
    sign turned over: a sign slip, not a different number."""
    allowed = allowance_mm(ours, theirs)
    return [
        f"{term} of {label}"
        for term, mine, zemaxs, limit in zip(ALL_TERMS, ours, theirs, allowed)
        if abs(mine - zemaxs) > limit and abs(mine + zemaxs) <= limit
    ]


def flat_surfaces_in_air(description: dict[str, Any]) -> set[str]:
    """The flat ``Standard`` surfaces with air on both sides, labelled as Zemax's Seidel table
    labels them (``STO`` or the surface's number). They bend no light, so they have no terms,
    and RayCrafter lists no row for them.

    Parameters
    ----------
    description : dict
        The run's ``system.json``.
    """

    def is_air(surface: dict[str, Any]) -> bool:
        return not surface["material"] and surface["index"] == 1.0

    surfaces = description.get("surfaces", [])
    return {
        "STO" if surface["is_stop"] else str(surface["surface"])
        for before, surface in zip(surfaces, surfaces[1:])
        if surface["type"] == "Standard"
        and surface["radius_mm"] is None
        and is_air(before)
        and is_air(surface)
    }


def is_zero_as_printed(row: dict[str, Any]) -> bool:
    """Whether every term of a row of Zemax's table is zero to the rounding it is printed with."""
    rounding = np.array([float(row[f"{term}_rounding_mm"]) for term in ALL_TERMS])
    return bool(np.all(np.abs(terms_of(row)) <= rounding))


def is_ideal(label: str | None) -> bool:
    """Whether a RayCrafter row is an ideal lens (``seidel.surface_labels``: ``Paraxial f=...``)."""
    return bool(label) and str(label).startswith("Paraxial")


def rows_total(entries: list[dict[str, Any]], key: str) -> np.ndarray:
    """The sum of the ``key`` terms of some rows (zeros for none)."""
    return (
        np.sum([entry[key] for entry in entries], axis=0) if entries else np.zeros(len(ALL_TERMS))
    )


def sums_entry(ours: np.ndarray, theirs: np.ndarray, what: str) -> dict[str, Any]:
    """The two programs' sums, their difference and its sign slips."""
    return {
        "raycrafter_mm": ours.tolist(),
        "zemax_mm": theirs.tolist(),
        "difference_in_allowances": difference_in_allowances(ours, theirs),
        "sign_slips": sign_slips(what, ours, theirs),
    }


def compare_seidel_ideal(design_dir: Path, bench: Bench) -> dict | None:
    """RayCrafter's Seidel coefficients against Zemax's, or None if the design does not ask.

    Parameters
    ----------
    design_dir : pathlib.Path
        A design made in RayCrafter.
    bench : raycrafter.Bench
        Its bench, as compared with Zemax.

    Returns
    -------
    dict or None
        ``not_run`` if Zemax has not been run on the file; ``declined`` with RayCrafter's reason
        if it gives none; else ``source``, ``warning`` (Zemax's own, if any), ``ideal_lens``
        (whether RayCrafter's rows have one), ``left_out`` (Zemax's flat surfaces in air), ``paired``,
        ``surfaces`` (the real rows, both programs' terms), ``paraxial`` (the ideal lenses' rows),
        and ``sums_real``, ``sums_all`` (each with both programs' sums, ``difference_in_allowances``
        and ``sign_slips``), ``worst_surface_in_allowances`` and ``sign_slips``.
    """
    if not asks_for_ideal_seidel(design_dir):
        return None
    result: dict[str, Any] = {}
    seidel = bench.seidel(0)
    if seidel.unavailable_reason:
        result["declined"] = seidel.unavailable_reason
    found = zemax_rows(design_dir)
    if found is None:
        result["not_run"] = "Zemax has not been run on this design"
        return result
    if "declined" in result:
        return result
    rows, result["source"] = found
    folder = zemax.reference_folder(design_dir)
    result["warning"] = zemax.seidel_warning(folder / "as_exported" / "seidel.txt")
    result["raycrafter_wavelength_nm"] = seidel.wavelength_nm
    ours = np.asarray(seidel.terms, dtype=float)
    labels = list(seidel.surface_labels)
    description = load_json(folder / "as_exported" / "system.json")
    flat = flat_surfaces_in_air(description)
    theirs_rows = [row for row in rows if row["label"] not in ("IMA", "TOT")]
    left_out = [r["label"] for r in theirs_rows if r["label"] in flat and is_zero_as_printed(r)]
    theirs_rows = [row for row in theirs_rows if row["label"] not in left_out]
    total = next(row for row in rows if row["label"] == "TOT")
    result["ideal_lens"] = any(is_ideal(label) for label in labels)
    result["left_out"] = left_out
    result["paired"] = len(theirs_rows) == len(labels)
    result["surfaces"], result["paraxial"], result["sign_slips"] = [], [], []
    worst = []
    zemax_all = terms_of(total)
    if result["paired"]:
        for label, mine, row in zip(labels, ours, theirs_rows):
            zemaxs = terms_of(row)
            entry = {
                "raycrafter_label": label,
                "zemax_surface": row["label"],
                "zemax_comment": row.get("comment", ""),
                "raycrafter_mm": mine.tolist(),
                "zemax_mm": zemaxs.tolist(),
            }
            if is_ideal(label):
                result["paraxial"].append(entry)
                continue
            result["surfaces"].append(entry)
            worst.append(difference_in_allowances(mine, zemaxs))
            result["sign_slips"] += sign_slips(label, mine, zemaxs)
        # The sums over the real surfaces: each program's, less its Paraxial rows.
        ours_real = ours.sum(axis=0) - rows_total(result["paraxial"], "raycrafter_mm")
        zemax_real = zemax_all - rows_total(result["paraxial"], "zemax_mm")
        result["sums_real"] = sums_entry(ours_real, zemax_real, "the sums of the real surfaces")
        result["worst_surface_in_allowances"] = max(worst) if worst else 0.0
    else:
        result["pairing"] = (
            f"RayCrafter has {len(labels)} rows, Zemax {len(theirs_rows)} surfaces before the "
            "image: only the sums are compared"
        )
    result["sums_all"] = sums_entry(ours.sum(axis=0), zemax_all, "the sums as printed")
    result["sign_slips"] += result["sums_all"]["sign_slips"]
    if result["paired"]:
        result["sign_slips"] += result["sums_real"]["sign_slips"]
    return result
