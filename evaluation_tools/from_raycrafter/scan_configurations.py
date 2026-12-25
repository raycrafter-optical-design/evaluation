"""RayCrafter's scanned fields against Zemax's run of each configuration (raycrafter #387).

A scanning mirror part way along the path makes RayCrafter's fields: every input beam at every
scan position (``FieldInfo.scan_angles_deg``). The export writes it as one Zemax configuration
per scan position, in the order of RayCrafter's own scan points (raycrafter
``scanners.scan_points``), and saves the file in the configuration at rest.

So the comparison has two parts:

- ``as_exported`` (Zemax's file as saved) is compared with the bench with its scanning mirrors
  stopped (``put_scanners_at_rest``), whose fields are then its beams at rest, one for one with
  the file's fields; what depends on where a Gaussian beam ends is taken from the bench as
  saved, at its scan position at rest (``scanning_fields_at_rest``);
- ``as_exported_configurations`` (every configuration, ``from_zemax/zemax_configurations.py``)
  is compared configuration by configuration with RayCrafter's field at the same scan position
  (``compare_configurations``): the chief ray at the image (x and y), the RMS spot radius (or,
  with an afocal image space, the divergence of the leaving light), and the rays one by one at
  the pupil points both trace.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

import numpy as np
from raycrafter import Bench
from raycrafter.core import scanners
from raycrafter.core.state import BeamProfile

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter import folds, scanned_pupil
from evaluation_tools.from_raycrafter.blocked_rays import through
from evaluation_tools.from_raycrafter.image_rays import pair_ray_differences
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.zemax_settings import EACH_CONFIGURATION

ANGLE_TOLERANCE_DEG = 1e-9  # a beam's or scan's angle this near another is the same


def put_scanners_at_rest(bench: Bench) -> list[dict[str, Any]]:
    """Stop every scanning mirror of the bench, which leaves each at rest, so that the fields
    are the input beams at rest: the configuration the export saves the file in.

    Returns
    -------
    list of dict
        The scans stopped: the mirror's ``element`` index and its scan settings. Empty if the
        bench has no scanning mirror.

    Raises
    ------
    ValueError
        If a scan has an even number of angles: rest is then not a scan position, and the export
        saves the file at another one.
    """
    stopped = []
    for element in bench.elements:
        scan = getattr(element, "scan", None)
        if not scan:
            continue
        if scan["angle_count"] % 2 == 0:
            raise ValueError(
                f"element {element.index} scans {scan['angle_count']} angles: rest is not one of "
                "them, so the exported file is saved at another"
            )
        if any(element.index in each.element_indices for each in bench.instruments):
            # An instrument's elements change only through its inputs (the scanner relay,
            # raycrafter #366). Detaching it makes it a plain assembly; nothing moves.
            bench.detach_instrument(element.index)
        mirror = bench._tools.model.state.elements[element.index]
        if mirror.scan.part is not None:
            # A catalogue scanner's mirror scans whatever its settings (raycrafter refuses to stop
            # it): drop the part, keeping the plate, so that it stops as a plain scanning mirror.
            mirror.scan = dataclasses.replace(mirror.scan, part=None)
        bench.set_mirror_scan(element.index, scanning=False)
        stopped.append({"element": element.index, **scan})
    return stopped


def scanning_fields_at_rest(scanning: Bench, stopped: Bench) -> list[int] | None:
    """Which field of the bench as saved (scanning) is each field of the bench with its scanners
    stopped, where the two launch the same beam differently; None where they do not.

    A Gaussian beam has no edge of its own. RayCrafter launches one that meets a scanning mirror
    across the first face, or out to 1.5 of its 1/e^2 radii (``scanners.launch_window``), and
    leaves it to the apertures to cut it, as the export tells Zemax to (``scanned_pupil``). With
    the scanners stopped it is an ordinary beam, cut at its 1/e^2 radius. What depends on the
    edge of the light (wavefront, PSF, Strehl ratio, MTF) is therefore taken from the bench as
    saved, at its scan position at rest (evaluation #303). A uniform beam has the same edge in
    both, and so has light whose edge is the stop's (the fields fill the stop).

    Parameters
    ----------
    scanning, stopped : Bench
        The design as saved, and after ``put_scanners_at_rest``.

    Returns
    -------
    list of int or None
        For each field of ``stopped``, the index of the same beam at rest in ``scanning``.

    Raises
    ------
    ValueError
        If a beam has not exactly one field at rest in ``scanning``.
    """
    state = scanning.state()
    if state.beam_profile != BeamProfile.GAUSSIAN or all(
        scanners.launch_window(state, light) is None for light in state.fields
    ):
        return None

    def beam(field: Any) -> tuple[float, ...]:
        return (
            field.angle_deg,
            field.angle_x_deg,
            field.offset_mm,
            field.offset_x_mm,
            field.vergence_dioptres,
            field.wavelength_nm,
        )

    at_rest = [
        field
        for field in scanning.fields
        if field.scan_angles_deg and np.allclose(field.scan_angles_deg, 0.0)
    ]
    found = []
    for field in stopped.fields:
        same = [each.index for each in at_rest if np.allclose(beam(each), beam(field))]
        if len(same) != 1:
            raise ValueError(f"{len(same)} fields at rest are the beam of field {field.index}")
        found.append(same[0])
    return found


def matching_field(bench: Bench, point: tuple[float, ...], row: dict[str, Any]) -> int | str:
    """The index of RayCrafter's field at a scan position (``point``) whose beam is Zemax's field
    of ``row`` (its angles ``field_x_deg`` and ``field_y_deg``), or why there is none: the text of
    a problem if there is not exactly one such field."""
    found = [
        field.index
        for field in bench.fields
        if np.allclose(field.scan_angles_deg, point, atol=ANGLE_TOLERANCE_DEG)
        and abs(field.angle_deg - row["field_y_deg"]) < ANGLE_TOLERANCE_DEG
        and abs(field.angle_x_deg - row["field_x_deg"]) < ANGLE_TOLERANCE_DEG
    ]
    if len(found) != 1:
        return (
            f"{len(found)} of RayCrafter's fields are at scan position {point} with the beam of "
            f"Zemax's field {row['field']} ({row['field_x_deg']}, {row['field_y_deg']} deg)"
        )
    return found[0]


def compare_configurations(design_dir: Path, project: Path, rings: int) -> list[dict[str, Any]]:
    """Each configuration of Zemax's run against RayCrafter's field at the same scan position.

    Parameters
    ----------
    design_dir : pathlib.Path
        A design whose Zemax run has ``as_exported_configurations``.
    project : pathlib.Path
        Its ``.raycrafter`` bench, loaded as it is (scanning).
    rings : int
        The hexapolar rings of Zemax's ray trace, so that ray ``i`` is RayCrafter's pattern
        point ``i``.

    Returns
    -------
    list of dict
        One entry per configuration and field: ``configuration``, ``scan_angles_deg``,
        ``field``, ``chief_x_mm`` and ``chief_y_mm`` and ``rms_spot_mm`` (each
        ``{"zemax", "raycrafter"}``), ``rays_paired``, ``rays_stopped`` and, where rays were
        paired, ``rays_compared``, ``ray_position_worst_difference_mm`` and
        ``ray_slope_worst_difference``. Empty if Zemax was not run on each configuration.

        With an afocal image space (light leaving collimated, as behind a scanner relay and a
        scan and tube lens) Zemax's rays end on its exit pupil and are carried on to the image
        surface (``compare_zemax.rays_on_image``), and its RMS spot radius is an angle: the
        entry has ``divergence_urad`` (RayCrafter's ``Bench.collimation``, as ``compare_zemax``
        compares it) instead of ``rms_spot_mm``. Zemax's is then the angle to the beam's own
        direction (``afocal_spot_stretch``), with its afocal spot radius as it gives it in
        ``zemax_afocal_spot_urad``.

        What cannot be compared is an entry with a ``problem`` (the reason) instead, which the
        page shows as a Fail row: the whole run, if it has another number of configurations
        than RayCrafter has scan positions; one configuration and field, if RayCrafter has no
        one field to match it or Zemax traced no rays there.
    """
    # Imported here: ``compare_zemax`` calls this module.
    from evaluation_tools.from_raycrafter.compare_zemax import geometric_slopes, rays_on_image

    folder = zemax.reference_folder(design_dir) / EACH_CONFIGURATION
    if not (folder / "configurations.csv").exists():
        return []
    system = load_json(folder / "system.json")
    afocal = bool(system["afocal_image_space"])
    numbers = zemax.read_table(folder / "configurations.csv")
    rays = rays_by_configuration_and_field(folder / "rays_at_image.csv")
    bench = Bench(empty=True)
    bench.load_project(project)
    points = scanners.scan_points(bench.state())
    found = {int(row["configuration"]) for row in numbers}
    if found != set(range(1, len(points) + 1)):
        return [
            {
                "problem": f"Zemax ran configurations {sorted(found)}; RayCrafter has "
                f"{len(points)} scan positions"
            }
        ]
    parity = folds.parity(system)  # of Zemax's z at the image
    spots = bench.spots(rings=rings)
    chiefs = bench.summary().chief_ray_image_mm
    entries = []
    for row in numbers:
        configuration, field = int(row["configuration"]), int(row["field"])
        point = tuple(points[configuration - 1])
        index = matching_field(bench, point, row)
        if isinstance(index, str) or (configuration, field) not in rays:
            problem = index if isinstance(index, str) else "Zemax traced no rays"
            entries.append({"configuration": configuration, "field": field, "problem": problem})
            continue
        traced = rays[(configuration, field)]
        x, y = rays_on_image(traced, afocal)
        slope_x, slope_y = geometric_slopes(traced, system)
        theirs = np.column_stack([x, y, parity * slope_x, parity * slope_y])
        # Where RayCrafter's pupil is not Zemax's (a Gaussian beam on a scanner): at Zemax's points.
        at_points = scanned_pupil.rays_at_zemax_points(bench, index, system, traced)
        if at_points is None:
            paired = pair_ray_differences(spots[index], theirs, through(traced), rings)
            if not paired["paired"] and "reason" not in paired:
                # RayCrafter has refitted its spot to the opening an aperture leaves (a scan
                # position where the mirror plate or a box cuts the beam), so its points are no
                # longer Zemax's grid: launch its rays at Zemax's own points instead.
                at_points = scanned_pupil.rays_at_zemax_points(
                    bench, index, system, traced, even_if_same=True
                )
                if at_points is not None:
                    paired = scanned_pupil.pair_at_zemax_points(at_points, theirs, through(traced))
        else:
            paired = scanned_pupil.pair_at_zemax_points(at_points, theirs, through(traced))
        entry: dict[str, Any] = {
            "configuration": configuration,
            "scan_angles_deg": list(point),
            "field": row["field_y_deg"],
            "chief_x_mm": {"zemax": row["chief_x_mm"], "raycrafter": float(chiefs[index][0])},
            "chief_y_mm": {"zemax": row["chief_y_mm"], "raycrafter": float(chiefs[index][1])},
            "rays_paired": paired["paired"],
            "rays_stopped": {
                **paired["stopped"],
                "zemax_all_traced": int((~through(traced)).sum()),
            },
        }
        if afocal:  # Zemax's RMS spot radius is then an angle, in mrad
            spot_urad = 1000 * row["rms_spot_centroid_afocal_units"]
            entry["divergence_urad"] = {
                "zemax": spot_urad / afocal_spot_stretch(traced),
                "raycrafter": bench.collimation(index).divergence_urad,
            }
            entry["zemax_afocal_spot_urad"] = spot_urad
        else:
            entry["rms_spot_mm"] = {
                "zemax": row["rms_spot_centroid_mm"],
                "raycrafter": spots[index].rms_radius,
            }
        if paired.get("compared"):
            entry["rays_compared"] = paired["compared"]
            entry["ray_position_worst_difference_mm"] = paired["position_worst_mm"]
            entry["ray_slope_worst_difference"] = paired["slope_worst"]
        entries.append(entry)
    return entries


def afocal_spot_stretch(rays: dict[str, np.ndarray]) -> float:
    """How much larger Zemax's afocal RMS spot radius is than the RMS angle of the same rays to
    their mean direction (raycrafter #500).

    Zemax measures the spread of a beam leaving at an angle to the axis across a flat surface
    square to the axis, which stretches it by 1 / cos(angle) in the plane of the tilt: by 0.8 % in
    all at 10 degrees, and not at all along the axis. RayCrafter gives the angle itself. The ratio
    comes from Zemax's own rays, so Zemax's number keeps its own weighting of the pupil.

    Parameters
    ----------
    rays : dict of numpy.ndarray
        The columns of one field's rays (``zemax_reference.RAY_COLUMNS``).

    Returns
    -------
    float
        At least 1; 1 for a beam along the axis or one with no spread.
    """
    kept = through(rays)
    directions = np.column_stack([rays[name][kept] for name in "LMN"])
    mean = directions.mean(axis=0)
    mean /= np.linalg.norm(mean)
    sideways = float(np.hypot(mean[0], mean[1]))
    if sideways < 1e-12:
        return 1.0
    across = np.array([-mean[1], mean[0], 0.0]) / sideways  # square to the tilt's plane
    in_tilt = np.cross(across, mean)
    spread_across = float(np.mean((directions @ across) ** 2))
    spread_in_tilt = float(np.mean((directions @ in_tilt) ** 2))
    spread = spread_across + spread_in_tilt
    if spread <= 0.0:
        return 1.0
    return float(np.sqrt((spread_across + spread_in_tilt / mean[2] ** 2) / spread))


def rays_by_configuration_and_field(path: Path) -> dict[tuple[int, int], dict[str, np.ndarray]]:
    """The rays of a ``rays_at_image.csv`` of every configuration, for each (configuration,
    field)."""
    groups: dict[tuple[int, int], list[dict[str, float]]] = {}
    for row in zemax.read_table(path):
        groups.setdefault((int(row["configuration"]), int(row["field"])), []).append(row)
    return {
        key: {name: zemax.column(rows, name) for name in zemax.RAY_COLUMNS}
        for key, rows in groups.items()
    }
