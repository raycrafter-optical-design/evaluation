"""The quantities of a design made in Zemax that only one tool was scored on, worked out for the
other (evaluation #225, WP5).

Optiland's comparison (``compare_optiland``) and RayCrafter's (``compare_raycrafter``) grew apart:
each scored some quantities the other did not, so one wavefront bug failed more rows in the tool
that was asked more questions. Here each tool is asked the other's questions, of the same Zemax
run, where it can answer them:

* **RayCrafter**, every system with fields it is compared on: its Zernike terms Z2 to Z21
  (``Bench.zernike``) against each field's ``zernike_standard.txt``; its Seidel sums S1 to S5
  (``Bench.seidel``) against ``seidel.txt``; the index of each glass of the system it traces
  against Zemax's; its phase at every ray Zemax traced against that ray's OPD
  (``opd_probe.phase_waves``); and the RMS spot of its rays at Zemax's pupil points against
  Zemax's own rays' (every ray counted alike, as Optiland's "RMS spot of the same rays").
* **Optiland**, every system with fields: its chief ray's height at the image against Zemax's
  (``fields.csv``), its tangential ray fan at Zemax's pupil points against Zemax's
  (``ray_fan_curves.csv``), and its RMS spot against focus at Zemax's offsets
  (``rms_spot_vs_focus_curves.csv``) at the fields where Zemax stops no ray, as RayCrafter's are.

Nothing is reimplemented: each tool's numbers are its own, called as ``compare_optiland`` and
``compare_raycrafter`` call it. The results go into each system of the tool's own
``zemax_comparison.json`` under ``SAME_QUANTITIES``, so that ``retired.load_results`` sees them
like any other number; ``pages/same_quantity_rows.py`` makes the rows.

Usage::

    uv run python -m evaluation_tools.from_zemax.same_quantities designs/from_zemax/<name>

which adds them to both stored comparisons without running the rest again. Both
``compare_optiland.main`` and ``compare_raycrafter.main`` call it too, so a full run keeps them.
"""

from __future__ import annotations

import json
import sys
import tempfile
import warnings
from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.differences import worst_absolute
from evaluation_tools.from_zemax import zemax_reference as zemax

SAME_QUANTITIES = "same_quantities"
COMPARISON = "zemax_comparison.json"
ZERNIKE_TERMS = 21  # RayCrafter's Z1 to Z21; Z1 (piston) is listed, not scored
FOCUS_CURVES = "rms_spot_vs_focus_curves.csv"
FIELD_SYSTEMS = ("field_sweep", "field_sweep_flat_image", "own_fields")
# Zemax's run of the same file with only "Afocal Image Space" ticked, and where RayCrafter's
# Zernike terms against it go: a plane reference in both programs (evaluation #5).
AFOCAL_SYSTEM = "own_fields_afocal"
ZERNIKE_AFOCAL = "zernike_afocal"


# ---------------------------------------------------------------------------- RayCrafter ---
def raycrafter_zernike(bench: Any, index: int, path: Path, field: str) -> dict[str, Any]:
    """One field's Zernike terms beside Zemax's (as ``zernike_comparison.compare_zernike``)."""
    entry: dict[str, Any] = {
        "field": field,
        "source": f"{path.parent.parent.name}/{path.parent.name}/{path.name}",
        "zemax_waves": zemax.zernike_coefficients(path)[:ZERNIKE_TERMS].tolist(),
    }
    ours = bench.zernike(index)
    if ours.unavailable_reason:
        return entry | {"declined": ours.unavailable_reason}
    mine = np.asarray(ours.coefficients_waves, dtype=float)
    differences = np.abs(mine - np.asarray(entry["zemax_waves"], dtype=float))[1:]
    return entry | {
        "collimated": bool(ours.collimated),  # its wavefront is then measured from a plane
        "raycrafter_waves": mine.tolist(),
        "worst_difference_waves": float(differences.max()),
        "worst_term": int(np.argmax(differences)) + 2,
    }


def raycrafter_rays(
    bench: Any, index: int, traced: dict[str, np.ndarray], spot: Any, description: dict
) -> dict[str, Any]:
    """RayCrafter's phase and spot at Zemax's own rays of one field.

    The phase of each ray that gets through in both programs is set against minus Zemax's OPD
    (both about the chief ray, in waves; ``opd_probe``), the worst ray as Optiland's "OPD of
    every ray" is scored. The RMS spot is of RayCrafter's rays at Zemax's pupil points
    (``bench.spots`` with Zemax's rings) and of Zemax's rays that get through, about each
    centroid, every ray counted alike.
    """
    from evaluation_tools.from_raycrafter.blocked_rays import through
    from evaluation_tools.from_raycrafter.image_rays import drawn_rays
    from evaluation_tools.from_raycrafter.opd_probe import _key, phase_waves
    from evaluation_tools.from_zemax.raycrafter_rays_focus import zemax_rays_at_image

    entry: dict[str, Any] = {}
    gets_through = (traced["vignetteCode"] == 0) & np.isfinite(traced["opd"])
    if gets_through.any():
        ours = phase_waves(bench, index, traced["px"], traced["py"])
        keys = _key(traced["px"][gets_through], traced["py"][gets_through])
        pairs = [
            (ours[key], opd) for key, opd in zip(keys, traced["opd"][gets_through]) if key in ours
        ]
        entry["zemax_opd_rms_waves"] = float(np.sqrt(np.mean(traced["opd"][gets_through] ** 2)))
        entry["opd_rays_compared"] = len(pairs)
        entry["opd_rays_zemax"] = int(gets_through.sum())
        if pairs:
            mine, theirs = np.array(pairs).T
            entry["opd_worst_difference_waves"] = float(np.max(np.abs(mine + theirs)))
            entry["opd_rms_difference_waves"] = float(np.sqrt(np.mean((mine + theirs) ** 2)))
    if spot is not None:
        ours_xy = drawn_rays(spot)[:, :2]
        theirs_xy = zemax_rays_at_image(traced, description)[through(traced), :2]
        if len(ours_xy) and len(theirs_xy):
            entry["rms_spot_same_rays_raycrafter_mm"] = rms_about_centroid(ours_xy)
            entry["rms_spot_same_rays_zemax_mm"] = rms_about_centroid(theirs_xy)
            entry["rays_raycrafter"] = int(len(ours_xy))
            entry["rays_zemax"] = int(len(theirs_xy))
    return entry


def rms_about_centroid(points: np.ndarray) -> float:
    """RMS distance (mm) of ``(n, 2)`` points from their centroid, every point counted alike."""
    centred = points - points.mean(axis=0)
    return float(np.sqrt(np.mean(np.sum(centred**2, axis=1))))


def raycrafter_glasses(bench: Any, description: dict) -> dict[str, Any]:
    """The index after each glass surface of the system RayCrafter traces, against Zemax's.

    RayCrafter's system keeps only the surfaces that bend light, so the glasses are paired in
    order: Zemax's surfaces with a glass after them, RayCrafter's with a medium other than air
    after them. Unpaired (a different count) is said, not guessed.
    """
    from raycrafter.core.optic_builder import build_optic

    wavelength_um = next(w["wavelength"] for w in description["wavelengths_um"] if w["primary"])
    theirs = [
        surface
        for surface in zemax.traced_surfaces(description)
        if surface["material"] not in ("", "MIRROR", None)
    ]
    surfaces = build_optic(bench.state()).surfaces.surfaces[:-1]  # not the image
    indices = [float(np.ravel(each.material_post.n(wavelength_um))[0]) for each in surfaces]
    ours = [value for value in indices[1:] if abs(abs(value) - 1.0) > 1e-9]  # not the object
    if len(ours) != len(theirs):
        return {
            "paired": False,
            "pairing": f"RayCrafter's system has {len(ours)} glasses, Zemax's {len(theirs)}",
        }
    return {
        "paired": True,
        "glasses": [
            {"glass": their["material"], "zemax": their["index"], "raycrafter": mine}
            for mine, their in zip(ours, theirs)
        ],
    }


def raycrafter_system(design_dir: Path, system: str) -> dict[str, Any]:
    """Every quantity RayCrafter is asked here, on one system with fields."""
    from evaluation_tools.from_raycrafter.seidel_comparison import compare_seidel
    from evaluation_tools.from_zemax import compare_raycrafter as raycrafter

    bench, _ = raycrafter.open_bench(design_dir, system)
    folder = zemax.reference_folder(design_dir) / system
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    run = json.loads((zemax.reference_folder(design_dir) / "run.json").read_text(encoding="utf-8"))
    numbers = zemax.read_table(folder / "fields.csv")
    unit = zemax.field_unit(numbers)
    fields, angles = raycrafter.beam_angles_deg(folder)
    wavelengths_um = [w["wavelength"] for w in description["wavelengths_um"]]
    primary_nm = 1000 * wavelengths_um[run["settings"]["sampling"].get("wavelength", 1) - 1]
    within_deg = 1e-6 if unit == "deg" else 0.1
    indices = [raycrafter.field_index(bench, angle, primary_nm, within_deg) for angle in angles]
    rings = run["settings"]["sampling"].get("ray_rings")
    spots = bench.spots(rings=rings) if rings else []
    rays = zemax.rays_by(folder / "rays_at_image.csv", "field")

    result: dict[str, Any] = {"field_unit": unit, "fields": [], "zernike": []}
    for index, number, field in zip(indices, numbers, fields):
        details = zemax.field_folder(design_dir, system, float(field), unit)
        entry = {f"field_{unit}": float(field)}
        entry |= raycrafter_rays(
            bench, index, rays[number["field"]], spots[index] if spots else None, description
        )
        result["fields"].append(entry)
        path = details / "zernike_standard.txt"
        if path.exists():
            zernike = raycrafter_zernike(bench, index, path, f"{float(field):g} {unit}")
            result["zernike"].append(zernike | {f"field_{unit}": float(field)})
            afocal = zemax.field_folder(design_dir, AFOCAL_SYSTEM, float(field), unit) / path.name
            # RayCrafter took a plane and this run of Zemax's a sphere: like for like as well
            if system == "own_fields" and zernike.get("collimated") and afocal.exists():
                again = raycrafter_zernike(bench, index, afocal, zernike["field"])
                result.setdefault(ZERNIKE_AFOCAL, []).append(
                    again | {f"field_{unit}": float(field)}
                )
    if (folder / "seidel.txt").exists():
        result["seidel"] = compare_seidel(design_dir, bench, system=system, asked=True)
        # The field RayCrafter's sums are of, and Zemax's own warning that its table may be wrong
        result["seidel"]["raycrafter_full_field"] = bench.seidel(0).full_field
        result["seidel"]["zemax_warning"] = zemax.seidel_warning(folder / "seidel.txt")
    result["glasses"] = raycrafter_glasses(bench, description)
    return result


def raycrafter_results(design_dir: Path, comparison: dict) -> dict[str, dict]:
    """``{system: results}`` for each system with fields in RayCrafter's stored comparison."""
    from evaluation_tools.from_zemax import compare_raycrafter as raycrafter

    systems = [raycrafter.system_of(design_dir), raycrafter.curved_system_of(design_dir)]
    return {
        system: raycrafter_system(design_dir, system)
        for system in systems
        if system and system in comparison and "fields" in comparison[system]
    }


# ------------------------------------------------------------------------------ Optiland ---
def optiland_fan(op: Any, hy: float, details: Path) -> dict[str, Any] | None:
    """Optiland's tangential ray fan at Zemax's pupil points against Zemax's (mm): the worst
    difference where both have a ray, and how many points only one has."""
    from evaluation_tools.from_zemax.compare_optiland_wavefront import trace
    from evaluation_tools.from_zemax.optiland_output import local_xy, to_np

    path = details / "ray_fan_curves.csv"
    if not path.exists():
        return None
    fans = zemax.curves(path)
    pupil, theirs_um = next(curve for name, curve in fans.items() if name.startswith("Tangential"))
    pupil = np.asarray(pupil, dtype=float)
    trace(op, hy, np.zeros(1), np.zeros(1))
    chief = local_xy(op, len(op.surfaces) - 1)[1][0]
    trace(op, hy, np.zeros_like(pupil), pupil)
    y = local_xy(op, len(op.surfaces) - 1)[1]
    blocked = to_np(op.surfaces[-1].intensity).ravel() <= 0
    ours_mm = np.where(blocked, np.nan, y - chief)
    theirs_mm = np.asarray(theirs_um, dtype=float) / 1000
    both = np.isfinite(ours_mm) & np.isfinite(theirs_mm)
    return {
        # None where no point has a ray in both: left out, as RayCrafter's fields with no ray
        "worst_difference_mm": worst_absolute(ours_mm[both], theirs_mm[both])
        if both.any()
        else None,
        "points": int(len(pupil)),
        "compared": int(both.sum()),
        "blocked_optiland_only": int(np.sum(blocked & np.isfinite(theirs_mm))),
    }


def optiland_focus(op: Any, hy: float, curves: dict, name: str) -> dict[str, Any] | None:
    """Optiland's RMS spot against focus at Zemax's offsets (``compare_optiland.compare_focus``,
    for a curve of the system's ``rms_spot_vs_focus_curves.csv``)."""
    from evaluation_tools.from_zemax.compare_optiland import spot_through_focus

    if name not in curves:
        return None
    focus, theirs_um = curves[name]
    ours_mm = spot_through_focus(op, hy, np.asarray(focus, dtype=float))
    return {
        "offset_mm": np.asarray(focus, dtype=float).tolist(),
        "zemax_mm": (np.asarray(theirs_um, dtype=float) / 1000).tolist(),
        "optiland_mm": np.asarray(ours_mm, dtype=float).tolist(),
    }


def optiland_system(design_dir: Path, system: str, source: Path, work: Path) -> dict[str, Any]:
    """Every quantity Optiland is asked here, on one system with fields, loaded as
    ``compare_optiland.compare_fields`` loads it."""
    from evaluation_tools.from_zemax.compare_optiland_wavefront import trace
    from evaluation_tools.from_zemax.compare_raycrafter import zemax_blocks_chief_ray
    from evaluation_tools.from_zemax.load_system import load
    from evaluation_tools.from_zemax.optiland_fields import give_fields_set_for_zemax
    from evaluation_tools.from_zemax.optiland_output import local_xy, to_np

    folder = zemax.reference_folder(design_dir) / system
    changed = folder / "system.zmx"
    op = load(changed if changed.exists() else source, work, suffix=f"_{system}")
    run = json.loads((zemax.reference_folder(design_dir) / "run.json").read_text(encoding="utf-8"))
    if not changed.exists():
        give_fields_set_for_zemax(op, run["settings"])
    numbers = zemax.read_table(folder / "fields.csv")
    unit = zemax.field_unit(numbers)
    rays = zemax.rays_by(folder / "rays_at_image.csv", "field")
    largest = float(np.max(np.abs(zemax.field_values(numbers)))) or 1.0
    curves = zemax.curves(folder / FOCUS_CURVES) if (folder / FOCUS_CURVES).exists() else {}
    result: dict[str, Any] = {"field_unit": unit, "fields": []}
    for number, field in zip(numbers, zemax.field_values(numbers)):
        field, hy = float(field), float(field) / largest
        traced = rays[number["field"]]
        entry: dict[str, Any] = {f"field_{unit}": field}
        trace(op, hy, np.zeros(1), np.zeros(1))
        x, y = local_xy(op, len(op.surfaces) - 1)
        chief_blocked = bool(to_np(op.surfaces[-1].intensity).ravel()[0] <= 0)
        entry["chief_ray"] = {
            "zemax_mm": abs(float(number["chief_y_mm"])),
            "optiland_mm": abs(float(y[0])),
            "optiland_blocked": chief_blocked,
            "zemax_blocked": zemax_blocks_chief_ray(traced),
        }
        details = zemax.field_folder(design_dir, system, field, unit)
        fan = optiland_fan(op, hy, details)
        if fan:
            entry["ray_fan"] = fan
        # Zemax's operand counts the rays its apertures stop too: those fields are left out, as
        # they are of RayCrafter's curve (``compare_raycrafter.compare_fields``)
        if not (traced["vignetteCode"] != 0).any():
            focus = optiland_focus(op, hy, curves, f"Field  {int(number['field'])}")
            if focus:
                entry["through_focus"] = focus
        result["fields"].append(entry)
    return result


def optiland_results(design_dir: Path, comparison: dict) -> dict[str, dict]:
    """``{system: results}`` for each system with fields in Optiland's stored comparison; none
    where Optiland refuses the file."""
    from evaluation_tools.from_zemax import optiland_output

    if comparison.get("import_refused"):
        return {}
    optiland_output.configure(design_dir)
    systems = [s for s in FIELD_SYSTEMS if s in comparison and "fields" in comparison[s]]
    with tempfile.TemporaryDirectory() as temporary:
        return {
            system: optiland_system(design_dir, system, optiland_output.ZMX_SOURCE, Path(temporary))
            for system in systems
        }


# ---------------------------------------------------------------------------------- both ---
def add_to(path: Path, found: dict[str, dict]) -> None:
    """Put ``found`` into each system of a stored comparison, under ``SAME_QUANTITIES``."""
    comparison = json.loads(path.read_text(encoding="utf-8"))
    for system, results in found.items():
        comparison[system][SAME_QUANTITIES] = results
    path.write_text(json.dumps(comparison, indent=1) + "\n", encoding="utf-8")
    print("wrote", path)


def add_optiland(design_dir: Path, comparison: dict) -> None:
    """Add Optiland's answers to ``comparison`` (its results, before they are written)."""
    for system, results in optiland_results(design_dir, comparison).items():
        comparison[system][SAME_QUANTITIES] = results


def add_raycrafter(design_dir: Path, comparison: dict) -> None:
    """Add RayCrafter's answers to ``comparison`` (its results, before they are written)."""
    for system, results in raycrafter_results(design_dir, comparison).items():
        comparison[system][SAME_QUANTITIES] = results


def main(design_dir: Path) -> None:
    """Add both tools' answers to the design's stored comparisons."""
    warnings.filterwarnings("ignore")
    for tool, work_out in (
        ("optiland_analysis", optiland_results),
        ("raycrafter_analysis", raycrafter_results),
    ):
        path = design_dir / tool / COMPARISON
        if path.exists():
            add_to(path, work_out(design_dir, json.loads(path.read_text(encoding="utf-8"))))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
