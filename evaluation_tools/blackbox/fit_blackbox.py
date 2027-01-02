"""Fit the surrogate of a sampled black box, write its file and report the error.

Run on any computer::

    uv run python -m evaluation_tools.blackbox.fit_blackbox <samples> <probe.json> <output.json>
    ... --transfer-order 8     # this polynomial order, not the lowest that will do

``<samples>`` is the folder ``sample_blackbox.py`` wrote for the lens (or the folder of its band
folders, ``visible/`` and ``infrared/``, which are merged) and ``<probe.json>`` what
``probe_blackbox.py`` wrote for the same archive, from which the length of the box is taken. The
errors are measured on the sampled test rays, which take no part in the fit.

It ends with a verdict (``acceptance``): the worst errors against the limits of evaluation #33,
and the exit status is 1 if one is over. Whether the wavelengths are interpolated as one band or
as separate bands (``choose_interpolation``) is chosen from the leave-one-out error.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np
from scipy.spatial import cKDTree

from evaluation_tools.blackbox.box_groups import black_box_surfaces
from evaluation_tools.blackbox.pupil import entrance_pupil_radius_mm
from evaluation_tools.blackbox.ray_transfer import Clipping, Invariants, RayTransfer
from evaluation_tools.blackbox.surrogate_file import (
    INTERPOLATION_FEWEST,
    INTERPOLATION_POWERS,
    INTERPOLATION_POWERS_WIDE,
    Band,
    Surrogate,
    Wavelength,
    interpolate,
)

# The polynomial order of the transfer is the lowest of these whose worst held-out path error, in
# the part of the domain the lens file itself uses, is at most ``PATH_TARGET_WAVES`` at every
# wavelength (``choose_order``). Order 7 was found enough for the Thorlabs boxes (evaluation #29:
# more than ten times inside the ray tolerance; their path errors are 1e-7 to 4e-5 waves). Cousa
# (NA 0.5, a 20 mm pupil) has 0.010 waves at order 7, 0.0008 at order 9 and 0.00005 at order 11.
# The target, 0.001 waves, is 1/10 of the match limit of evaluation #33 (0.01 waves) and 25 times
# the worst Thorlabs error, so it moves none of them off order 7 and is well inside the
# tolerance for what is compared (RMS wavefront, Strehl: a path error of 0.001 waves is a Strehl
# change of about 4e-5). The cap keeps the file from growing without limit: if the largest order
# does not reach the target the fit stops with an error.
TRANSFER_ORDERS = (7, 9, 11, 13)
PATH_TARGET_WAVES = 1e-3
# The order chosen so, over a wider domain than the fit in use, is up to 2.3 times as far off
# (RMS) as that fit inside its own range, although far within the limits. ``--transfer-order`` then asks for a
# higher one (log 2026-12-26).
#
# The clipping polynomial's order. Of 4 to 8, on five lenses sampled wider in December 2026 and
# with the edge of the domain labelled (``edge_rays``), 7 and 8 had the fewest test rays wrongly
# passed or blocked (280 and 270; 343 at 4), and 7 passed fewer stray rays in the corners (3, not 10).
CLIPPING_ORDER = 7
# The edge of the domain is labelled on this grid (points in radius or field, and in the angle
# between them), where all of this many nearest sampled rays agree
EDGE_GRID = (21, 31)
EDGE_NEIGHBOURS = 8
# Spread allowed in the box's length as worked out from different rays
LENGTH_TOLERANCE_MM = 1e-8
PROVENANCE = "vendor-bbl-derived"
DESIGNS = Path(__file__).resolve().parents[2] / "designs" / "blackbox"
# What a surrogate must meet to be taken (evaluation #33: rays within 0.1 um of Zemax's, wave
# metrics within 0.01 waves), in the whole sampled domain, in the leave-one-out interpolation and
# against Zemax's own reference rays
IMAGE_LIMIT_MM = 1e-4
PATH_LIMIT_WAVES = 1e-2
# The share (%) of rays that the fit may wrongly pass or stop at a field where the lens cuts the beam.
# The fitted edge is a smooth curve through scattered rays, so a few rays beside it always fall on the
# wrong side (at most 0.28 % in nine fits of seven lenses). The limit is there to fail a fit whose edge
# is somewhere else altogether. whitebox-maker has the same limit, over all its wide fields together.
RIM_LIMIT_PERCENT = 2.0


def own_field_angles_deg(info: dict[str, Any]) -> list[float]:
    """The angles to the axis (degrees) of the lens file's own fields, as Zemax traced them.

    ``settings_as_authored`` has them only where the vendor's file gives angles and the sampler
    left them alone. ``field_angles_deg`` has them where the file gives image heights (TL200-2P2)
    or its scan is in mirrors that the sampler removed (FTH100-1064). The FTH100-1064 samples of
    2026-12-18 were made before the sampler recorded the latter, so for them the angles are read
    where the sampler took them from: ``own_fields`` of the design's settings.

    Raises
    ------
    ValueError
        If the fields are not angles and the samples do not say which angles were used.
    """
    if info.get("field_angles_deg"):
        return [abs(float(angle)) for angle in info["field_angles_deg"]]
    if info.get("unfolded_before_box"):
        settings_file = DESIGNS / info["name"] / "zemax_analyses.json"
        settings = json.loads(settings_file.read_text(encoding="utf-8"))
        return [abs(float(angle)) for angle in settings["own_fields"]["fields_y"]]
    authored = info["settings_as_authored"]
    if "Angle" not in str(authored.get("field_type", "Angle")):
        raise ValueError(f"no angles recorded for fields of type {authored['field_type']}")
    return [math.hypot(field["x"], field["y"]) for field in authored["fields"]]


def band_folders(samples: Path) -> list[Path]:
    """The folders of a lens's band runs inside ``samples`` (each with an ``info.json``); empty
    if ``samples`` is itself one run."""
    return sorted(p for p in samples.iterdir() if p.is_dir() and (p / "info.json").exists())


def load_samples(samples: Path) -> tuple[dict[str, Any], Any]:
    """The ``info.json`` and the sampled arrays of a lens: one run, or its band runs merged.

    Band folders (``samples/<band>/``) win over an ``info.json`` of the folder itself, which may
    be an older run. Their wavelengths are put in order and numbered from 1, as in one run
    (``w<number>_...``, ``reference_w<number>_f<field>_...``). The info gains ``bands``: each
    run's name and shortest and longest wavelength.

    Raises
    ------
    ValueError
        If a run failed or its samples are missing, the runs are not of the same lens, domain
        and rays, or two runs have the same wavelength.
    """
    folders = band_folders(samples)
    if not folders:
        return json.loads((samples / "info.json").read_text(encoding="utf-8")), np.load(
            samples / "samples.npz"
        )
    runs = []
    for folder in folders:
        info = json.loads((folder / "info.json").read_text(encoding="utf-8"))
        if "failed" in info or not (folder / "samples.npz").exists():
            raise ValueError(f"{folder}: this run failed: {info.get('failed', 'no samples.npz')}")
        runs.append((folder.name, info, np.load(folder / "samples.npz")))

    first = runs[0][1]
    for name, info, data in runs[1:]:
        for key in ("archive", "domain", "surfaces", "box_surface", "settings_as_authored"):
            if info[key] != first[key]:
                raise ValueError(f"band {name} differs from {runs[0][0]} in {key!r}")
        same = np.array_equal(
            data["w1_fit_normalised"], runs[0][2]["w1_fit_normalised"], equal_nan=True
        )
        if not same:
            raise ValueError(f"band {name} was sampled with other rays than {runs[0][0]}")

    ordered = sorted(
        (entry["um"], index, entry["number"])
        for index, (_name, info, _data) in enumerate(runs)
        for entry in info["wavelengths"]
    )
    if any(b[0] - a[0] < 1e-6 for a, b in zip(ordered, ordered[1:])):
        raise ValueError(f"two bands both have a wavelength: {[um for um, _, _ in ordered]}")
    renumbered = {(index, old): new for new, (_um, index, old) in enumerate(ordered, start=1)}

    pattern = re.compile(r"^(w|reference_w|reference_wide_w)(\d+)(_.*)$")
    arrays: dict[str, np.ndarray] = {"reference_pupil": runs[0][2]["reference_pupil"]}
    for index, (_name, _info, data) in enumerate(runs):
        for key in data.files:
            found = pattern.match(key)
            if found:
                new = renumbered[(index, int(found.group(2)))]
                arrays[f"{found.group(1)}{new}{found.group(3)}"] = data[key]
    wavelengths = [
        {**entry, "number": renumbered[(index, entry["number"])]}
        for index, (_name, info, _data) in enumerate(runs)
        for entry in info["wavelengths"]
    ]

    def merged_rows(kind: str) -> list[dict[str, Any]]:
        rows = [
            {**row, "wavelength": renumbered[(index, row["wavelength"])]}
            for index, (_name, info, _data) in enumerate(runs)
            for row in info.get(kind, [])
        ]
        return sorted(rows, key=lambda row: (row["wavelength"], row["field"]))

    merged = {
        **first,
        "wavelengths": sorted(wavelengths, key=lambda entry: entry["number"]),
        "reference": merged_rows("reference"),
        **({"reference_wide": merged_rows("reference_wide")} if "reference_wide" in first else {}),
        "bands": sorted(
            (
                {
                    "name": name,
                    "low_um": min(w["um"] for w in info["wavelengths"]),
                    "high_um": max(w["um"] for w in info["wavelengths"]),
                }
                for name, info, _data in runs
            ),
            key=lambda band: band["low_um"],
        ),
        "wavelength_fall_back": {
            name: corrected_fall_back(info["wavelength_fall_back"])
            for name, info, _data in runs
            if "wavelength_fall_back" in info
        },
    }
    return merged, arrays


def corrected_fall_back(fall_back: dict[str, Any]) -> dict[str, Any]:
    """``wavelength_fall_back`` of a run, with ``refused_um`` the wavelengths that were dropped.

    A run made before sample_blackbox tested each wavelength on its own listed every wavelength
    of the band as refused (Cousa, visible: all 16, though all but 0.40 um were traced), as the
    box gave an error at all of them while one was out of its range. What it refused on its own
    is what was dropped.
    """
    return {**fall_back, "refused_um": list(fall_back["dropped_um"])}


def box_length_mm(probe: dict[str, Any]) -> float:
    """The distance along the axis from the box surface to the surface after it; where several
    boxes are one lens (``boxes_as_one.py``), from the first to the surface after the last.

    Zemax does not give the thickness of a black box. At the box surface its trace gives the
    emerging ray referred to that surface's own plane, and at the next surface the same line
    further on, so the distance between the two planes follows from the two heights.
    """
    found = probe["found"]
    first, last = found.get("box span") or (found["box surface"],) * 2
    if first == last:
        return one_box_length_mm(probe, first)
    return sum(
        one_box_length_mm(probe, row["surface"])
        if row["surface"] in black_box_surfaces(found["surfaces"])
        else float(row["thickness"])
        for row in found["surfaces"][first : last + 1]
    )


def one_box_length_mm(probe: dict[str, Any], box: int) -> float:
    """``box_length_mm`` of the one black box on surface ``box``."""
    traces = probe["found"]["ray agreement"]["by_field_and_pupil"]
    lengths = [
        (b["y"] - a["y"]) * a["n"] / a["m"]
        for a, b in zip(traces[str(box)], traces[str(box + 1)])
        if a["error"] == 0 and b["error"] == 0 and abs(a["m"]) > 1e-3
    ]
    if not lengths or max(lengths) - min(lengths) > LENGTH_TOLERANCE_MM:
        raise ValueError(f"the rays do not agree on the length of the box: {lengths}")
    return float(np.median(lengths))


def geometry(info: dict[str, Any], probe: dict[str, Any]) -> dict[str, float]:
    """Axial positions, measured from the input plane (surface 1)."""
    surfaces, box = info["surfaces"], info["box_surface"]
    front = sum(surfaces[i]["thickness"] for i in range(1, box))
    output = front + box_length_mm(probe)
    image = output + surfaces[info["output_surface"]]["thickness"]
    return {"lens_front_z_mm": front, "output_plane_z_mm": output, "image_z_mm": image}


def sampled_rays(data: Any, wave: int, name: str) -> tuple[np.ndarray, ...]:
    """Input rays (n, 4), output rays (n, 4), path (n,) and which were blocked (n,).

    The input ray of a blocked sample is not among Zemax's results, so it is rebuilt from the
    normalised coordinates it was launched with (``launched``). A ray is blocked if Zemax could
    not trace it or if a surface aperture vignetted it (``zemax_blocked``).
    """
    prefix = f"w{wave}_{name}_"
    columns = [0, 1, 3, 4]  # x, y, l, m of x, y, z, l, m, n
    return (
        data[prefix + "input"][:, columns],
        data[prefix + "output"][:, columns],
        data[prefix + "path_mm"],
        zemax_blocked(data, prefix),
    )


def zemax_blocked(data: Any, prefix: str) -> np.ndarray:
    """Which of Zemax's rays (``<prefix>error``, ``<prefix>vignette``) did not get through.

    Zemax's batch trace gives a ray that a surface aperture vignettes error 0 and the number of
    that surface as its vignette code, so both are needed. (In the three Thorlabs files every
    blocked ray had error 6 and none was vignetted, but another file may differ.)
    """
    return (data[prefix + "error"] != 0) | (data[prefix + "vignette"] != 0)


def blocked_by_box(data: Any, prefix: str, output_surface: int | None) -> np.ndarray:
    """``zemax_blocked``, without the rays vignetted at a surface behind ``output_surface`` (the
    box's output plane), which the box let through. None: no surface is known to be behind it."""
    blocked = zemax_blocked(data, prefix)
    if output_surface is None:
        return blocked
    behind = (data[prefix + "error"] == 0) & (data[prefix + "vignette"] > output_surface)
    return blocked & ~behind


def launched(normalised: np.ndarray, radius_mm: float, largest_deg: float) -> np.ndarray:
    """The input rays (n, 4) of normalised coordinates (n, 4: hx, hy, px, py).

    Zemax's field angles: ``l / n = tan(hx * largest)`` and ``m / n = tan(hy * largest)``.
    ``fit_wavelength`` checks this against every ray Zemax did return.
    """
    tangent = np.tan(normalised[:, :2] * math.radians(largest_deg))
    cos_z = 1.0 / np.sqrt(1.0 + (tangent**2).sum(1))
    return np.column_stack([radius_mm * normalised[:, 2:], tangent * cos_z[:, None]])


def largest(values: np.ndarray) -> float:
    """The largest of ``values``, or 0 if there are none (no ray traced by both: the count of
    rays compared is reported beside it)."""
    return float(values.max()) if values.size else 0.0


def root_mean_square(values: np.ndarray) -> float:
    """The root mean square of ``values``, or 0 if there are none."""
    return float(np.sqrt(np.mean(values**2))) if values.size else 0.0


def errors(
    entry: Wavelength, rays: tuple[np.ndarray, ...], to_image_mm: float, own: np.ndarray
) -> dict[str, Any]:
    """How far the surrogate is from Zemax on the test rays."""
    inputs, out, path_mm, blocked = rays
    traced = ~blocked

    def at_image(r: np.ndarray) -> np.ndarray:
        return r[:, :2] + to_image_mm * r[:, 2:] / np.sqrt(1.0 - (r[:, 2:] ** 2).sum(1))[:, None]

    model_out, model_path = entry.transfer(inputs[traced])
    miss = np.linalg.norm(at_image(model_out) - at_image(out[traced]), axis=1)
    waves = (model_path - path_mm[traced]) / (entry.um * 1e-3)
    wrong = entry.clipping.blocked(inputs) != blocked
    result = {}
    for region, chosen in (("sampled", np.ones(len(inputs), bool)), ("lens_file", own)):
        within = chosen[traced]
        result[region] = {
            "rays": int(chosen.sum()),
            "rays_compared": int(within.sum()),
            "image_rms_mm": root_mean_square(miss[within]),
            "image_max_mm": largest(miss[within]),
            "path_rms_waves": root_mean_square(waves[within]),
            "path_max_waves": largest(np.abs(waves[within])),
            "rays_blocked": int(blocked[chosen].sum()),
            "rays_wrongly_passed_or_blocked": int(wrong[chosen].sum()),
        }
    return result


def edge_rays(
    invariants: Invariants, inputs: np.ndarray, blocked: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Rays (n, 4) on the edge of the domain, and whether the lens blocks each: as the sampled
    rays ``inputs`` nearest to it are, where they all agree (the others are left out).

    Few random rays fall in the corners of the domain (the widest beam at the steepest angle),
    so there the clipping polynomial was free to turn back and pass light that every ray around
    it says is stopped (Cousa: rays 28 mm off the axis on the output plane of a 14 mm lens).
    They take part in the fit of the clipping only: Zemax did not trace them.
    """
    along, around_axis = EDGE_GRID
    fraction = np.linspace(0.0, 1.0, along)
    # By symmetry the point can stay on the x axis, with the direction going half way round
    grid = np.meshgrid(fraction, fraction, np.linspace(0.0, np.pi, around_axis))
    radius, sine, angle = (values.ravel() for values in grid)
    on_edge = (radius == 1.0) | (sine == 1.0) | (angle == 0.0) | (angle == np.pi)
    radius, sine, angle = radius[on_edge], sine[on_edge], angle[on_edge]
    edge = np.column_stack(
        [
            radius * invariants.radius_mm,
            np.zeros_like(radius),
            sine * np.cos(angle) * invariants.sine,
            sine * np.sin(angle) * invariants.sine,
        ]
    )
    sampled = cKDTree(invariants.scaled(inputs)[2])
    nearest = sampled.query(invariants.scaled(edge)[2], k=EDGE_NEIGHBOURS)[1]
    blocked_near = blocked[nearest]
    agreed = blocked_near.all(1) | ~blocked_near.any(1)
    return edge[agreed], blocked_near[agreed, 0]


def launched_for(data: Any, info: dict[str, Any], wave: int, name: str) -> np.ndarray:
    """``launched`` for one set of a lens's samples."""
    domain = info["domain"]
    normalised = data[f"w{wave}_{name}_normalised"]
    return launched(normalised, domain["pupil_radius_mm"], domain["largest_field_deg"])


def fit_wavelength(
    data: Any,
    wave: int,
    um: float,
    invariants: Invariants,
    info: dict[str, Any],
    order: int,
) -> Wavelength:
    """Fit one wavelength with a transfer of polynomial order ``order``, and measure it on the
    test rays."""
    sets = {}
    for name in ("fit", "test"):
        inputs, out, path_mm, blocked = sampled_rays(data, wave, name)
        rebuilt = launched_for(data, info, wave, name)
        if np.abs(rebuilt[~blocked] - inputs[~blocked]).max() > 1e-9:
            raise ValueError("the rays Zemax launched are not those the coordinates describe")
        sets[name] = (rebuilt, out, path_mm, blocked)

    inputs, out, path_mm, blocked = sets["fit"]
    transfer = RayTransfer(invariants, order)
    transfer.fit(inputs[~blocked], out[~blocked], path_mm[~blocked])
    clipping = Clipping(invariants, CLIPPING_ORDER)
    edge, edge_blocked = edge_rays(invariants, inputs, blocked)
    clipping.fit(np.vstack([inputs, edge]), np.concatenate([blocked, edge_blocked]))

    authored = info["settings_as_authored"]
    own_radius = entrance_pupil_radius_mm(authored, info["surfaces"])
    own_sine = math.sin(math.radians(max(own_field_angles_deg(info))))
    test = sets["test"][0]
    own = (np.hypot(test[:, 0], test[:, 1]) <= own_radius) & (
        np.hypot(test[:, 2], test[:, 3]) <= own_sine
    )
    entry = Wavelength(um, transfer, clipping, {})
    to_image_mm = info["surfaces"][info["output_surface"]]["thickness"]
    entry.fit_error = errors(entry, sets["test"], to_image_mm, own)
    return entry


def held_out_error(
    surrogate: Surrogate,
    info: dict[str, Any],
    data: Any,
    held: Wavelength,
    members: list[Wavelength],
    powers: tuple[int, ...],
) -> dict[str, Any]:
    """The error at ``held``, a wavelength of ``members``, interpolated from the others of
    ``members`` with ``powers`` and measured on its sampled test rays (``errors``)."""
    to_image_mm = surrogate.image_z_mm - surrogate.output_plane_z_mm
    number = {entry["um"]: entry["number"] for entry in info["wavelengths"]}[held.um]
    others = [w for w in members if w is not held]
    _, out, path_mm, blocked = sampled_rays(data, number, "test")
    rays = (launched_for(data, info, number, "test"), out, path_mm, blocked)
    everywhere = np.ones(len(blocked), bool)
    return errors(interpolate(others, held.um, powers), rays, to_image_mm, everywhere)["sampled"]


def leave_one_out(surrogate: Surrogate, info: dict[str, Any], data: Any) -> dict[str, Any]:
    """The worst error at any wavelength, interpolated with it left out of its band (the two end
    ones of a band are not left out, as that would be extrapolation).

    Returns ``image_max_mm`` and ``path_max_waves`` over every band, and ``by_band``: the same
    for each band (one band, ``all``, if the surrogate has none).
    """
    groups = (
        [("all", surrogate.wavelengths, INTERPOLATION_POWERS)]
        if surrogate.bands is None
        else [
            (f"{band.low_um:g} to {band.high_um:g} um", inside, band.powers)
            for band in surrogate.bands
            for inside in [[w for w in surrogate.wavelengths if band.holds(w.um)]]
        ]
    )
    everything = {"image_max_mm": 0.0, "path_max_waves": 0.0}
    by_band = {}
    for label, members, powers in groups:
        worst = {"image_max_mm": 0.0, "path_max_waves": 0.0}
        for held in members[1:-1]:
            found = held_out_error(surrogate, info, data, held, members, powers)
            worst = {key: max(value, found[key]) for key, value in worst.items()}
        by_band[label] = worst | {"wavelengths": len(members)}
        everything = {key: max(value, worst[key]) for key, value in everything.items()}
    return everything | {"by_band": by_band}


def band_edges(surrogate: Surrogate) -> list[tuple[Band, Band]]:
    """The pairs of neighbouring bands that share a wavelength: the upper band's first one is
    the lower band's last."""
    pairs = zip(surrogate.bands or [], (surrogate.bands or [])[1:])
    return [(lower, upper) for lower, upper in pairs if upper.low_um <= lower.high_um]


def bridge_check(surrogate: Surrogate, info: dict[str, Any], data: Any) -> list[dict[str, Any]]:
    """Whether a wavelength just across a band edge can be trusted, and whether the bands agree.

    One entry for each edge shared by two bands (``band_edges``). ``leave_one_out`` is the error
    at the first wavelength above the edge when it is left out and interpolated in the upper band
    from the edge wavelength and the ones above it (Cousa: 0.80 um from 0.78 and 0.8155 um up):
    a wider span than any wavelength between the edge and it is interpolated across (it is
    also among the band's own ``leave_one_out``, reported here for the edge). ``agreement`` is
    how far the two bands' interpolations are from each other at the edge wavelength on its test
    rays (image position at the image plane, and optical path): the step a sweep through the
    edge would show.
    """
    to_image_mm = surrogate.image_z_mm - surrogate.output_plane_z_mm
    number = {entry["um"]: entry["number"] for entry in info["wavelengths"]}
    checks = []
    for lower, upper in band_edges(surrogate):
        in_lower = [w for w in surrogate.wavelengths if lower.holds(w.um)]
        in_upper = [w for w in surrogate.wavelengths if upper.holds(w.um)]
        edge_um, first_above = in_upper[0].um, in_upper[1]
        held = held_out_error(surrogate, info, data, first_above, in_upper, upper.powers)

        inputs = launched_for(data, info, number[edge_um], "test")
        _, _, _, blocked = sampled_rays(data, number[edge_um], "test")
        traced = inputs[~blocked]
        positions, paths = [], []
        for band, members in ((lower, in_lower), (upper, in_upper)):
            rays, path_mm = interpolate(members, edge_um, band.powers).transfer(traced)
            image = (
                rays[:, :2]
                + to_image_mm * rays[:, 2:] / np.sqrt(1.0 - (rays[:, 2:] ** 2).sum(1))[:, None]
            )
            positions.append(image)
            paths.append(path_mm)
        checks.append(
            {
                "edge_um": edge_um,
                "left_out_um": first_above.um,
                "leave_one_out": {k: held[k] for k in ("image_max_mm", "path_max_waves")},
                "agreement": {
                    "rays": int(len(traced)),
                    "image_max_mm": float(
                        np.linalg.norm(positions[0] - positions[1], axis=1).max()
                    ),
                    "path_max_waves": float(np.abs(paths[0] - paths[1]).max() / (edge_um * 1e-3)),
                },
            }
        )
    return checks


def within_limits(error: dict[str, float]) -> bool:
    """Whether an error (``image_max_mm``, ``path_max_waves``) is within ``IMAGE_LIMIT_MM`` and
    ``PATH_LIMIT_WAVES``."""
    return error["image_max_mm"] <= IMAGE_LIMIT_MM and error["path_max_waves"] <= PATH_LIMIT_WAVES


def choose_interpolation(
    surrogate: Surrogate, info: dict[str, Any], data: Any
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Set how ``surrogate`` is interpolated in wavelength, from the leave-one-out error, and
    return that error and what was tried.

    One band of every wavelength with the file's usual powers (what RayCrafter reads today) is
    taken if its leave-one-out error is within the limits. If not, and the samples came from
    more than one run (``info["bands"]``), each run is a band of its own, interpolated on its
    own, with the usual powers or, if those are not enough, ``INTERPOLATION_POWERS_WIDE`` (the
    lower error is kept). The bands meet at a shared wavelength, the last of the run below, so
    that no wavelength between the runs is left out (``bridge_check`` tests it). The dispersion
    of a glass is steeper in the blue, and 8 powers cannot follow a dense flint across 0.40 to
    1.30 um (``tests/test_unit/test_blackbox_bands.py``).
    """
    tried: dict[str, Any] = {}
    surrogate.bands = None
    single = leave_one_out(surrogate, info, data)
    tried["one band"] = {k: v for k, v in single.items() if k != "by_band"}
    if within_limits(single) or len(info.get("bands", [])) < 2:
        return single, tried

    chosen: list[Band] = []
    for run in sorted(info["bands"], key=lambda run: run["low_um"]):  # from the shortest
        # The bands meet with no gap: a band starts at the last wavelength of the band below it
        # (Cousa: the infrared band at the visible run's 0.78 um), so that a wavelength between
        # the runs is interpolated from samples on both sides
        low_um = chosen[-1].high_um if chosen else run["low_um"]
        best = None
        for label, powers in (
            ("usual powers", INTERPOLATION_POWERS),
            ("wide powers", INTERPOLATION_POWERS_WIDE),
        ):
            surrogate.bands = [*chosen, Band(low_um, run["high_um"], powers)]
            found = leave_one_out(surrogate, info, data)["by_band"]
            error = list(found.values())[-1]
            tried[f"band {run['name']}, {label}"] = error
            if best is None or error["path_max_waves"] < best[1]["path_max_waves"]:
                best = (powers, error)
            if within_limits(error):
                break
        chosen.append(Band(low_um, run["high_um"], best[0]))
    surrogate.bands = chosen
    return leave_one_out(surrogate, info, data), tried


def worst(values: Iterable[float]) -> float:
    """The largest value; NaN if any is."""
    return float(np.max(np.fromiter(values, dtype=float)))


def rim_percent(error: dict[str, Any]) -> float:
    """The share (%) of an error's rays that the fit wrongly passed or stopped."""
    if not error.get("rays"):
        return 0.0
    return 100.0 * error["rays_wrongly_passed_or_blocked"] / error["rays"]


def acceptance(surrogate: Surrogate) -> list[dict[str, Any]]:
    """The worst errors of a fitted surrogate against the limits (``IMAGE_LIMIT_MM``,
    ``PATH_LIMIT_WAVES``), as rows ``name``, ``value``, ``limit`` and ``ok``.

    The rows: every wavelength's error on the held-out rays of the whole sampled domain, the
    leave-one-out error of interpolating, and Zemax's own reference rays at the file's pupil and
    fields (the image within the limit, and no ray wrongly blocked where the lens passes the whole
    beam). At the wide fields, and at those of the file's own where the lens cuts the beam, a small
    share of the rays may be on the wrong side of the fitted edge (``RIM_LIMIT_PERCENT``), as among the
    held-out rays. An error that is not a number fails, and so does a fit that no reference ray checked.
    """
    sampled = [entry.fit_error["sampled"] for entry in surrogate.wavelengths]
    rows = [
        (
            "held-out rays, whole domain: image max (mm)",
            worst(e["image_max_mm"] for e in sampled),
            IMAGE_LIMIT_MM,
        ),
        (
            "held-out rays, whole domain: path max (waves)",
            worst(e["path_max_waves"] for e in sampled),
            PATH_LIMIT_WAVES,
        ),
        (
            "held-out rays, whole domain: wrongly passed or blocked (%)",
            worst(rim_percent(e) for e in sampled),
            RIM_LIMIT_PERCENT,
        ),
    ]
    if "interpolation_leave_one_out" in surrogate.source:
        loo = surrogate.source["interpolation_leave_one_out"]
        rows += [
            (
                "interpolation, one wavelength left out: image max (mm)",
                loo["image_max_mm"],
                IMAGE_LIMIT_MM,
            ),
            (
                "interpolation, one wavelength left out: path max (waves)",
                loo["path_max_waves"],
                PATH_LIMIT_WAVES,
            ),
        ]
    for edge in surrogate.source.get("interpolation_band_edges", []):
        where = f"{edge['edge_um']:g} um band edge"
        rows += [
            (
                f"{where}, {edge['left_out_um']:g} um left out: image max (mm)",
                edge["leave_one_out"]["image_max_mm"],
                IMAGE_LIMIT_MM,
            ),
            (
                f"{where}, {edge['left_out_um']:g} um left out: path max (waves)",
                edge["leave_one_out"]["path_max_waves"],
                PATH_LIMIT_WAVES,
            ),
            (
                f"{where}, the two bands differ: image max (mm)",
                edge["agreement"]["image_max_mm"],
                IMAGE_LIMIT_MM,
            ),
            (
                f"{where}, the two bands differ: path max (waves)",
                edge["agreement"]["path_max_waves"],
                PATH_LIMIT_WAVES,
            ),
        ]
    reference = surrogate.source.get("zemax_reference_rays", {})
    if not reference.get("rays_compared"):
        rows.append(("Zemax reference rays: missing, so they did not check the fit", 1, 0))
    else:
        wrong = reference["rays_wrongly_passed_or_blocked"]
        rows += [
            ("Zemax reference rays: image max (mm)", reference["image_max_mm"], IMAGE_LIMIT_MM),
            (
                "Zemax reference rays: wrongly blocked where the lens passes the whole beam",
                reference.get("rays_wrong_in_whole_beams", wrong),
                0,
            ),
        ]
        if "worst_cut_beam_percent" in reference:
            rows.append(
                (
                    "Zemax reference rays: wrongly passed or blocked where the lens cuts the beam (%)",
                    reference["worst_cut_beam_percent"],
                    RIM_LIMIT_PERCENT,
                )
            )
    if "zemax_wide_reference_rays" in surrogate.source:
        wide = surrogate.source["zemax_wide_reference_rays"]
        rows.append(("Zemax wide fields: image max (mm)", wide["image_max_mm"], IMAGE_LIMIT_MM))
        if wide.get("rays"):
            rows.append(
                (
                    "Zemax wide fields: wrongly passed or blocked, the worst field (%)",
                    wide.get("worst_field_percent", rim_percent(wide)),
                    RIM_LIMIT_PERCENT,
                )
            )
    return [
        {"name": name, "value": float(value), "limit": float(limit), "ok": bool(value <= limit)}
        for name, value, limit in rows
    ]


def reference_check(
    surrogate: Surrogate, info: dict[str, Any], data: Any, kind: str = "reference"
) -> dict[str, Any]:
    """The surrogate against Zemax's reference rays: at the file's own pupil and fields,
    traced to the image, and not among the rays fitted. They lie on regular patterns, which
    find faults that random rays miss. With ``kind`` "reference_wide", at the design's
    ``wide_fields``, beyond the file's own.

    A ray that a surface *behind* the box vignettes (Cousa's coverslip, at 8 degrees and 0.405 um)
    did get through the box, so it is not counted as wrongly passed. A field of which Zemax gave no
    ray at all is left out, and counted (``fields_without_rays``): these rays go to the image, for
    which Zemax needs the chief ray, and where that is stopped every other ray is an error too,
    though some do pass the box (the LSM04-BB at 15 degrees).

    The rays on the wrong side are also counted by kind of field: ``rays_wrong_in_whole_beams``,
    where Zemax passes every ray, ``worst_field_percent``, the largest share at any one field and
    wavelength, and ``worst_cut_beam_percent``, the largest share at a field and
    wavelength where the lens cuts the beam, if there is one (the Avocado: its stop is as wide as
    the beam at 0.92 um, so at 0.91 um the outermost rays just miss it)."""
    pupil = data["reference_pupil"]
    authored = info["settings_as_authored"]
    radius = entrance_pupil_radius_mm(authored, info["surfaces"])
    largest_field_deg = max(own_field_angles_deg(info))
    to_image_mm = surrogate.image_z_mm - surrogate.output_plane_z_mm
    result = {"rays": 0, "rays_compared": 0, "image_max_mm": 0.0}
    result["rays_wrongly_passed_or_blocked"] = result["rays_wrong_in_whole_beams"] = 0
    cut_beams_percent = []
    result["worst_field_percent"] = 0.0
    without_rays = 0
    for row in info[kind]:
        prefix = f"{kind}_w{row['wavelength']}_f{row['field']}_"
        passed_box = ~blocked_by_box(data, prefix, info.get("output_surface"))
        if not passed_box.any():
            without_rays += 1
            continue
        field = np.tile([row.get("hx", 0.0), row["hy"]], (len(pupil), 1))
        rays = launched(np.column_stack([field, pupil]), radius, largest_field_deg)
        out, _, good = surrogate.trace(rays, row["um"])
        traced = ~zemax_blocked(data, prefix)
        both = good & traced
        along = to_image_mm / np.sqrt(1 - (out[:, 2:] ** 2).sum(1))
        image = out[:, :2] + along[:, None] * out[:, 2:]
        miss = np.hypot(image[:, 0] - data[prefix + "x"], image[:, 1] - data[prefix + "y"])
        result["rays"] += len(pupil)
        result["rays_compared"] += int(both.sum())
        result["image_max_mm"] = max(result["image_max_mm"], largest(miss[both]))
        wrong = int((good != passed_box).sum())
        result["rays_wrongly_passed_or_blocked"] += wrong
        result["worst_field_percent"] = max(
            result["worst_field_percent"], 100.0 * wrong / len(pupil)
        )
        if passed_box.all():
            result["rays_wrong_in_whole_beams"] += wrong
        else:
            cut_beams_percent.append(100.0 * wrong / len(pupil))
    if cut_beams_percent:
        result["worst_cut_beam_percent"] = max(cut_beams_percent)
    return result | ({"fields_without_rays": without_rays} if without_rays else {})


def choose_order(
    data: Any,
    invariants: Invariants,
    info: dict[str, Any],
    orders: tuple[int, ...] = TRANSFER_ORDERS,
    target_waves: float = PATH_TARGET_WAVES,
) -> tuple[list[Wavelength], dict[str, Any]]:
    """Fit every wavelength at the lowest order in ``orders`` whose worst held-out path error, in
    the part of the domain the lens file uses, is at most ``target_waves`` (see the comment at
    ``TRANSFER_ORDERS``). One order serves every wavelength, as the file's interpolation needs.

    Returns
    -------
    tuple
        The fitted wavelengths, and what was chosen and why: ``order``, ``target_waves`` and
        ``path_max_waves_by_order`` (the worst error of each order tried).

    Raises
    ------
    ValueError
        If even the highest order is above the target.
    """
    tried: dict[str, float] = {}
    for order in orders:
        wavelengths = [
            fit_wavelength(data, entry["number"], entry["um"], invariants, info, order)
            for entry in info["wavelengths"]
        ]
        worst = max(entry.fit_error["lens_file"]["path_max_waves"] for entry in wavelengths)
        tried[str(order)] = worst
        if worst <= target_waves:
            choice = {"order": order, "target_waves": target_waves}
            return wavelengths, choice | {"path_max_waves_by_order": tried}
    raise ValueError(
        f"no order up to {orders[-1]} brings the path error to {target_waves} waves: {tried}"
    )


def fit(
    samples: Path,
    probe_file: Path,
    orders: tuple[int, ...] = TRANSFER_ORDERS,
) -> tuple[Surrogate, dict[str, Any]]:
    """The surrogate of one sampled lens, and the sampling's ``info.json``.

    ``orders`` are the transfer's polynomial orders to try, lowest first (``choose_order``).
    """
    info, data = load_samples(samples)
    probe = json.loads(probe_file.read_text(encoding="utf-8"))
    if probe["archive"] != info["archive"]:
        raise ValueError(f"the probe is of {probe['archive']}, the samples of {info['archive']}")
    domain = info["domain"]
    invariants = Invariants(
        domain["pupil_radius_mm"], math.sin(math.radians(domain["largest_field_deg"]))
    )
    wavelengths, order_choice = choose_order(data, invariants, info, orders)
    surrogate = Surrogate(
        name=info.get("name") or Path(info["archive"]).stem,
        provenance=PROVENANCE,
        source={
            "archive": info["archive"],
            "opticstudio": info["opticstudio"],
            "domain_sampled": domain,
            "transfer_order": order_choice,
        },
        invariants=invariants,
        wavelengths=wavelengths,
        **geometry(info, probe),
    )
    if len(wavelengths) >= INTERPOLATION_FEWEST:
        error, tried = choose_interpolation(surrogate, info, data)
        surrogate.source["interpolation_leave_one_out"] = {
            key: error[key] for key in ("image_max_mm", "path_max_waves")
        }
        if surrogate.bands is not None:
            surrogate.source["interpolation_tried"] = tried
            surrogate.source["interpolation_by_band"] = error["by_band"]
            surrogate.source["interpolation_band_edges"] = bridge_check(surrogate, info, data)
        if info.get("wavelength_fall_back"):
            surrogate.source["wavelength_fall_back"] = info["wavelength_fall_back"]
    if "reference" in info:
        surrogate.source["zemax_reference_rays"] = reference_check(surrogate, info, data)
    if "reference_wide" in info:
        surrogate.source["zemax_wide_reference_rays"] = reference_check(
            surrogate, info, data, "reference_wide"
        )
    return surrogate, info


def describe_interpolation(surrogate: Surrogate) -> str:
    """One line on how the file is interpolated in wavelength."""
    if len(surrogate.wavelengths) < INTERPOLATION_FEWEST:
        return "no interpolation (fewer than 12 wavelengths)"
    if surrogate.bands is None:
        low, high = surrogate.wavelengths[0].um, surrogate.wavelengths[-1].um
        return f"one band, {low:g} to {high:g} um, the usual 8 powers (as RayCrafter reads it now)"
    return "separate bands that meet at a shared wavelength: " + "; ".join(
        f"{band.low_um:g} to {band.high_um:g} um with {len(band.powers)} powers {list(band.powers)}"
        for band in surrogate.bands
    )


def main() -> None:
    """Fit, write and report."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("samples", type=Path)
    parser.add_argument("probe", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--transfer-order", type=int, help="fit with this order (usual: the lowest that will do)"
    )
    arguments = parser.parse_args()

    asked = arguments.transfer_order
    orders = TRANSFER_ORDERS if asked is None else (asked,)
    surrogate, info = fit(arguments.samples, arguments.probe, orders)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    surrogate.write(arguments.output)
    print(f"{surrogate.name}: lens front {surrogate.lens_front_z_mm:.4f}, output plane "
          f"{surrogate.output_plane_z_mm:.4f}, image {surrogate.image_z_mm:.4f} mm")  # fmt: skip
    for entry in surrogate.wavelengths:
        found = entry.fit_error["sampled"]
        paraxial = surrogate.paraxial(entry.um)
        print(
            f"  {entry.um:5} um  image max {found['image_max_mm']:.1e} mm  "
            f"path max {found['path_max_waves']:.1e} waves  clipping wrong "
            f"{found['rays_wrongly_passed_or_blocked']} of {found['rays']}  "
            f"EFL {paraxial['effective_focal_length_mm']:.6f}  exit pupil from image "
            f"{paraxial['exit_pupil_z_mm'] - surrogate.image_z_mm:.3f} mm"
        )
    for key in ("transfer_order", "interpolation_leave_one_out", "interpolation_tried",
                "interpolation_band_edges", "wavelength_fall_back", "zemax_reference_rays",
                "zemax_wide_reference_rays"):  # fmt: skip
        if key in surrogate.source:
            print(f"  {key}: {surrogate.source[key]}")
    operands = info["operands"]
    print(f"  Zemax, file's primary wavelength: EFFL {operands['EFFL']}, EXPP {operands['EXPP']}")
    print(f"  Interpolated as: {describe_interpolation(surrogate)}")
    domain = info["domain"]
    print(
        f"  Domain: beam radius {domain['pupil_radius_mm']:g} mm, field to "
        f"{domain['largest_field_deg']:g} deg; wavelengths {surrogate.wavelengths[0].um:g} to "
        f"{surrogate.wavelengths[-1].um:g} um ({len(surrogate.wavelengths)})"
    )
    rows = acceptance(surrogate)
    for row in rows:
        print(
            f"  {'PASS' if row['ok'] else 'FAIL'}  {row['name']}: {row['value']:.3g} (limit {row['limit']:g})"
        )
    verdict = "PASS" if all(row["ok"] for row in rows) else "FAIL"
    print(f"FIT {verdict}: {surrogate.name} written to {arguments.output}")
    sys.exit(0 if verdict == "PASS" else 1)


if __name__ == "__main__":
    main()
