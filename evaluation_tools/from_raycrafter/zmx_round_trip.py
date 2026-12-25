"""The exported file imported again by RayCrafter, against Zemax's run of it (raycrafter #552).

For a design whose ``design.json`` has ``"compare_zmx_round_trip": true`` (the three of
``source_plane_designs.py``). Each has something at or in front of its source plane that
RayCrafter's ZMX import used to lose: a medium that ends at a cage cube's face on the source plane,
or an aperture in front of it that clips tilted beams. The ordinary rows compare the bench with
Zemax; these compare the bench that ``Bench.from_zmx`` makes of the exported ``.zmx``, so that the
fixed operation itself is run again at every pin.

Zemax's side is the ordinary run (nothing is added to it): ``fields.csv`` (the chief ray at the
image) and ``rays_at_image.csv`` (every ray of its hexapolar grid, ``vignetteCode`` 0 for one that
gets through). The re-imported bench is traced at Zemax's own pupil points
(``raycrafter.core.ray_launch.launch_rays``), so that both programs trace the same rays:

* **The chief ray at the image** of each field (x, y; mm).
* **Which rays get through**: the share of Zemax's points that get through in each program, and
  the points that get through in one and not the other (those on the pupil's rim apart:
  ``RIM_TOLERANCE``).
* **Where the rays land**: the largest distance between the two programs' rays that both get
  through (mm).

The bench itself is traced at the same points, so that the entry also says how far the round trip
moved anything (``bench``). Nothing is reimplemented: RayCrafter's numbers are its own trace and
``Bench.summary``'s.
"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Any

import numpy as np
from raycrafter import Bench
from raycrafter.core.analysis import transmitted
from raycrafter.core.evaluation_plane import evaluated_state
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import launch_rays, trace_rays

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.blocked_rays import through
from evaluation_tools.from_zemax import zemax_reference as zemax

SYSTEM = "as_exported"
# A stop the fields fill has the outer ring of Zemax's grid on its rim, where rounding decides
# whether a ray gets through (Optiland stops the outer ring of the filled-stop design, the bench
# does not; ``floating_stop_fill`` found the same). The rows count the rays that get through in
# one program only inside the rim; those on it are counted apart, in the note.
RIM_TOLERANCE = 1e-9


def asks_for_round_trip(design_dir: Path) -> bool:
    """Whether the design's ``design.json`` asks for the comparison (``"compare_zmx_round_trip"``)."""
    path = design_dir / "design.json"
    return path.exists() and bool(load_json(path).get("compare_zmx_round_trip"))


def round_trip_bench(design_dir: Path) -> Bench:
    """The bench RayCrafter imports from the design's exported ``.zmx``."""
    record = load_json(design_dir / "zmx_export.json")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return Bench.from_zmx(design_dir / record["zmx"])


def rays_at_points(
    bench: Bench, field_index: int, pupil_x: np.ndarray, pupil_y: np.ndarray
) -> dict[str, np.ndarray]:
    """A bench's rays of one field launched at these pupil points: which get through, and where
    they land on the image (mm)."""
    state = evaluated_state(bench.state())
    optic = build_optic(state)
    rays = trace_rays(optic, launch_rays(state, state.fields[field_index], optic, pupil_x, pupil_y))
    return {
        "through": np.asarray(transmitted(rays), dtype=bool),
        "x": np.asarray(rays.x, dtype=float),
        "y": np.asarray(rays.y, dtype=float),
    }


def farthest_apart_mm(first: dict[str, np.ndarray], second: dict[str, np.ndarray]) -> float | None:
    """The largest distance between two sets of rays at the same points, over the rays that get
    through in both (mm); None if none does."""
    both = first["through"] & second["through"]
    if not both.any():
        return None
    return float(
        np.max(np.hypot(first["x"][both] - second["x"][both], first["y"][both] - second["y"][both]))
    )


def on_rim(points: dict[str, np.ndarray]) -> np.ndarray:
    """Which pupil points are on the pupil's rim (the outer ring of Zemax's grid)."""
    return np.hypot(points["px"], points["py"]) >= 1.0 - RIM_TOLERANCE


def compare_field(
    index: int,
    imported: Bench,
    bench: Bench,
    points: dict[str, np.ndarray],
    zemax_chief_mm: tuple[float, float],
) -> dict[str, Any]:
    """One field: the re-imported bench against Zemax's rays (``points``: ``px``, ``py``,
    ``through``, ``x``, ``y``) and chief ray, and the bench itself at the same points."""
    again = rays_at_points(imported, index, points["px"], points["py"])
    saved = rays_at_points(bench, index, points["px"], points["py"])
    chief = tuple(float(value) for value in imported.summary().chief_ray_image_mm[index])
    differ = again["through"] != points["through"]
    rim = on_rim(points)
    return {
        "field": index + 1,
        "points": int(points["px"].size),
        "zemax": {"chief_ray_mm": zemax_chief_mm, "through": int(points["through"].sum())},
        "round_trip": {
            "chief_ray_mm": chief,
            "through": int(again["through"].sum()),
            "differ_from_zemax": int(differ.sum()),
            "differ_from_zemax_inside_rim": int((differ & ~rim).sum()),
        },
        "bench": {
            "chief_ray_mm": tuple(float(v) for v in bench.summary().chief_ray_image_mm[index]),
            "through": int(saved["through"].sum()),
            "differ_from_round_trip": int((saved["through"] != again["through"]).sum()),
            "farthest_from_round_trip_mm": farthest_apart_mm(saved, again),
        },
        "chief_ray_difference_mm": float(np.hypot(*np.subtract(chief, zemax_chief_mm))),
        "farthest_from_zemax_mm": farthest_apart_mm(again, points),
    }


def compare_zmx_round_trip(design_dir: Path, bench: Bench) -> dict[str, Any] | None:
    """The round trip's numbers against Zemax's for every field (module docstring); None for a
    design that does not ask for them or has no Zemax run."""
    from evaluation_tools.from_raycrafter.compare_zemax import rays_on_image

    folder = zemax.reference_folder(design_dir) / SYSTEM
    if not asks_for_round_trip(design_dir) or not (folder / "rays_at_image.csv").exists():
        return None
    imported = round_trip_bench(design_dir)
    # With Afocal Image Space ticked Zemax's rays end on the exit pupil, not on the image, so
    # they are carried on to it, as for the bench's own rows (partly_filled_stop_oap_disc: 1.13 mm).
    afocal = bool(load_json(folder / "system.json").get("afocal_image_space", False))
    rays = zemax.rays_by(folder / "rays_at_image.csv", "field")
    numbers = zemax.read_table(folder / "fields.csv")
    fields = []
    for index, (number, traced) in enumerate(sorted(rays.items())):
        row = next(each for each in numbers if each["field"] == number)
        image_x, image_y = rays_on_image(traced, afocal)
        points = {
            "px": traced["px"],
            "py": traced["py"],
            "through": through(traced),
            "x": image_x,
            "y": image_y,
        }
        zemax_chief_mm = (float(row["chief_x_mm"]), float(row["chief_y_mm"]))
        fields.append(compare_field(index, imported, bench, points, zemax_chief_mm))
    return {
        "fields": fields,
        "chief_ray_worst_mm": max(entry["chief_ray_difference_mm"] for entry in fields),
        "rays_differ_worst_percent": max(
            100.0 * entry["round_trip"]["differ_from_zemax_inside_rim"] / entry["points"]
            for entry in fields
        ),
        "position_worst_mm": max((entry["farthest_from_zemax_mm"] or 0.0) for entry in fields),
    }
