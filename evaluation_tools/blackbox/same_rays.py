"""RayCrafter's and Zemax's numbers on the very same rays, for a lens with its stop inside.

Where the stop is inside the lens (the Avocado, ``boxes_as_one.py``), the two programs fill the same
beam differently. Zemax aims its rays at the stop, in even steps across it. RayCrafter's beam is
round and even where it enters. So the ray at one pupil point is not the same ray in the two, and an
average over the rays weighs them differently. This module sends RayCrafter's light in along Zemax's
own rays, so that what is left is the lens's.

Zemax's output does not say where each ray enters. It is found from the ray's direction at the image
alone (``matching_pupil_points``), and two checks that this does not use have to pass
(``pages/same_rays_rows.py``):

* the ray's position at the image and its path through the lens are Zemax's;
* the rays enter the lens as far out as Zemax says they do (``surfaces.csv``, surface 1).
"""

from __future__ import annotations

import csv
import json
import math
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
from raycrafter import Bench
from raycrafter.core.analysis import transmitted
from raycrafter.core.evaluation_plane import evaluated_state
from raycrafter.core.fields import swung_to_angle
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import launch_rays, trace_rays

from evaluation_tools.differences import worst_absolute
from evaluation_tools.from_raycrafter.blocked_rays import through
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.compare_raycrafter import field_index
from evaluation_tools.from_zemax.raycrafter_rays_focus import FOCUS_CURVES, zemax_rays_at_image

SAME_RAYS = "same_rays"
STEP = 1e-5  # of the pupil's radius, for the slope of the ray's direction with its entry point
SOLVED = 1e-11  # the last correction, of the pupil's radius
SOLVING_STEPS_MOST = 40
FAN_ORDER = 9  # of the polynomial that carries the entry points over to the ray fan's pupil points
RIM = 0.999  # pupil points beyond this are on the edge of the stop
EDGE_SEARCH = 0.01  # the edge of the light is looked for within this share of the beam's radius
EDGE_HALVINGS = 14
STOP_RINGS, STOP_ARMS = 16, 48  # the even filling of the stop that the RMS spots are taken over
# The same for RayCrafter's own beam, which the stop's edge cuts: 0.06 % from half as many each way
CUT_RINGS, CUT_ARMS = 240, 720


class Launcher:
    """RayCrafter's light of one field of a bench, launched at any pupil points."""

    def __init__(
        self, bench: Bench, index: int, wavelength_um: float, swung_to_deg: float | None = None
    ) -> None:
        self.state = evaluated_state(bench.state())
        light = self.state.fields[index]
        if swung_to_deg is not None:  # about the field's own pivot, as RayCrafter's scans do
            light = swung_to_angle(self.state, light, swung_to_deg)
        self.light = replace(light, wavelength_nm=1000 * wavelength_um)
        self.optic = build_optic(self.state)
        self.radius_mm = self.light.diameter_mm / 2

    def __call__(self, pupil: np.ndarray) -> dict[str, np.ndarray]:
        """Trace the rays at ``pupil`` (n, 2).

        Returns
        -------
        dict
            ``rays``: (n, 4) x, y (mm), dx/dz, dy/dz at the image. ``lit``: whether each gets through.
            ``direction``: (n, 3). ``path_mm``: from a plane across the arriving beam to the image.
        """
        launched = launch_rays(self.state, self.light, self.optic, pupil[:, 0], pupil[:, 1])
        start = [np.array(getattr(launched, name), dtype=float) for name in "xyzLMN"]
        # A parallel beam has one phase on a plane across it: how far past that plane each ray starts
        ahead_mm = start[0] * start[3] + start[1] * start[4] + start[2] * start[5]
        rays = trace_rays(self.optic, launched)
        x, y, along_x, along_y, along_z, path = (
            np.asarray(getattr(rays, name), dtype=float)
            for name in ("x", "y", "L", "M", "N", "opd")
        )
        return {
            "rays": np.column_stack([x, y, along_x / along_z, along_y / along_z]),
            "lit": np.asarray(transmitted(rays), dtype=bool),
            "direction": np.column_stack([along_x, along_y, along_z]),
            "path_mm": path + ahead_mm,
        }


def matching_pupil_points(launch: Launcher, slopes: np.ndarray, start: np.ndarray) -> np.ndarray:
    """The pupil points (n, 2) whose rays leave RayCrafter's lens at ``slopes`` (n, 2: dx/dz and
    dy/dz at the image), by Newton's method from ``start``.

    Raises
    ------
    ValueError
        If it does not settle.
    """
    points = start.copy()
    for _ in range(SOLVING_STEPS_MOST):
        here = launch(points)["rays"][:, 2:]
        jacobian = np.empty((len(points), 2, 2))
        for axis in range(2):
            moved = points.copy()
            moved[:, axis] += STEP
            jacobian[:, :, axis] = (launch(moved)["rays"][:, 2:] - here) / STEP
        correction = np.linalg.solve(jacobian, (here - slopes)[:, :, None])[:, :, 0]
        if not np.isfinite(correction).all():
            break
        points = points - np.clip(correction, -0.1, 0.1)
        if np.abs(correction).max() < SOLVED:
            return points
    raise ValueError("no entry point was found for some of Zemax's rays")


def area_rms_mm(x: np.ndarray, y: np.ndarray, weight: np.ndarray) -> float:
    """RMS distance (mm) from the centroid, each ray counted by ``weight`` (which add up to 1)."""
    return float(np.sqrt(weight @ ((x - weight @ x) ** 2 + (y - weight @ y) ** 2)))


def path_difference_waves(
    traced: dict[str, np.ndarray],
    chief: int,
    sphere: tuple[float, float],
    index: float,
    wavelength_um: float,
) -> np.ndarray:
    """Each ray's optical path difference (waves) from the chief ray's (ray number ``chief``), on
    Zemax's reference sphere: ``sphere`` is its radius and the height of its centre on the image (mm),
    where the primary wavelength's chief ray lands, whatever the wavelength."""
    radius_mm, centre_mm = sphere
    from_centre = np.zeros((len(traced["path_mm"]), 3))
    from_centre[:, :2] = traced["rays"][:, :2] - (0.0, centre_mm)
    # How far back along each ray the sphere is
    along = (from_centre * traced["direction"]).sum(1)
    back_mm = along + np.sqrt(along**2 - (from_centre**2).sum(1) + radius_mm**2)
    at_sphere = traced["path_mm"] - index * back_mm
    return (at_sphere[chief] - at_sphere) / (wavelength_um * 1e-3)


def edge_of_the_light(launch: Launcher, rim: np.ndarray) -> dict[str, float]:
    """How far RayCrafter's edge of the light is from Zemax's: ``rim`` (n, 2) are the pupil points of
    the rays Zemax sends along the very edge of the stop.

    Each is moved in or out along its radius until RayCrafter's answer changes.

    Returns
    -------
    dict
        ``worst_mm``: the largest move, where the light enters. ``light_percent``: the share of the
        beam between the two edges. ``rays`` and ``stopped``: the rays on Zemax's edge, and how many
        of them RayCrafter stops.
    """
    lit = launch(rim)["lit"]
    outwards = np.where(lit, 1.0, -1.0)
    near, far = np.zeros(len(rim)), np.full(len(rim), EDGE_SEARCH)
    for _ in range(EDGE_HALVINGS):
        middle = (near + far) / 2
        same = launch(rim * (1 + outwards * middle)[:, None])["lit"] == lit
        near, far = np.where(same, middle, near), np.where(same, far, middle)
    return {
        "worst_mm": float(far.max() * launch.radius_mm),
        "light_percent": float(200 * far.mean()),
        "rays": len(rim),
        "stopped": int((~lit).sum()),
    }


def carried_to(points: np.ndarray, pupil: np.ndarray, wanted: np.ndarray) -> np.ndarray:
    """The entry points (m, 2) of Zemax's pupil points ``wanted`` (m, 2), from those (``points``) of
    its traced rays (``pupil``), by a polynomial through them."""
    powers = [(i, j) for i in range(FAN_ORDER + 1) for j in range(FAN_ORDER + 1 - i)]

    def terms(at: np.ndarray) -> np.ndarray:
        return np.column_stack([at[:, 0] ** i * at[:, 1] ** j for i, j in powers])

    return terms(wanted) @ np.linalg.lstsq(terms(pupil), points, rcond=None)[0]


def even_stop(rings: int = STOP_RINGS, arms: int = STOP_ARMS) -> tuple[np.ndarray, np.ndarray]:
    """Points (n, 2) that fill the stop evenly, and the share of its area that each stands for: Gauss's
    rule over the area along the radius, and even steps round it."""
    roots, shares = np.polynomial.legendre.leggauss(rings)
    radius = np.sqrt((roots + 1) / 2)
    angle = 2 * np.pi * np.arange(arms) / arms
    points = np.stack([np.outer(radius, np.cos(angle)), np.outer(radius, np.sin(angle))], axis=-1)
    return points.reshape(-1, 2), np.repeat(shares / 2, arms) / arms


def compare_field(
    bench: Bench,
    index: int,
    traced: dict[str, np.ndarray],
    description: dict,
    number: dict[str, float],
    wavelength_um: float,
) -> tuple[dict[str, Any], Launcher, np.ndarray]:
    """One field at one wavelength on Zemax's own rays; with the launcher and the entry points found.

    Parameters
    ----------
    bench : Bench
        The design, built from parts.
    index : int
        Its field, whose beam is at Zemax's angle (``wavelength_um`` replaces its wavelength).
    traced : dict
        Zemax's rays of the field (``rays_at_image.csv``).
    description, number : dict
        The run's ``system.json``, and its row of ``fields.csv`` for this field.
    wavelength_um : float
        The wavelength.
    """
    theirs = zemax_rays_at_image(traced, description)
    if not through(traced).all():
        raise ValueError("Zemax stops some of these rays: they have no direction to match")
    pupil = np.column_stack([traced["px"], traced["py"]])
    launch = Launcher(bench, index, wavelength_um)
    points = matching_pupil_points(launch, theirs[:, 2:], pupil)
    ours = launch(points)
    chief = int(np.argmin(np.hypot(*pupil.T)))
    water = float(description["surfaces"][-1]["index"])
    found: dict[str, Any] = {
        "wavelength_um": wavelength_um,
        "rays": len(pupil),
        "position_worst_mm": float(np.hypot(*(ours["rays"] - theirs)[:, :2].T).max()),
        "rms_spot_mm": {"raycrafter": focus_curve_mm(launch, points, pupil, np.zeros(1))[0]},
        "edge": edge_of_the_light(launch, points[np.hypot(*pupil.T) > RIM]),
    }
    sphere = abs(float(number["exit_pupil_position_mm"])), float(number["chief_y_mm"])
    path = path_difference_waves(ours, chief, sphere, water, wavelength_um)
    found["path_worst_waves"] = worst_absolute(path, traced["opd"] - traced["opd"][chief])
    return found, launch, points


def focus_curve_mm(
    launch: Launcher, points: np.ndarray, pupil: np.ndarray, offsets_mm: np.ndarray
) -> list[float]:
    """RayCrafter's RMS spot (mm) with the stop filled evenly, as Zemax fills it, at each distance
    behind the image. Every ray is counted, as in Zemax's RMS operand."""
    at_stop, share = even_stop()
    rays = launch(carried_to(points, pupil, at_stop))["rays"]
    return [area_rms_mm(*(rays[:, :2] + offset * rays[:, 2:]).T, share) for offset in offsets_mm]


def reported_spot_mm(
    number: dict[str, float], um: float, primary: bool, sweep: dict
) -> float | None:
    """The RMS spot (mm) Zemax reports for a field: in ``fields.csv`` at the primary wavelength, in
    its scan against field (as ``sweep`` has it) at another; None where the scan has no such field."""
    if primary:
        return float(number["rms_spot_centroid_mm"])
    scan = next(
        entry["rms_spot_mm"]
        for entry in sweep["other_wavelengths"]
        if abs(entry["wavelength_um"] - um) < 1e-9
    )
    # Every wavelength's scan is at the same angles, which are kept with the primary one's
    angles = np.array(sweep["rms_spot_mm"]["field_deg"])
    if len(angles) != len(scan["zemax"]):
        raise ValueError(f"Zemax's scan at {um} um is not at the primary wavelength's angles")
    place = int(np.argmin(np.abs(angles - number["field_y_deg"])))
    if abs(angles[place] - number["field_y_deg"]) > 1e-6:
        return None
    return float(scan["zemax"][place])


def entry_heights(launch: Launcher, points: np.ndarray, chief_mm: float) -> dict[str, float]:
    """How far up, down and across (mm) the rays at ``points`` enter, at surface 1, where the chief
    ray of the beam is at ``chief_mm``."""
    return {
        "x_max_mm": float(launch.radius_mm * points[:, 0].max()),
        "y_min_mm": float(chief_mm + launch.radius_mm * points[:, 1].min()),
        "y_max_mm": float(chief_mm + launch.radius_mm * points[:, 1].max()),
    }


def compare(bench: Bench, folder: Path, sweep: dict[str, Any]) -> dict[str, Any]:
    """Every field of a run that the bench has, on Zemax's own rays.

    Parameters
    ----------
    bench : Bench
        The design built from parts (``raycrafter_bench.build``).
    folder : pathlib.Path
        The run's system folder.
    sweep : dict
        The comparison of each program's own numbers (``compare_raycrafter.compare_fields``).

    Returns
    -------
    dict
        ``fields``: for each field at every wavelength, ``compare_field``'s numbers. At the primary
        wavelength also ``entry_worst_mm``, ``slope_worst``, ``ray_fan_worst_mm``,
        ``fan_points`` and ``fan_points_differ`` (the fan's points inside the edge of the stop, and
        how many get through in one program only), ``through_focus`` (``offset_mm``, ``zemax_mm``,
        ``raycrafter_mm``) and
        ``distortion_points`` (how far apart the chief rays' distortions are, percentage points).
        ``own_filling``: ``own_filling``'s check of how RayCrafter fills the lens.
    """
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    numbers = zemax.read_table(folder / "fields.csv")
    wavelengths = [entry["wavelength"] for entry in description["wavelengths_um"]]
    primary = next(i for i, w in enumerate(description["wavelengths_um"]) if w["primary"])
    with (folder / "surfaces.csv").open(encoding="utf-8") as handle:
        entering = {
            float(row["field"]): row for row in csv.DictReader(handle) if row["surface"] == "1"
        }
    focus = zemax.curves(folder / FOCUS_CURVES)
    sweep = sweep | {"same_rays_primary_um": float(wavelengths[primary])}
    results = []
    files = {primary: folder / "rays_at_image.csv"} | {
        number: path
        for number in range(len(wavelengths))
        if (path := folder / f"rays_at_image_wavelength_{number + 1}.csv").exists()
    }
    for number, path in files.items():
        um = float(wavelengths[number])
        rays = zemax.rays_by(path, "field")
        for row in numbers:
            angle = float(row["field_y_deg"])
            index = field_index(bench, angle, 1000 * float(wavelengths[primary]), 1e-6)
            traced = rays[row["field"]]
            found, launch, points = compare_field(bench, index, traced, description, row, um)
            found["field_deg"] = angle
            reported = reported_spot_mm(row, um, number == primary, sweep)
            if reported is None:
                del found["rms_spot_mm"]
            else:
                found["rms_spot_mm"]["zemax"] = reported
            if number == primary:
                slopes = zemax_rays_at_image(traced, description)[:, 2:]
                found["slope_worst"] = slope_at_zemaxs_entry(
                    launch, points, slopes, entering[row["field"]]
                )
                found |= with_zemaxs_curves(
                    (launch, points, traced), entering[row["field"]], folder, focus, row
                )
            results.append(found)
    return {"fields": results, "own_filling": own_filling(bench, sweep)}


def own_filling(bench: Bench, sweep: dict[str, Any]) -> dict[str, float]:
    """Whether RayCrafter's own RMS spots against field are those of a round beam, evenly filled where
    it enters, that turns about the first field's pivot: what the page says RayCrafter does.

    Returns
    -------
    dict
        ``spots``, how many are compared (every angle of the scan at every wavelength), and
        ``worst_percent``, the largest difference.
    """
    angles = sweep["rms_spot_mm"]["field_deg"]
    first = next(i for i, field in enumerate(bench.state().fields) if not field.angle_deg)
    scans = [(sweep["same_rays_primary_um"], sweep["rms_spot_mm"])]
    scans += [
        (entry["wavelength_um"], entry["rms_spot_mm"]) for entry in sweep["other_wavelengths"]
    ]
    pupil, share = even_stop(CUT_RINGS, CUT_ARMS)
    worst = []
    for um, scan in scans:
        for angle, reported in zip(angles, scan["raycrafter"], strict=True):
            light = Launcher(bench, first, um, swung_to_deg=angle)(pupil)
            lit = light["lit"]
            spot = area_rms_mm(*light["rays"][lit, :2].T, share[lit] / share[lit].sum())
            worst.append(100 * abs(reported / spot - 1))
    return {"spots": len(worst), "worst_percent": float(max(worst))}


def slope_at_zemaxs_entry(
    launch: Launcher, points: np.ndarray, slopes: np.ndarray, entering: dict[str, str]
) -> float:
    """The largest difference in slope (dx/dz, dy/dz) of the rays that enter furthest up, down and
    across, launched where Zemax says they enter (``surfaces.csv``), not where their slope says."""
    worst = []
    for name, axis, furthest in (
        ("x_max_mm", 0, np.argmax),
        ("y_min_mm", 1, np.argmin),
        ("y_max_mm", 1, np.argmax),
    ):
        ray = int(furthest(points[:, axis]))
        entry = points[ray : ray + 1].copy()
        chief_mm = float(entering["chief_Y"]) if axis else 0.0
        entry[0, axis] = (float(entering[name]) - chief_mm) / launch.radius_mm
        worst.append(np.hypot(*(launch(entry)["rays"][0, 2:] - slopes[ray])))
    return float(max(worst))


def with_zemaxs_curves(
    light: tuple[Launcher, np.ndarray, dict[str, np.ndarray]],
    entering: dict[str, str],
    folder: Path,
    focus: dict[str, tuple],
    number: dict[str, float],
) -> dict[str, Any]:
    """A field's entry points, chief ray, ray fan and focus curve, against what Zemax saved of them:
    ``light`` is its launcher, entry points and Zemax's rays."""
    launch, points, traced = light
    pupil = np.column_stack([traced["px"], traced["py"]])
    chief = launch(np.zeros((1, 2)))["rays"][0]
    angle = float(number["field_y_deg"])
    heights = entry_heights(launch, points, float(entering["chief_Y"]))
    found: dict[str, Any] = {
        "entry_worst_mm": max(abs(heights[name] - float(entering[name])) for name in heights),
    }
    if angle:
        ideal_mm = float(number["effective_focal_length_mm"]) * math.tan(math.radians(angle))
        apart_mm = abs(float(chief[1]) - number["chief_y_mm"])
        found["distortion_points"] = 100 * apart_mm / abs(ideal_mm)

    details = next(
        path
        for path in folder.glob("field_*_deg")
        if abs(float(path.name[6:-4].replace("p", ".")) - angle) < 1e-4
    )
    fans = zemax.curves(details / "ray_fan_curves.csv")
    along, theirs_um = next(c for name, c in fans.items() if name.startswith("Tangential"))
    wanted = np.column_stack([np.zeros_like(along), along])
    traced_fan = launch(carried_to(points, pupil, wanted))
    fan = traced_fan["rays"][:, 1] - chief[1]
    found["ray_fan_worst_mm"] = worst_absolute(fan, np.asarray(theirs_um) / 1000)
    # A point on the very edge may be on either side of it: how far off the edge is, is in ``edge``
    inside = np.abs(along) < RIM
    found["fan_points"] = int(inside.sum())
    found["fan_points_differ"] = int((traced_fan["lit"] != np.isfinite(theirs_um))[inside].sum())

    offsets, theirs_um = focus[f"Field  {int(number['field'])}"]
    found["through_focus"] = {
        "offset_mm": [float(offset) for offset in offsets],
        "zemax_mm": [float(value) / 1000 for value in theirs_um],
        "raycrafter_mm": focus_curve_mm(launch, points, pupil, np.asarray(offsets)),
    }
    return found
