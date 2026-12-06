"""Fit the surrogate of a sampled black box, write its file and report the error.

Run on any computer::

    uv run python -m evaluation_tools.blackbox.fit_blackbox <samples> <probe.json> <output.json>

``<samples>`` is the folder ``sample_blackbox.py`` wrote for the lens and ``<probe.json>`` what
``probe_blackbox.py`` wrote for the same archive, from which the length of the box is taken. The
errors are measured on the sampled test rays, which take no part in the fit.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.blackbox.pupil import entrance_pupil_radius_mm
from evaluation_tools.blackbox.ray_transfer import Clipping, Invariants, RayTransfer
from evaluation_tools.blackbox.surrogate_file import (
    INTERPOLATION_FEWEST,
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
CLIPPING_ORDER = 4
# Spread allowed in the box's length as worked out from different rays
LENGTH_TOLERANCE_MM = 1e-8
PROVENANCE = "vendor-bbl-derived"


def box_length_mm(probe: dict[str, Any]) -> float:
    """The distance along the axis from the box surface to the surface after it.

    Zemax does not give the thickness of a black box. At the box surface its trace gives the
    emerging ray referred to that surface's own plane, and at the next surface the same line
    further on, so the distance between the two planes follows from the two heights.
    """
    box = probe["found"]["box surface"]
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
    clipping.fit(inputs, blocked)

    authored = info["settings_as_authored"]
    own_radius = entrance_pupil_radius_mm(authored, info["surfaces"])
    own_sine = math.sin(math.radians(max(math.hypot(f["x"], f["y"]) for f in authored["fields"])))
    test = sets["test"][0]
    own = (np.hypot(test[:, 0], test[:, 1]) <= own_radius) & (
        np.hypot(test[:, 2], test[:, 3]) <= own_sine
    )
    entry = Wavelength(um, transfer, clipping, {})
    to_image_mm = info["surfaces"][info["output_surface"]]["thickness"]
    entry.fit_error = errors(entry, sets["test"], to_image_mm, own)
    return entry


def leave_one_out(surrogate: Surrogate, info: dict[str, Any], data: Any) -> dict[str, float]:
    """The worst error at any wavelength, interpolated with it left out; the two end ones are
    not left out, as that would be extrapolation."""
    to_image_mm = surrogate.image_z_mm - surrogate.output_plane_z_mm
    worst = {"image_max_mm": 0.0, "path_max_waves": 0.0}
    for index in range(1, len(surrogate.wavelengths) - 1):
        held = surrogate.wavelengths[index]
        others = [w for w in surrogate.wavelengths if w is not held]
        number = info["wavelengths"][index]["number"]
        _, out, path_mm, blocked = sampled_rays(data, number, "test")
        rays = (launched_for(data, info, number, "test"), out, path_mm, blocked)
        everywhere = np.ones(len(blocked), bool)
        found = errors(interpolate(others, held.um), rays, to_image_mm, everywhere)["sampled"]
        worst = {key: max(value, found[key]) for key, value in worst.items()}
    return worst


def reference_check(surrogate: Surrogate, info: dict[str, Any], data: Any) -> dict[str, Any]:
    """The surrogate against Zemax's reference rays: at the file's own pupil and fields,
    traced to the image, and not among the rays fitted. They lie on regular patterns, which
    find faults that random rays miss."""
    pupil = data["reference_pupil"]
    authored = info["settings_as_authored"]
    radius = entrance_pupil_radius_mm(authored, info["surfaces"])
    largest_field_deg = max(math.hypot(f["x"], f["y"]) for f in authored["fields"])
    to_image_mm = surrogate.image_z_mm - surrogate.output_plane_z_mm
    result = {"rays": 0, "rays_compared": 0, "image_max_mm": 0.0}
    result["rays_wrongly_passed_or_blocked"] = 0
    for row in info["reference"]:
        prefix = f"reference_w{row['wavelength']}_f{row['field']}_"
        sine = math.sin(math.radians(row["hy"] * largest_field_deg))
        zeros = np.zeros(len(pupil))
        rays = np.column_stack([radius * pupil, zeros, zeros + sine])
        out, _, good = surrogate.trace(rays, row["um"])
        traced = ~zemax_blocked(data, prefix)
        both = good & traced
        along = to_image_mm / np.sqrt(1 - (out[:, 2:] ** 2).sum(1))
        image = out[:, :2] + along[:, None] * out[:, 2:]
        miss = np.hypot(image[:, 0] - data[prefix + "x"], image[:, 1] - data[prefix + "y"])
        result["rays"] += len(pupil)
        result["rays_compared"] += int(both.sum())
        result["image_max_mm"] = max(result["image_max_mm"], largest(miss[both]))
        result["rays_wrongly_passed_or_blocked"] += int((good != traced).sum())
    return result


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


def fit(samples: Path, probe_file: Path) -> tuple[Surrogate, dict[str, Any]]:
    """The surrogate of one sampled lens, and the sampling's ``info.json``."""
    info = json.loads((samples / "info.json").read_text(encoding="utf-8"))
    probe = json.loads(probe_file.read_text(encoding="utf-8"))
    if probe["archive"] != info["archive"]:
        raise ValueError(f"the probe is of {probe['archive']}, the samples of {info['archive']}")
    domain = info["domain"]
    invariants = Invariants(
        domain["pupil_radius_mm"], math.sin(math.radians(domain["largest_field_deg"]))
    )
    data = np.load(samples / "samples.npz")
    wavelengths, order_choice = choose_order(data, invariants, info)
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
        surrogate.source["interpolation_leave_one_out"] = leave_one_out(surrogate, info, data)
    if "reference" in info:
        surrogate.source["zemax_reference_rays"] = reference_check(surrogate, info, data)
    return surrogate, info


def main() -> None:
    """Fit, write and report."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("samples", type=Path)
    parser.add_argument("probe", type=Path)
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()

    surrogate, info = fit(arguments.samples, arguments.probe)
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
    for key in ("transfer_order", "interpolation_leave_one_out", "zemax_reference_rays"):
        if key in surrogate.source:
            print(f"  {key}: {surrogate.source[key]}")
    operands = info["operands"]
    print(f"  Zemax, file's primary wavelength: EFFL {operands['EFFL']}, EXPP {operands['EXPP']}")


if __name__ == "__main__":
    main()
