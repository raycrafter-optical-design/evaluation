"""RayCrafter's and Zemax's numbers on the very same rays, for a lens with its stop inside.

Where the stop is inside the lens (the Avocado, ``boxes_as_one.py``), the two programs fill the same
beam differently. Zemax aims its rays at the stop, in even steps across it. RayCrafter's beam is
round and even where it enters. So the ray at one pupil point is not the same ray in the two, and an
average over the rays weighs them differently. This module sends RayCrafter's light in along Zemax's
own rays, so that what is left is the lens's.

Zemax's output does not say where most rays enter. It is found from the ray's direction at the image
alone (``matching_pupil_points``). That a lens sends rays in the right *direction* must therefore be
tested on rays whose entry is known, or a lens that is wrong there would pass (review of PR #364):

* the rays along the edge of the stop, at every field (``RIM_FILE``);
* rays all over the beam, from the samples the surrogate was fitted to but not with
  (``held_out_directions``; the samples are the vendor's data, and only the result is kept).

Position at the image and optical path are tested on every ray. ``pages/same_rays_rows.py`` decides
what these may set aside.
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

from evaluation_tools.blackbox import fit_blackbox
from evaluation_tools.differences import worst_absolute
from evaluation_tools.from_raycrafter.blocked_rays import through
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.compare_raycrafter import field_index
from evaluation_tools.from_zemax.raycrafter_rays_focus import FOCUS_CURVES, zemax_rays_at_image

SAME_RAYS = "same_rays"
STEP = 1e-5  # of the pupil's radius, for the slope of the ray's direction with its entry point
SOLVED = 1e-11  # the last correction, of the pupil's radius
SOLVING_STEPS_MOST = 40
RIM_FILE = "footprint_rim_rays_surface_1.csv"
SAMPLES = Path("blackbox_files/samples_range")
OWN_BEAM_MM = (
    10.9  # from the axis where the light enters: the file's own beams, up to 0.7 mm off it
)
OWN_FIELD_DEG = 4.05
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
        # Where the chief ray crosses surface 1, the front of the lens and the start of the bench
        self.centre_mm = np.array([0.0, self.light.offset_mm])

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


def spots_at_every_angle(
    bench: Bench,
    first: int,
    entries_mm: dict[float, dict[float, np.ndarray]],
    scans: dict[float, dict[str, list[float]]],
    angles: list[float],
) -> list[dict[str, float]]:
    """RayCrafter's RMS spot with the stop filled as Zemax fills it, at every angle and wavelength of
    Zemax's scan against field.

    Zemax's rays are listed at a few fields only, so where its light enters at the angles between is
    interpolated, by the polynomial in the angle through all of them.

    Parameters
    ----------
    bench : Bench
        The design.
    first : int
        Its field on the axis, which is swung to each angle.
    entries_mm : dict
        For each wavelength (um) and field (degrees), where the rays of ``even_stop`` enter (n, 2; mm).
    scans : dict
        For each wavelength, the scan, with Zemax's spots (mm) as ``zemax``.
    angles : list of float
        The scan's angles.
    """
    _, share = even_stop()
    found = []
    for um, by_field in entries_mm.items():
        fields = np.array(sorted(by_field))
        stacked = np.array([by_field[field] for field in fields]).reshape(len(fields), -1)
        powers = np.linalg.solve(np.vander(fields, len(fields)), stacked)
        for angle, reported in zip(angles, scans[um]["zemax"], strict=True):
            entry = (np.vander([angle], len(fields)) @ powers).reshape(-1, 2)
            launch = Launcher(bench, first, um, swung_to_deg=angle)
            rays = launch((entry - launch.centre_mm) / launch.radius_mm)["rays"]
            spot = area_rms_mm(*rays[:, :2].T, share)
            found.append(
                {"wavelength_um": um, "field_deg": angle, "raycrafter": spot, "zemax": reported}
            )
    return found


def directions_from_the_rim(
    launch: Launcher, rim: dict[str, np.ndarray], traced: dict[str, np.ndarray], slopes: np.ndarray
) -> dict[str, Any]:
    """The slopes at the image of the rays along the edge of the stop, launched where Zemax says that
    they enter, against Zemax's.

    Parameters
    ----------
    launch : Launcher
        The field.
    rim : dict
        Zemax's rays of the field on surface 1 (``RIM_FILE``).
    traced, slopes : dict, numpy.ndarray
        Its rays at the image, and their slopes (n, 2). Those at the rim's pupil points are compared.
    """
    at_image = np.column_stack([traced["px"], traced["py"]])
    at_entry = np.column_stack([rim["px"], rim["py"]])
    apart = np.hypot(*(at_image[:, None] - at_entry[None]).transpose(2, 0, 1))
    rays = np.flatnonzero(apart.min(axis=1) < 1e-6)
    if not rays.size:
        raise ValueError("no ray of the rim is among the rays at the image")
    same = apart[rays].argmin(axis=1)
    entry_mm = np.column_stack([rim["X"], rim["Y"]])[same]
    ours = launch((entry_mm - launch.centre_mm) / launch.radius_mm)["rays"][:, 2:]
    return {
        "rim_rays": len(rays),
        "slope_worst": float(np.hypot(*(ours - slopes[rays]).T).max()),
    }


def slopes_of(rays: np.ndarray) -> np.ndarray:
    """dx/dz and dy/dz (n, 2) of rays ``(x, y, L, M)``."""
    return rays[:, 2:] / np.sqrt(1.0 - (rays[:, 2:] ** 2).sum(1))[:, None]


def held_out_directions(
    bench: Bench, name: str, wavelengths_um: list[float]
) -> dict[str, Any] | None:
    """The slopes of the rays that leave RayCrafter's box, for rays that Zemax traced from known entry
    points all over the file's own beam and fields, and that the surrogate was not fitted to.

    Returns
    -------
    dict, optional
        ``rays`` and ``slope_worst``. None if the samples are not on this machine.
    """
    folder = SAMPLES / name
    if not folder.exists():
        return None
    info, data = fit_blackbox.load_samples(folder)
    surfaces = build_optic(evaluated_state(bench.state())).surfaces.surfaces
    box = next(
        surface.interaction_model.surrogate
        for surface in surfaces
        if hasattr(surface.interaction_model, "surrogate")
    )
    count, worst = 0, 0.0
    for entry in info["wavelengths"]:
        if min(abs(entry["um"] - um) for um in wavelengths_um) > 1e-6:
            continue
        number = entry["number"]
        _, theirs, _, stopped = fit_blackbox.sampled_rays(data, number, "test")
        entering = fit_blackbox.launched_for(data, info, number, "test")
        own = (
            ~stopped
            & (np.hypot(*entering[:, :2].T) < OWN_BEAM_MM)
            & (np.hypot(*entering[:, 2:].T) < math.sin(math.radians(OWN_FIELD_DEG)))
        )
        ours, _ = box.at(float(entry["um"])).transfer(entering[own])
        count += int(own.sum())
        worst = max(worst, float(np.hypot(*(slopes_of(ours) - slopes_of(theirs[own])).T).max()))
    if not count:
        raise ValueError(f"{folder} has no ray of the file's own beam at {wavelengths_um}")
    return {"rays": count, "slope_worst": worst}


def entry_heights(launch: Launcher, points: np.ndarray, chief_mm: float) -> dict[str, float]:
    """How far up, down and across (mm) the rays at ``points`` enter, at surface 1, where the chief
    ray of the beam is at ``chief_mm``."""
    return {
        "x_max_mm": float(launch.radius_mm * points[:, 0].max()),
        "y_min_mm": float(chief_mm + launch.radius_mm * points[:, 1].min()),
        "y_max_mm": float(chief_mm + launch.radius_mm * points[:, 1].max()),
    }


def compare(bench: Bench, name: str, folder: Path, sweep: dict[str, Any]) -> dict[str, Any]:
    """Every field of a run that the bench has, on Zemax's own rays.

    Parameters
    ----------
    bench : Bench
        The design built from parts (``raycrafter_bench.build``).
    name : str
        The design's, which its samples go by.
    folder : pathlib.Path
        The run's system folder.
    sweep : dict
        The comparison of each program's own numbers (``compare_raycrafter.compare_fields``).

    Returns
    -------
    dict
        ``fields``: for each field at every wavelength, ``compare_field``'s numbers. At the primary
        wavelength also ``entry_worst_mm``, ``rim_rays`` and ``slope_worst``
        (``directions_from_the_rim``), ``ray_fan_worst_mm``,
        ``fan_points`` and ``fan_points_differ`` (the fan's points inside the edge of the stop, and
        how many get through in one program only), ``through_focus`` (``offset_mm``, ``zemax_mm``,
        ``raycrafter_mm``) and
        ``distortion_points`` (how far apart the chief rays' distortions are, percentage points).
        ``spots``, ``held_out`` and ``own_filling``: what the functions of those checks give.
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
    rim = zemax.rays_by(folder / RIM_FILE, "field")
    scans = {float(wavelengths[primary]): sweep["rms_spot_mm"]}
    scans |= {entry["wavelength_um"]: entry["rms_spot_mm"] for entry in sweep["other_wavelengths"]}
    angles = sweep["rms_spot_mm"]["field_deg"]
    first = next(i for i, field in enumerate(bench.state().fields) if not field.angle_deg)
    entries_mm: dict[float, dict[float, np.ndarray]] = {}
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
            pupil = np.column_stack([traced["px"], traced["py"]])
            at_stop = carried_to(points, pupil, even_stop()[0])
            entries_mm.setdefault(um, {})[angle] = at_stop * launch.radius_mm + launch.centre_mm
            if number == primary:
                slopes = zemax_rays_at_image(traced, description)[:, 2:]
                found |= directions_from_the_rim(launch, rim[row["field"]], traced, slopes)
                found |= with_zemaxs_curves(
                    (launch, points, traced), entering[row["field"]], folder, focus, row
                )
            results.append(found)
    return {
        "fields": results,
        "spots": spots_at_every_angle(bench, first, entries_mm, scans, angles),
        "held_out": held_out_directions(bench, name, list(scans)),
        "own_filling": own_filling(bench, first, scans, angles),
    }


def own_filling(
    bench: Bench, first: int, scans: dict[float, dict[str, list[float]]], angles: list[float]
) -> dict[str, Any]:
    """Whether RayCrafter's own RMS spots against field are those of a round beam, evenly filled where
    it enters, that turns about the first field's pivot: what the page says RayCrafter does.

    Returns
    -------
    dict
        ``spots``, how many are compared (every angle of the scan at every wavelength);
        ``worst_percent``, the largest difference; and ``trimmed_percent``, the largest share of this
        beam that the lens stops.
    """
    pupil, share = even_stop(CUT_RINGS, CUT_ARMS)
    worst, trimmed = [], []
    for um, scan in scans.items():
        for angle, reported in zip(angles, scan["raycrafter"], strict=True):
            light = Launcher(bench, first, um, swung_to_deg=angle)(pupil)
            lit = light["lit"]
            spot = area_rms_mm(*light["rays"][lit, :2].T, share[lit] / share[lit].sum())
            worst.append(100 * abs(reported / spot - 1))
            trimmed.append(100 * (1 - share[lit].sum()))
    return {
        "spots": len(worst),
        "worst_percent": float(max(worst)),
        "trimmed_percent": float(max(trimmed)),
    }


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
