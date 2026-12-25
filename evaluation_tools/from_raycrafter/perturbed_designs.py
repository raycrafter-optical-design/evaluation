"""A cylinder design with one lens out of place, traced by Zemax and by RayCrafter (raycrafter
#402): does RayCrafter's tolerance analysis move, tilt and turn a lens as Zemax would?

RayCrafter's tolerance analysis builds each trial design with errors (``perturbation.misalign``):
a lens moved across the axis (decentre), turned about x or y through the middle of its thickness
(tilt), and turned about its own axis after the way it is placed (turn: a cylinder whose axis is
set a little off 0 or 90 degrees). Every number the analysis gives comes from those builds, so
they are what is checked: each file of ``PERTURBATIONS`` is the design's own export with
coordinate breaks put round one lens, written here as text from Zemax's documented conventions,
not by RayCrafter. Zemax then traces each file's rays to the image and finds the best focus by
the RMS wavefront (``zemax_perturbed.py``), and ``compare`` sets beside them RayCrafter's rays,
launched at the same pupil points through the design with the same errors, and RayCrafter's
autofocus on the wavefront.

The coordinate breaks (``with_lens_moved``) are those of Zemax's manual for turning a group
about a point: a decentre and a move to the middle of the lens, the tilts (order 0: about x, then
the new y, then the new z, right-handed, as ``coordbrk_tilt_order`` found Zemax to turn), a move
back to its front vertex; after the lens, back to its middle, the tilts undone (order 1, the
values negated) and the decentre undone, then on to the next surface. A lens placed turned by 90
degrees is written already turned (its toroid's power in x), so its turn error is the break's
turn about z alone.

Run (after a Zemax run with ``--only perturbed``)::

    uv run python -m evaluation_tools.from_raycrafter.perturbed_designs
"""

from __future__ import annotations

import csv
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax.zemax_text import join_surfaces, split_surfaces

DESIGN = "cylinder_crossed_pair"
DESIGN_DIR = REPO_ROOT / "designs" / "from_raycrafter" / DESIGN
FOLDER = "perturbed"  # beside the design's own file, and the Zemax output's folder
OUTPUT = f"Zemax_reference_output/{FOLDER}"
# The lenses: RayCrafter's element index, and the first and last of its surfaces in the file
LENSES = {0: (2, 3), 1: (4, 5)}

# Within these a ray at the image, and the best focus, count as the same (mm). Both programs
# trace the same surfaces to about 1e-9 mm; a coordinate break put in the wrong place or turned
# the wrong way moves the rays by 1e-3 mm or more at these errors.
RAY_TOLERANCE_MM = 1e-5
# Both programs sum the same rays with the same weights (Gaussian quadrature, raycrafter #275):
# within this share of Zemax's RMS wavefront, or 1e-3 waves where that is larger.
WAVEFRONT_SHARE = 1e-3
WAVEFRONT_FLOOR_WAVES = 1e-3
# Zemax's Quick Focus stops when its merit changes little, so its focus is found to about a
# micrometre or two; RayCrafter's lowest point of the wavefront parabola is exact. The turns move
# the focus by 0.2 mm, so this still tells them apart 40 times over.
FOCUS_TOLERANCE_MM = 5e-3


@dataclass(frozen=True)
class Perturbation:
    """One file: which lens (RayCrafter's element index) and its errors, as
    ``raycrafter.core.perturbation.ElementErrors`` names them."""

    name: str
    element: int
    errors: dict[str, float]


UNPERTURBED = Perturbation("unperturbed", 0, {})  # the design's own file, for the reference
PERTURBATIONS = (
    UNPERTURBED,
    Perturbation("lens1_decentre_y", 0, {"decentre_y_mm": 0.2}),
    Perturbation("lens2_decentre_x", 1, {"decentre_x_mm": 0.2}),
    Perturbation("lens1_tilt_x", 0, {"tilt_x_deg": 1.0}),
    Perturbation("lens2_tilt_y", 1, {"tilt_y_deg": 1.0}),
    Perturbation("lens1_turn", 0, {"turn_deg": 3.0}),
    Perturbation("lens2_turn", 1, {"turn_deg": 3.0}),
    Perturbation(
        "lens2_all",
        1,
        {"decentre_x_mm": 0.2, "decentre_y_mm": -0.1, "tilt_x_deg": 1.0, "turn_deg": -3.0},
    ),
)


def _parameter(block: str, name: str) -> float:
    for line in block.splitlines():
        words = line.split()
        if words[:1] == [name]:
            return float(words[1])
    raise ValueError(f"no {name} in the surface")


def _with_thickness(block: str, thickness_mm: float) -> str:
    lines = block.splitlines(keepends=True)
    for number, line in enumerate(lines):
        if line.split()[:1] == ["DISZ"]:
            lines[number] = f"  DISZ {thickness_mm!r}\n"
            return "".join(lines)
    raise ValueError("no DISZ in the surface")


def coordinate_break(
    comment: str,
    thickness_mm: float,
    decentre_mm: tuple[float, float] = (0.0, 0.0),
    tilts_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    order: int = 0,
) -> str:
    """A ``COORDBRK`` surface: decentre x, y (PARM 1, 2), tilts about x, y, z (PARM 3 to 5),
    order (PARM 6: 0 decentres then tilts, 1 tilts in the reverse order then decentres)."""
    values = [*decentre_mm, *tilts_deg, float(order)]
    parameters = "".join(f"  PARM {n} {value!r}\n" for n, value in enumerate(values, start=1))
    return (
        f"SURF 0\n  COMM {comment}\n  TYPE COORDBRK\n{parameters}"
        f'  DISZ {thickness_mm!r}\n  DIAM 0 0 0 0 1 ""\n'
    )


def with_lens_moved(text: str, first: int, last: int, errors: dict[str, float]) -> str:
    """The file's text with surfaces ``first`` to ``last`` (one lens) decentred, tilted about
    the middle of its thickness and turned about its axis (module docstring)."""
    unknown = set(errors) - {
        "decentre_x_mm",
        "decentre_y_mm",
        "tilt_x_deg",
        "tilt_y_deg",
        "turn_deg",
    }
    if unknown:
        raise ValueError(f"not written as coordinate breaks: {sorted(unknown)}")
    decentre = (errors.get("decentre_x_mm", 0.0), errors.get("decentre_y_mm", 0.0))
    tilts = (
        errors.get("tilt_x_deg", 0.0),
        errors.get("tilt_y_deg", 0.0),
        errors.get("turn_deg", 0.0),
    )
    if tilts[0] and tilts[1]:
        # Zemax turns about x then the new y; RayCrafter about y then x (``rotation_xy``)
        raise ValueError("a tilt about both x and y is turned in a different order")
    header, blocks, tail = split_surfaces(text)
    blocks, stop = _stop_kept_in_place(header, blocks, first, last)
    thickness = sum(_parameter(blocks[number], "DISZ") for number in range(first, last))
    gap = _parameter(blocks[last], "DISZ")
    half = 0.5 * thickness
    undone = tuple(-tilt for tilt in tilts)
    moved = [
        *blocks[:first],
        *stop,
        coordinate_break("decentre, to the lens's middle", half, decentre),
        coordinate_break("tilt and turn, back to its front", -half, tilts_deg=tilts),
        *blocks[first:last],
        _with_thickness(blocks[last], -half),
        coordinate_break("tilt and turn undone", 0.0, tilts_deg=undone, order=1),
        coordinate_break(
            "decentre undone, on to the next", half + gap, (-decentre[0], -decentre[1])
        ),
        *blocks[last + 1 :],
    ]
    return join_surfaces(header, moved, tail)


STOP_LINE = re.compile(r"(?m)^\s+STOP\s*\n")


def _stop_kept_in_place(
    header: str, blocks: list[str], first: int, last: int
) -> tuple[list[str], list[str]]:
    """The blocks with the stop taken off the lens to be moved, if it is on one of its
    surfaces, and the surface to put in front of the lens's breaks that holds it: a plane where
    the lens's front was. RayCrafter's light is set by its source, so it does not move with the
    lens (raycrafter #257: the stop on AC254's front face would carry a 40 mm beam with it).
    Only for a file whose aperture is the entrance pupil's diameter, which a plane stop keeps."""
    held = [number for number in range(first, last + 1) if STOP_LINE.search(blocks[number])]
    if not held:
        return blocks, []
    if not re.search(r"(?m)^ENPD ", header):
        raise ValueError("the stop is on the lens, and the aperture is not an entrance pupil")
    if held[0] != first:
        raise ValueError("the stop is on a surface inside the lens")
    blocks = list(blocks)
    blocks[first] = STOP_LINE.sub("", blocks[first], count=1)
    plane = "SURF 0\n  COMM the stop, kept in place\n  TYPE STANDARD\n  STOP\n  CURV 0.0\n"
    return blocks, [plane + "  DISZ 0.0\n"]


# The errors ``with_lens_moved`` writes as coordinate breaks round the whole lens, and those
# ``with_errors`` writes by changing the lens's own surfaces (raycrafter #257).
MISALIGNMENTS = ("decentre_x_mm", "decentre_y_mm", "tilt_x_deg", "tilt_y_deg", "turn_deg")
LENS_CHANGES = (
    "gap_mm",
    "centre_thickness_mm",
    "focal_length_percent",
    "wedge_x_deg",
    "wedge_y_deg",
)


def _with_curvature_scaled(block: str, scale: float) -> str:
    """The surface with its curvature divided by ``scale`` (its radius times ``scale``); a flat
    one stays flat. Only the first number of the ``CURV`` line changes."""
    lines = block.splitlines(keepends=True)
    for number, line in enumerate(lines):
        words = line.split()
        if words[:1] == ["CURV"]:
            curvature = float(words[1]) / scale
            rest = " ".join(words[2:])
            lines[number] = f"  CURV {curvature!r}{' ' + rest if rest else ''}\n"
            return "".join(lines)
    raise ValueError("no CURV in the surface")


def _has_glass(block: str) -> bool:
    return any(line.split()[:1] == ["GLAS"] for line in block.splitlines())


def with_errors(text: str, first: int, last: int, errors: dict[str, float]) -> str:
    """The file's text with surfaces ``first`` to ``last`` (one lens, in the order the light
    meets them) given the build errors of ``raycrafter.core.perturbation``:

    - ``gap_mm``: the air behind the lens (the last surface's thickness) longer by it;
    - ``centre_thickness_mm``: the first glass (the first surface's thickness) thicker by it;
    - ``focal_length_percent``: every radius of the lens times (1 + it / 100), so each
      curvature divided by that (conics and aspheric terms kept, as RayCrafter keeps them);
    - ``wedge_x_deg``, ``wedge_y_deg``: the back surface turned about its own vertex, by a
      coordinate break in front of it (inside the glass, whose medium a break keeps) and one
      after it that turns back, which carries the gap behind;
    - decentres, tilts and the turn: ``with_lens_moved``.

    A thicker lens or gap moves everything behind it, the image included, as RayCrafter's
    ``perturbed`` does. A wedge is not written together with a misalignment (the breaks would
    have to nest), nor about both x and y (Zemax turns about x then the new y; RayCrafter's
    ``rotation_xy`` about y then x).
    """
    unknown = set(errors) - set(MISALIGNMENTS) - set(LENS_CHANGES)
    if unknown:
        raise ValueError(f"not written: {sorted(unknown)}")
    wedge = (errors.get("wedge_x_deg", 0.0), errors.get("wedge_y_deg", 0.0))
    moved = {name: value for name, value in errors.items() if name in MISALIGNMENTS and value}
    if any(wedge) and moved:
        raise ValueError("a wedge is not written together with a misalignment")
    if all(wedge):
        raise ValueError("a wedge about both x and y is turned in a different order")
    header, blocks, tail = split_surfaces(text)
    if not _has_glass(blocks[first]) or _has_glass(blocks[last]):
        raise ValueError(f"surfaces {first} to {last} are not one lens in air")
    if any(wedge) and STOP_LINE.search(blocks[last]):
        raise ValueError("the stop is on the surface the wedge turns")
    blocks = list(blocks)
    if errors.get("gap_mm"):
        gap_mm = _parameter(blocks[last], "DISZ") + errors["gap_mm"]
        blocks[last] = _with_thickness(blocks[last], gap_mm)
    if errors.get("centre_thickness_mm"):
        glass_mm = _parameter(blocks[first], "DISZ") + errors["centre_thickness_mm"]
        if glass_mm <= 0.0:
            raise ValueError("the centre-thickness error leaves no glass")
        blocks[first] = _with_thickness(blocks[first], glass_mm)
    if errors.get("focal_length_percent"):
        scale = 1.0 + errors["focal_length_percent"] / 100.0
        for number in range(first, last + 1):
            blocks[number] = _with_curvature_scaled(blocks[number], scale)
    if any(wedge):
        gap_mm = _parameter(blocks[last], "DISZ")
        blocks[last : last + 1] = [
            coordinate_break("wedge: the back surface turned", 0.0, tilts_deg=(*wedge, 0.0)),
            _with_thickness(blocks[last], 0.0),
            coordinate_break(
                "wedge undone, on to the next",
                gap_mm,
                tilts_deg=(-wedge[0], -wedge[1], 0.0),
                order=1,
            ),
        ]
    text = join_surfaces(header, blocks, tail)
    return with_lens_moved(text, first, last, moved) if moved else text


def relative_path(perturbation: Perturbation) -> str:
    """The file's path in the design's folder: the design's own file for ``UNPERTURBED``."""
    if perturbation is UNPERTURBED:
        return f"{DESIGN}.zmx"
    return f"{FOLDER}/{perturbation.name}.zmx"


def write_files(design_dir: Path = DESIGN_DIR) -> list[str]:
    """Write ``perturbed/<name>.zmx`` for each of ``PERTURBATIONS`` but ``UNPERTURBED``; return
    the paths of them all relative to the design's folder (the ``files`` of the settings)."""
    text = (design_dir / f"{DESIGN}.zmx").read_text(encoding="utf-8")
    (design_dir / FOLDER).mkdir(exist_ok=True)
    written = [relative_path(UNPERTURBED)]
    for perturbation in PERTURBATIONS[1:]:
        first, last = LENSES[perturbation.element]
        relative = relative_path(perturbation)
        moved = with_lens_moved(text, first, last, perturbation.errors)
        (design_dir / relative).write_text(moved, encoding="utf-8", newline="\n")
        written.append(relative)
    return written


def perturbed_state(perturbation: Perturbation, design_dir: Path = DESIGN_DIR):
    """RayCrafter's design with the perturbation's errors, as its tolerance analysis builds it."""
    from raycrafter import Bench
    from raycrafter.core.perturbation import ElementErrors, perturbed

    bench = Bench(empty=True)
    bench.load_project(design_dir / f"{DESIGN}.raycrafter")
    errors = {perturbation.element: ElementErrors(**perturbation.errors)}
    return perturbed(bench.state(), errors)


def raycrafter_rays(state, field_index: int, px: np.ndarray, py: np.ndarray) -> np.ndarray:
    """RayCrafter's rays at the image (x, y in mm, one row each) launched at Zemax's normalised
    pupil points of one field; NaN for a ray that does not get through."""
    from raycrafter.core.analysis import transmitted
    from raycrafter.core.evaluation_plane import evaluated_state
    from raycrafter.core.optic_builder import build_optic
    from raycrafter.core.ray_launch import launch_rays, trace_rays

    evaluated = evaluated_state(state)
    optic = build_optic(evaluated)
    rays = trace_rays(optic, launch_rays(evaluated, evaluated.fields[field_index], optic, px, py))
    position = np.column_stack([np.asarray(rays.x, dtype=float), np.asarray(rays.y, dtype=float)])
    position[~np.asarray(transmitted(rays), dtype=bool)] = np.nan
    return position


def raycrafter_rms_wavefront_waves(state, field_index: int) -> float:
    """RayCrafter's RMS wavefront error (waves) of one field, as its tolerance analysis
    measures each build: over the quadrature points of the pupil."""
    from raycrafter.core.evaluation_plane import evaluated_state
    from raycrafter.core.tolerancing import STREHL_PUPIL_SAMPLES
    from raycrafter.core.wavefront import trace_wavefronts

    evaluated = evaluated_state(state)
    (wave,) = trace_wavefronts(
        evaluated, [evaluated.fields[field_index]], STREHL_PUPIL_SAMPLES, quadrature=True
    )
    return float(wave.rms_waves)


def raycrafter_focus_shift_mm(state) -> float:
    """How far RayCrafter's autofocus on the RMS wavefront moves the image plane (mm), the first
    field selected (as Zemax's Quick Focus is run with that field alone)."""
    from raycrafter.core.focusing import FOCUS_ON_WAVEFRONT, focus_z

    state.selected_field_index = 0
    return focus_z(state, FOCUS_ON_WAVEFRONT) - state.image_z


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def least_wavefront_shift_mm(scan: list[dict[str, str]]) -> float:
    """Where Zemax's RMS wavefront through focus (``wavefront_through_focus.csv`` rows of one
    file) is least, as a shift of the image from where it was (mm): the vertex of the parabola
    through the lowest point and its two neighbours. NaN if the lowest is at an end of the scan
    (the least lies outside it) or there are fewer than three points."""
    moved = np.array([float(row["moved_mm"]) for row in scan])
    rms = np.array([float(row["rms_wavefront_centroid_waves"]) for row in scan])
    order = np.argsort(moved)
    moved, rms = moved[order], rms[order]
    lowest = int(np.argmin(rms))
    if moved.size < 3 or lowest in (0, moved.size - 1):
        return float("nan")
    curve = np.polyfit(moved[lowest - 1 : lowest + 2], rms[lowest - 1 : lowest + 2], 2)
    return float(-curve[1] / (2.0 * curve[0]))


def compare(design_dir: Path = DESIGN_DIR) -> list[dict[str, Any]]:
    """For each file: the worst difference between Zemax's rays and RayCrafter's at the image,
    and the two best foci (``FOCUS_TOLERANCE_MM``, ``RAY_TOLERANCE_MM``)."""
    rays = _rows(design_dir / OUTPUT / "rays_at_image.csv")
    foci = {row["file"]: row for row in _rows(design_dir / OUTPUT / "quick_focus.csv")}
    # Zemax's RMS wavefront through focus, where it was asked for: where it is least is Zemax's
    # best focus by the wavefront. Quick Focus, a quick estimate, is kept beside it, not scored.
    scan_path = design_dir / OUTPUT / "wavefront_through_focus.csv"
    scans = _rows(scan_path) if scan_path.exists() else []
    numbers = _rows(design_dir / OUTPUT / "beam_numbers.csv")
    results = []
    for perturbation in PERTURBATIONS:
        relative = relative_path(perturbation)
        state = perturbed_state(perturbation, design_dir)
        wavefronts = []
        for row in numbers:
            if row["file"] != relative:
                continue
            zemax_waves = float(row["rms_wavefront_centroid_waves"])
            ours_waves = raycrafter_rms_wavefront_waves(state, int(row["field"]) - 1)
            limit = max(WAVEFRONT_FLOOR_WAVES, WAVEFRONT_SHARE * abs(zemax_waves))
            wavefronts.append(
                {
                    "field": int(row["field"]),
                    "zemax": zemax_waves,
                    "raycrafter": ours_waves,
                    "passes": abs(zemax_waves - ours_waves) <= limit,
                }
            )
        worst, stopped_differently, compared = 0.0, 0, 0
        for field_index in sorted({int(row["field"]) for row in rays if row["file"] == relative}):
            mine = [
                row for row in rays if row["file"] == relative and int(row["field"]) == field_index
            ]
            px = np.array([float(row["px"]) for row in mine])
            py = np.array([float(row["py"]) for row in mine])
            zemax = np.array([[float(row["X"]), float(row["Y"])] for row in mine])
            zemax_through = np.array(
                [int(row["ErrorCode"]) == 0 and int(row["vignetteCode"]) == 0 for row in mine]
            )
            ours = raycrafter_rays(state, field_index - 1, px, py)
            ours_through = np.isfinite(ours[:, 0])
            stopped_differently += int((zemax_through != ours_through).sum())
            both = zemax_through & ours_through
            compared += int(both.sum())
            if both.any():
                worst = max(worst, float(np.abs(zemax[both] - ours[both]).max()))
        focus = foci.get(relative, {})
        quick_focus_shift = (
            float(focus["thickness_after_mm"]) - float(focus["thickness_before_mm"])
            if focus
            else float("nan")
        )
        scan = [row for row in scans if row["file"] == relative]
        zemax_shift = least_wavefront_shift_mm(scan) if scan else quick_focus_shift
        ours_shift = raycrafter_focus_shift_mm(state)
        results.append(
            {
                "file": relative,
                "errors": perturbation.errors,
                "rays_compared": compared,
                "rays_stopped_differently": stopped_differently,
                "ray_worst_difference_mm": worst,
                "rms_wavefront_waves": wavefronts,
                "focus_shift_mm": {
                    "zemax": zemax_shift,
                    "raycrafter": ours_shift,
                    "zemax_by": "least RMS wavefront through focus" if scan else "Quick Focus",
                    "zemax_quick_focus": quick_focus_shift,
                },
                "passes": (
                    compared > 0
                    and bool(wavefronts)
                    and all(entry["passes"] for entry in wavefronts)
                    and stopped_differently == 0
                    and worst <= RAY_TOLERANCE_MM
                    and abs(zemax_shift - ours_shift) <= FOCUS_TOLERANCE_MM
                ),
            }
        )
    return results


def main() -> int:
    if "--write" in sys.argv:
        for relative in write_files():
            print("wrote", relative)
        return 0
    results = compare()
    print(json.dumps(results, indent=1))
    return 0 if all(result["passes"] for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
