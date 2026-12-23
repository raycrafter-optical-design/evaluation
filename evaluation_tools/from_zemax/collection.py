"""What a collection optic is scored on: the light it collects and the size of its footprints.

A collection optic forms no image, so its wavefront, Zernike terms, OPD and diffraction numbers
mean nothing (Rob, 2026-12-23: "we don't measure wavefront. We measure collection and footprint
size"; evaluation #225, WP3d). Those rows are retired (``progress/retired.json``). A design is a
collection optic if its ``design.json`` says so::

    "collection": {
      "detector": "the 2.5 mm detector aperture and the detector behind it",
      "surfaces": [   # footprints on the surfaces that matter, Zemax's number and RayCrafter's
        {"surface": 14, "label": "condenser, front", "raycrafter": {"element": 5, "surface": 0}},
        ...
      ]
    }

Every number is of Zemax's own run (``own_fields``), so no Zemax step is added:

* **Collection:** the share of Zemax's launched rays (``rays_at_image.csv``, a hexapolar pupil)
  that reach the detector, the image surface's own aperture counted. Optiland's is of the same
  rays (``compare_optiland.compare_illumination``); RayCrafter's is its vignetting analysis,
  already scored as "Share of the light that gets through" (``pages/zemax_run_raycrafter``).
* **Footprint on the detector:** the largest distance from the axis and the x and y widths of
  the rays that reach the image plane (before the detector's aperture, which the collection
  counts), each tool's own rays at Zemax's pupil points against Zemax's.
* **Footprint on the other surfaces:** the largest ray radius on each surface named, at the
  fields where Zemax stops no ray (where it does, its extents in ``surfaces.csv`` also count
  stopped rays, at a place the file does not say). Optiland's is its existing row "Largest ray
  radius on every surface"; RayCrafter's is ``Bench.footprint_diagram`` against ``surfaces.csv``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.designs import load_json
from evaluation_tools.from_zemax import zemax_reference as zemax

SETTING = "collection"
SIZE_KEYS = ("max_radius_mm", "width_x_mm", "width_y_mm")


def settings(design_dir: Path) -> dict[str, Any] | None:
    """The design's ``collection`` entry, or None if it is not a collection optic."""
    path = design_dir / "design.json"
    return load_json(path).get(SETTING) if path.exists() else None


def footprint_size(x: np.ndarray, y: np.ndarray) -> dict[str, float]:
    """The size of a footprint: the largest distance from the axis and the x and y widths (mm).
    Empty if no ray is in it. Widths, not limits, so that a mirror's turned axes do not matter."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if not x.size:
        return {}
    return {
        "max_radius_mm": float(np.hypot(x, y).max()),
        "width_x_mm": float(x.max() - x.min()),
        "width_y_mm": float(y.max() - y.min()),
    }


def size_difference_mm(ours: dict[str, float], theirs: dict[str, float]) -> float | None:
    """The largest difference between two footprint sizes (mm); None if either is empty."""
    if not ours or not theirs:
        return None
    return float(max(abs(ours[key] - theirs[key]) for key in SIZE_KEYS))


def zemax_detector_footprint(traced: dict[str, np.ndarray]) -> dict[str, float]:
    """The footprint on the image plane of Zemax's rays that reach it (``vignetteCode`` 0)."""
    through = traced["vignetteCode"] == 0
    return footprint_size(traced["X"][through], traced["Y"][through])


def detector_entry(
    field: float, ours: dict[str, float], theirs: dict[str, float], tool: str
) -> dict[str, Any]:
    """One field's footprint on the detector, a tool's against Zemax's."""
    entry: dict[str, Any] = {"field_deg": field, "zemax": theirs, tool: ours}
    difference = size_difference_mm(ours, theirs)
    if difference is not None:
        entry["worst_difference_mm"] = difference
    return entry


def clear_fields(design_dir: Path, system: str) -> set[float]:
    """Zemax's field numbers (``fields.csv``'s ``field``) where it stops no ray at all: none in
    ``rays_at_image.csv`` and none at the image surface (``surfaces.csv``)."""
    folder = zemax.reference_folder(design_dir) / system
    rays = zemax.rays_by(folder / "rays_at_image.csv", "field")
    rows = zemax.read_table(folder / "surfaces.csv")
    last = max(int(row["surface"]) for row in rows)
    stopped_at_image = {
        row["field"] for row in rows if int(row["surface"]) == last and row["vignetted"]
    }
    return {
        number
        for number, traced in rays.items()
        if not (traced["vignetteCode"] != 0).any() and number not in stopped_at_image
    }


def raycrafter_surface_footprints(
    bench: Any, design_dir: Path, system: str, field_indices: dict[float, int]
) -> list[dict[str, Any]]:
    """RayCrafter's largest ray radius on each surface the settings name, against Zemax's, at
    the fields where Zemax stops no ray.

    ``field_indices`` maps Zemax's field numbers to RayCrafter's field indices. RayCrafter's
    radius is of every ray its footprint diagram traces to the surface (``rays_drawn`` with
    filled beams), Zemax's of the hexapolar rays of its run (``surfaces.csv``); both find the
    edge from a ring of rays round the rim, so the difference is scored as a footprint's extent
    (``tolerances.FOOTPRINT_EXTENT``).
    """
    found = settings(design_dir) or {}
    folder = zemax.reference_folder(design_dir) / system
    rows = zemax.read_table(folder / "surfaces.csv")
    clear = clear_fields(design_dir, system)
    results = []
    for entry in found.get("surfaces", []):
        target = entry["raycrafter"]
        fields = []
        for number in sorted(clear):
            index = field_indices.get(number)
            if index is None:
                continue
            theirs = next(
                row["max_radius_mm"]
                for row in rows
                if row["field"] == number and int(row["surface"]) == int(entry["surface"])
            )
            diagram = bench.footprint_diagram(
                element=target["element"], surface=target["surface"], fields=[index]
            )
            if diagram.unavailable_reason:
                fields.append({"field": number, "declined": diagram.unavailable_reason})
                continue
            ours = float(
                max(np.hypot(each.x, each.y).max() for each in diagram.footprints if each.x.size)
            )
            fields.append(
                {
                    "field": number,
                    "zemax_max_radius_mm": float(theirs),
                    "raycrafter_max_radius_mm": ours,
                    "difference_percent": 100 * abs(ours - theirs) / float(theirs),
                }
            )
        results.append(
            {"surface": int(entry["surface"]), "label": entry["label"], "fields": fields}
        )
    return results
