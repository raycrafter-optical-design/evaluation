"""Zemax's rays at fields beyond the file's own, added to a design already run, for
``make_zemax_reference.py --only wide_fields``.

A black box's surrogate is fitted to rays from a wider domain than its vendor's file uses
(``blackbox/sampling_domain.py``). These fields, near the edge of that domain, test the wider part
with Zemax's own rays. They are not fields of the run itself: where a lens cuts the beam, Zemax's
analyses against field give up for every field (FTH100-1064), and the design's results are of the
vendor's file as it is.

Opt-in, in a design's ``zemax_analyses.json``, in the file's own field unit (degrees, or mm of
image height)::

    "wide_fields": {"fields": [[0, 13.8], [10.15, 10]], "reason": "..."}

Written into ``wide_fields/``, and nothing else there is touched: ``extra_fields.csv`` (the numbers
of ``fields.csv``), ``rays_at_image_extra_fields.csv`` (every ray, with Zemax's ``ErrorCode`` and
``vignetteCode``) and ``wide_fields_run.json``: each field's chief ray at the stop and its count
of rays by Zemax's codes. ``sample_blackbox.py`` traces the same fields at every wavelength.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import TYPE_CHECKING, Any

from evaluation_tools.from_zemax.zemax_settings import WIDE_FIELDS, status_problem

if TYPE_CHECKING:
    from evaluation_tools.from_zemax.make_zemax_reference import Run

STOP_SURFACE = 1
ANGLE_TOLERANCE_DEG = 1e-9


def wide_field_points(settings: dict[str, Any]) -> list[tuple[float, float]]:
    """The ``(x, y)`` of a design's ``wide_fields``, checked.

    Raises
    ------
    SystemExit
        If they are not pairs of numbers, or there is none.
    """
    fields = settings[WIDE_FIELDS].get("fields")
    pairs = isinstance(fields, list) and all(
        isinstance(point, list) and len(point) == 2 and all(type(v) in (int, float) for v in point)
        for point in fields
    )
    if not fields or not pairs:
        raise SystemExit("wide_fields: 'fields' must list pairs [x, y], in the file's field unit.")
    return [(float(x), float(y)) for x, y in fields]


def launch_problem(chief: dict[str, Any], x_deg: float, y_deg: float) -> str | None:
    """What is wrong with a field's chief ray at the stop; None if it has the angles asked for.

    A skew field is given to Zemax as a fraction of the largest radial field. If the file
    normalised its fields in another way, the ray would be of another field.
    """
    if chief["ErrorCode"] != 0 or not chief["N"]:
        return f"its chief ray does not reach the stop: {chief}"
    found = [math.degrees(math.atan2(chief[key], chief["N"])) for key in ("L", "M")]
    if max(abs(found[0] - x_deg), abs(found[1] - y_deg)) > ANGLE_TOLERANCE_DEG:
        return f"asked for ({x_deg:g}, {y_deg:g}) deg, Zemax launched {found}"
    return None


def do_wide_fields(run: Run, system: dict[str, Any], trace_extra_fields: Any) -> None:
    """Trace the wide fields of the system as it is now (``system`` was read from it).

    Raises
    ------
    RuntimeError
        If Zemax says the system is not valid, or launches another field than the one asked for.
        Rays that fail or are stopped on the way are a result, not an error.
    """
    from evaluation_tools.from_zemax.zemax_rays import trace_pupil

    problem = status_problem(run.oss.update_status())
    if problem:
        raise RuntimeError(f"{WIDE_FIELDS}: Zemax says the system is not valid: {problem}")
    points = wide_field_points(run.settings)
    largest = max(math.hypot(f["x"], f["y"]) for f in system["fields"])
    record: dict[str, Any] = {"field_type": system["field_type"], "fields": []}
    for x, y in points:
        hx, hy = x / largest, y / largest
        chief = trace_pupil(run, hx, hy, STOP_SURFACE, pupil=([0.0], [0.0]))[0]
        problem = launch_problem(chief, x, y) if system["field_type"] == "Angle" else None
        if problem:
            raise RuntimeError(f"{WIDE_FIELDS}: {problem}")
        record["fields"].append({"x": x, "y": y, "chief_ray_at_stop": chief})

    rays = trace_extra_fields(run, WIDE_FIELDS, system, points)
    for number, entry in enumerate(record["fields"], start=1):
        codes = [
            (ray["ErrorCode"], ray["vignetteCode"]) for ray in rays if ray["extra_field"] == number
        ]
        entry["rays"] = len(codes)
        entry["rays_by_code"] = {
            f"error {error}, vignetting {vignetting}": count
            for (error, vignetting), count in Counter(codes).most_common()
        }
    run.write_json(f"{WIDE_FIELDS}/{WIDE_FIELDS}_run.json", record)
