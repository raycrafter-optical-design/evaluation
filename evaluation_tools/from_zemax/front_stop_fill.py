"""What Zemax's real ray aiming fills on a front stop, for an object at a finite distance
(raycrafter #572).

The Zemax run of ``US02158507-1`` with its object at 300 mm showed that real aiming fills a curved
front stop, given by an entrance pupil diameter, to the height of the real on-axis marginal ray, at
every field. RayCrafter's ZMX import copies that for an entrance pupil diameter and an F/#, and,
since the run of these files, for an object-space NA; it leaves flat fronts alone. Three cases no
Zemax run had shown before, each a singlet (N-BK7, 10 mm thick, 550 nm, fields as object heights) with its front as the stop:

- ``front_stop_curved_object_na``: R 30 mm, object 40 mm away, object-space NA 0.3;
- ``front_stop_flat_finite_object``: a flat front, object 40 mm away, entrance pupil 10 mm;
- ``front_stop_curved_f_number``: R 30 mm, object 100 mm away, image-space F/# 2.

Each file has real aiming (``own_fields``); the ``finite_object`` step traces it again with aiming
off. What decides is how far the pupil's rim rays reach on the stop surface, below and above the
axis (``surfaces.csv``, surface 1, ``y_min_mm`` and ``y_max_mm``), at every field. The answers:

``REAL``
    The stop is filled to the real on-axis marginal ray's height, the same at every field.
``PARAXIAL``
    It is filled to the paraxial marginal ray's height, the same at every field.
``UNFILLED``
    The rays go to the pupil in the plane of the surface's vertex, as with aiming off: on a curved
    front the rim rays then land lopsided off the axis.
``WORKING`` (F/# only)
    As ``REAL``, but Zemax takes the F/# at the finite conjugate (paraxial working F/#) and so
    makes another, wider pupil.

On a flat front the first three are the same rays, which is what that run is to confirm.

The numbers are worked out here from the lens alone (a ray from an object point to a sphere), by
neither RayCrafter nor Zemax. No Zemax is needed::

    uv run python -m evaluation_tools.from_zemax.front_stop_fill            # the decision on each run
    uv run python -m evaluation_tools.from_zemax.front_stop_fill --write    # rewrite the .zmx files
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax.floating_stop_fill import read_rows

FROM_ZEMAX = REPO_ROOT / "designs" / "from_zemax"
STOP_SURFACE = 1
WAVELENGTH_UM = 0.55
# SCHOTT's Sellmeier coefficients of N-BK7 (wavelength in um): B1, C1, B2, C2, B3, C3.
N_BK7 = (1.03961212, 0.00600069867, 0.231792344, 0.0200179144, 1.01046945, 103.560653)
THICKNESS_MM = 10.0
CLEAR_RADIUS_MM = 16.0  # both faces' clear aperture: wider than the light in RayCrafter's answer
BACK_RADIUS_MM = -30.0
# Each design: the front's radius (inf: flat), the object's distance and heights, the aperture's
# line in the file (kind, value) and the image's distance behind the lens (not at a focus: nothing
# is judged there).
DESIGNS: dict[str, dict[str, Any]] = {
    "front_stop_curved_object_na": {
        "front_radius_mm": 30.0,
        "object_distance_mm": 40.0,
        "object_heights_mm": (0.0, 2.0, 4.0),
        "aperture": ("OBNA", 0.3),
        "image_distance_mm": 90.0,
    },
    "front_stop_flat_finite_object": {
        "front_radius_mm": math.inf,
        "object_distance_mm": 40.0,
        "object_heights_mm": (0.0, 2.0, 4.0),
        "aperture": ("ENPD", 10.0),
        "image_distance_mm": 90.0,
    },
    "front_stop_curved_f_number": {
        "front_radius_mm": 30.0,
        "object_distance_mm": 100.0,
        "object_heights_mm": (0.0, 5.0, 10.0),
        "aperture": ("FNUM", 2.0),
        "image_distance_mm": 38.0,
    },
}
# The systems of a run, by ray aiming.
SYSTEMS = {"real": "own_fields", "off": "finite_object/object_{distance:g}mm_aiming_off"}
# A rim ray within this of a prediction is a match (mm). The answers are 0.07 mm or more apart
# at some field; the 2026-12-24 run landed within 1e-7 mm.
MATCH_TOLERANCE_MM = 1e-3
MEANINGS = {
    "REAL": "Zemax fills the real marginal ray's height",
    "PARAXIAL": "Zemax fills the paraxial marginal ray's height",
    "UNFILLED": "Zemax aims at the vertex plane, as with aiming off",
    "WORKING": "Zemax takes the F/# at the finite conjugate",
    "SAME": "a flat front is filled alike with and without aiming, as RayCrafter has it",
    "none": "none of the answers: read the numbers above",
}


def glass_index(wavelength_um: float = WAVELENGTH_UM) -> float:
    """N-BK7's refractive index (SCHOTT's Sellmeier formula)."""
    squared = wavelength_um**2
    terms = zip(N_BK7[::2], N_BK7[1::2], strict=True)
    return math.sqrt(1.0 + sum(b * squared / (squared - c) for b, c in terms))


def paraxial_lens(design: str) -> tuple[float, float]:
    """The lens's effective focal length (mm), and the angle (radians) at which a paraxial ray
    from the axial object point that meets the front 1 mm high leaves the back."""
    lens = DESIGNS[design]
    index = glass_index()
    front_power = (index - 1.0) / lens["front_radius_mm"]
    back_power = (1.0 - index) / BACK_RADIUS_MM
    power = front_power + back_power - THICKNESS_MM / index * front_power * back_power
    in_glass = (1.0 / lens["object_distance_mm"] - front_power) / index
    height_mm = 1.0 + THICKNESS_MM * in_glass
    return 1.0 / power, index * in_glass - height_mm * back_power


def paraxial_pupil_radius_mm(design: str, working: bool = False) -> float:
    """The entrance pupil's radius, in the plane of the front's vertex: the paraxial marginal ray's
    height there. ``working`` takes an F/# at the finite conjugate."""
    lens = DESIGNS[design]
    kind, value = lens["aperture"]
    if kind == "ENPD":
        return value / 2.0
    if kind == "OBNA":
        return lens["object_distance_mm"] * math.tan(math.asin(value))
    focal_length_mm, angle_per_mm = paraxial_lens(design)
    if working:  # 1 / (2 tan U') = the F/#
        return 1.0 / (2.0 * value * abs(angle_per_mm))
    return focal_length_mm / (2.0 * value)


def height_on_front_mm(design: str, object_height_mm: float, pupil_y_mm: float) -> float:
    """Where the ray from an object point through ``pupil_y_mm`` in the front's vertex plane meets
    the front surface (y, mm)."""
    lens = DESIGNS[design]
    radius_mm = lens["front_radius_mm"]
    if math.isinf(radius_mm):
        return pupil_y_mm
    slope = (pupil_y_mm - object_height_mm) / lens["object_distance_mm"]
    # (y + slope z)^2 + (z - R)^2 = R^2, the root next to the vertex
    b = 2.0 * (pupil_y_mm * slope - radius_mm)
    root = math.sqrt(b * b - 4.0 * (1.0 + slope**2) * pupil_y_mm**2)
    return pupil_y_mm + slope * 2.0 * pupil_y_mm**2 / (root - b)


def predictions(design: str) -> dict[str, list[tuple[float, float]]]:
    """For each answer, the rim rays' lowest and highest y (mm) on the stop at each field."""
    heights = DESIGNS[design]["object_heights_mm"]
    pupil_mm = paraxial_pupil_radius_mm(design)

    def filled(radius_mm: float) -> list[tuple[float, float]]:
        return [(-radius_mm, radius_mm)] * len(heights)

    found = {
        "REAL": filled(height_on_front_mm(design, 0.0, pupil_mm)),
        "PARAXIAL": filled(pupil_mm),
        "UNFILLED": [
            (height_on_front_mm(design, h, -pupil_mm), height_on_front_mm(design, h, pupil_mm))
            for h in heights
        ],
    }
    if DESIGNS[design]["aperture"][0] == "FNUM":
        wide_mm = paraxial_pupil_radius_mm(design, working=True)
        found["WORKING"] = filled(height_on_front_mm(design, 0.0, wide_mm))
    return found


def measured(output: Path) -> list[tuple[float, float]]:
    """The rim rays' lowest and highest y on the stop at each field, from a system's
    ``surfaces.csv`` (in the order of the fields)."""
    return [
        (float(row["y_min_mm"]), float(row["y_max_mm"]))
        for row in read_rows(output / "surfaces.csv")
        if int(float(row["surface"])) == STOP_SURFACE
    ]


def matches(found: list[tuple[float, float]], expected: list[tuple[float, float]]) -> bool:
    """Whether every rim ray is within ``MATCH_TOLERANCE_MM`` of the expected."""
    return len(found) == len(expected) and all(
        abs(a - b) <= MATCH_TOLERANCE_MM
        for pair, wanted in zip(found, expected, strict=True)
        for a, b in zip(pair, wanted, strict=True)
    )


def decide(design: str, found: list[tuple[float, float]]) -> str:
    """The answer that the rim rays show at every field, ``SAME`` where a flat front makes them
    one, or ``none``."""
    agreed = [name for name, expected in predictions(design).items() if matches(found, expected)]
    if len(agreed) > 1:
        return "SAME"
    return agreed[0] if agreed else "none"


def report(design: str, output: Path) -> str:
    """The predictions, what Zemax gave with and without aiming, and the verdict, as text."""

    def listed(pairs: list[tuple[float, float]]) -> str:
        return "  ".join(f"{low:.6f} / {high:+.6f}" for low, high in pairs)

    lens = DESIGNS[design]
    heights = ", ".join(f"{h:g}" for h in lens["object_heights_mm"])
    lines = [f"{design}: rim rays on the stop (y, mm) for objects {heights} mm high"]
    lines += [f"  if {name:9s} {listed(pairs)}" for name, pairs in predictions(design).items()]
    for aiming, folder in SYSTEMS.items():
        system = output / folder.format(distance=lens["object_distance_mm"])
        if not (system / "surfaces.csv").exists():
            lines.append(f"  Zemax, aiming {aiming}: no run ({system} has no surfaces.csv)")
            continue
        found = measured(system)
        verdict = decide(design, found)
        lines.append(f"  Zemax, aiming {aiming}: {listed(found)}")
        lines.append(f"  VERDICT, aiming {aiming}: {verdict}: {MEANINGS[verdict]}")
    return "\n".join(lines)


def zmx_text(design: str) -> str:
    """The design's ``.zmx`` file."""
    lens = DESIGNS[design]
    heights = lens["object_heights_mm"]
    kind, value = lens["aperture"]
    flag = " 0" if kind in ("OBNA", "FNUM") else ""  # FNUM 0: image-space F/#, not the working one
    zeros = " ".join(["0.0"] * len(heights))
    lines = [
        "VERS 240000 3 0",
        "MODE SEQ",
        f"NAME {design}",
        "NOTE 0",
        "UNIT MM X W X CM MR CPMM",
        f"{kind} {value:.16E}{flag}",
        f"FTYP 1 0 {len(heights)} 1 0 0 0",
        f"WAVM 1 {WAVELENGTH_UM:.16E} 1",
        "PWAV 1",
        f"XFLN {zeros}",
        "YFLN " + " ".join(f"{height:.16E}" for height in heights),
        "FWGN " + " ".join(["1.0"] * len(heights)),
        *(f"{name} {zeros}" for name in ("VDXN", "VDYN", "VCXN", "VCYN", "VANN")),
        "GCAT SCHOTT",
        "RAIM 0 2 1 1 0 1 0 0 0",
    ]
    glass = f"  GLAS N-BK7 0 0 {glass_index(0.5875618):.10f} 64.17 0 0 0 0 0 0"
    clear = [
        f'  DIAM {CLEAR_RADIUS_MM} 1 0 0 1 ""',
        f'  MEMA {CLEAR_RADIUS_MM} 0 0 0 1 ""',
        f"  CLAP 0.0 {CLEAR_RADIUS_MM}",
    ]
    front = ["  COMM the front, the stop", "  TYPE STANDARD", "  STOP"]
    # (the lines before the curvature, curvature, distance to the next surface, the lines after)
    surfaces = [
        (["  TYPE STANDARD"], 0.0, lens["object_distance_mm"], []),
        (front, 1.0 / lens["front_radius_mm"], THICKNESS_MM, [glass, *clear]),
        (["  TYPE STANDARD"], 1.0 / BACK_RADIUS_MM, lens["image_distance_mm"], clear),
        (["  TYPE STANDARD"], 0.0, 0.0, []),
    ]
    for number, (before, curvature, distance_mm, after) in enumerate(surfaces):
        lines += [f"SURF {number}", *before, f"  CURV {curvature:.16E}"]
        lines += ["  HIDE 0", "  MIRR 2 1", "  SLAB 0", f"  DISZ {distance_mm:.16E}", *after]
    return "\n".join(lines) + "\n"


def main() -> int:
    """Print the decision for each design, or rewrite the ``.zmx`` files (``--write``)."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--write", action="store_true", help="rewrite the .zmx files")
    options = parser.parse_args()
    for design in DESIGNS:
        folder = FROM_ZEMAX / design
        if options.write:
            folder.mkdir(exist_ok=True)
            (folder / f"{design}.zmx").write_text(zmx_text(design), encoding="utf-8", newline="\n")
            print(f"wrote {design}.zmx")
        else:
            print(report(design, folder / "Zemax_reference_output"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
