"""A light guide's ray set traced through the exported file by Zemax, for ``make_zemax_reference.py``.

Zemax has no number for the throughput of a fibre end onto a detector (its object fields are aimed
at the stop, and its pupil sampling is even in tan(theta), where a fibre's radiance is even in
sin(theta): raycrafter #330). So the design's ``zemax_analyses.json`` has a ``light_guide_rays``
entry, and this step traces every ray of the committed ray set (``light_guide_rays.py``, made from
the definition of the source) by the batch ray trace ``CreateDirectUnpol``, as 2p_tissue_phantom's
``z2_sequential_trace.py`` traces RayCrafter's scattered rays (its calls are kept as they were):

- **Direct, real coordinates**: each ray is given as x, y, z (mm) and direction cosines L, M, N,
  not as the normalised Hx, Hy, Px, Py of ``CreateNormUnpol``;
- **from surface 0**, the guide's face, in that surface's frame, through the object gap to the
  image surface (the last). Ray aiming is turned off first: it plays no part in a direct trace.
  Two rays are traced to surface 1 beforehand, and the step stops unless they land where a
  straight run through the object gap puts them (``start_surface_check``);
- each ray's ``ReadNextResult`` is kept as Zemax gives it (14 values: the error code, which is the
  kind of error and not its surface (2 the ray missed a surface, 3 total internal reflection,
  as the 2p_tissue_phantom run found), the vignetting code, which is the first surface whose
  aperture stopped the ray (0 for none; Zemax traces on past it), and x, y, z, L, M, N at the image
  surface, or at the surface that failed, with the surface normal and the intensity).

A ray with an error is then traced to each surface in turn to find the first surface with an error
(``first_error_surface``; -1 for a ray with none), as the error code does not say.

Output, in the system's folder (``as_exported``): ``light_guide_rays_traced.npz`` (one array for
each value, a row for each ray, in the order of the ray set) and ``light_guide_rays_run.json``
(the ray set's SHA-256 and count, the settings read back, the start check and the counts), and the
same record in ``run.json``. The count of the rays on the detector, and the comparison with
RayCrafter, are made afterwards on the Mac (``from_raycrafter/light_guide_throughput.py``).

Only numpy and the standard library are used here, as the Zemax PC has no scipy; ZOSPy is reached
through ``run`` and only when a trace needs it, so the rest can be tested anywhere.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from evaluation_tools.from_raycrafter.light_guide_rays import file_sha256, load_rays
from evaluation_tools.from_zemax.zemax_settings import light_guide_rays_problem

if TYPE_CHECKING:
    from evaluation_tools.from_zemax.make_zemax_reference import Run

LOG = logging.getLogger("make_zemax_reference")

TRACED_FILE = "light_guide_rays_traced.npz"
RECORD_FILE = "light_guide_rays_run.json"
CHUNK_RAYS = 10_000  # rays per batch ray trace (as 2p_tissue_phantom's)
START_CHECK_TOLERANCE_MM = 1e-6
MISSED_SURFACE_CODE = 2  # the batch trace's error codes
TIR_CODE = 3
# ReadNextResult of a direct unpolarised trace (14 values, as 2p_tissue_phantom's Z0 probe read them)
RESULT_COLUMNS = (
    "ok",
    "ray_number",
    "error_code",
    "vignette_code",
    "x",
    "y",
    "z",
    "L",
    "M",
    "N",
    "normal_l",
    "normal_m",
    "normal_n",
    "intensity",
)
INTEGER_COLUMNS = ("ray_number", "error_code", "vignette_code")
NO_ERROR = -1  # ``first_error_surface`` of a ray with no error


def set_ray_aiming_off(run: Run) -> dict[str, str]:
    """Ray aiming off (a direct trace does not use it, so a failure here is only a warning);
    before and after."""
    try:
        aiming = run.oss.SystemData.RayAiming
        before = str(aiming.RayAiming)
        aiming.RayAiming = run.zos.ZOSAPI.SystemData.RayAimingMethod.Off
        return {"before": before, "after": str(aiming.RayAiming)}
    except Exception as error:  # noqa: BLE001  (OpticStudio raises .NET exceptions of many kinds)
        run.warn(f"ray aiming could not be turned off: {error}")
        return {"error": str(error)}


def trace_direct(
    run: Run,
    rays: dict[str, np.ndarray],
    to_surface: int,
    start_surface: int = 0,
    progress_every: int = 0,
) -> list[tuple]:
    """``CreateDirectUnpol`` from ``start_surface`` to ``to_surface``, in chunks; each ray's
    ``ReadNextResult`` as it is (14 values, ``RESULT_COLUMNS``). The calls are those of
    2p_tissue_phantom's ``z2_sequential_trace.trace_direct``, which ran on the Zemax PC.

    ``progress_every`` > 0 logs a line after every that many chunks.
    """
    kind = run.zos.ZOSAPI.Tools.RayTrace.RaysType.Real
    results: list[tuple] = []
    count = len(rays["x"])
    for chunk_number, first in enumerate(range(0, count, CHUNK_RAYS), start=1):
        last = min(first + CHUNK_RAYS, count)
        tool = run.oss.Tools.OpenBatchRayTrace()
        try:
            batch = tool.CreateDirectUnpol(last - first, kind, start_surface, to_surface)
            for number in range(first, last):
                added = batch.AddRay(
                    run.wavelength,
                    float(rays["x"][number]),
                    float(rays["y"][number]),
                    float(rays["z"][number]),
                    float(rays["L"][number]),
                    float(rays["M"][number]),
                    float(rays["N"][number]),
                )
                if added is False:
                    raise RuntimeError(f"AddRay refused ray {number}")
            if tool.RunAndWaitForCompletion() is False:
                raise RuntimeError(f"rays {first} to {last}: the batch ray trace did not complete")
            batch.StartReadingResults()
            chunk = []
            for _ in range(first, last):
                reply = tuple(batch.ReadNextResult())
                if len(reply) != len(RESULT_COLUMNS):
                    raise RuntimeError(f"ReadNextResult gave {len(reply)} values: {reply}")
                # ``ok`` is ReadNextResult's own return: a result was read (the error and vignetting
                # codes are given separately), not "traced without error"
                if not reply[0]:
                    raise RuntimeError(
                        f"ReadNextResult read no result for ray {first + len(chunk)}"
                    )
                chunk.append(reply)
            # Zemax numbers the rays of each batch in the order they were added
            numbers = np.array([reply[1] for reply in chunk])
            if numbers.size and not np.all(np.diff(numbers) == 1):
                raise RuntimeError(f"rays {first} to {last}: results not one per ray, in order")
            results += chunk
        finally:
            tool.Close()
        if progress_every and chunk_number % progress_every == 0:
            LOG.info("   traced %d of %d rays to surface %d", last, count, to_surface)
    return results


def start_surface_check(run: Run) -> dict[str, Any]:
    """Two rays from surface 0 to surface 1 must land where a straight run through the object gap
    puts them: that the rays start on surface 0, in its frame, and cross its gap.

    A ray meets surface 1 at its sag ``z`` (in surface 1's own frame, 0 if it is flat; the first
    lens may be turned either way), so it lands at ``x0 + (gap + z) L / N``. If Zemax gave ``z`` in
    the object's frame instead, ``x0 + z L / N`` is the same point: the check passes with either,
    and says which. A ``RuntimeError`` stops the step if neither fits.
    """
    gap_mm = float(run.oss.LDE.GetSurfaceAt(0).Thickness)
    rays = {
        "x": np.array([0.0, 0.1]),
        "y": np.array([0.0, -0.05]),
        "z": np.zeros(2),
        "L": np.array([0.0, 0.3]),
        "M": np.array([0.0, 0.2]),
    }
    rays["N"] = np.sqrt(1.0 - rays["L"] ** 2 - rays["M"] ** 2)
    replies = trace_direct(run, rays, to_surface=1)
    found = []
    for number, reply in enumerate(replies):
        row = dict(zip(RESULT_COLUMNS, reply))
        slope_x = rays["L"][number] / rays["N"][number]
        slope_y = rays["M"][number] / rays["N"][number]
        errors = {}
        for frame, travelled_mm in (("surface 1", gap_mm + row["z"]), ("object", row["z"])):
            expected_x = rays["x"][number] + travelled_mm * slope_x
            expected_y = rays["y"][number] + travelled_mm * slope_y
            errors[frame] = max(abs(row["x"] - expected_x), abs(row["y"] - expected_y))
        frame = min(errors, key=errors.get)
        found.append({**row, "z_is_in_frame_of": frame, "miss_mm": errors[frame]})
        if row["error_code"] != 0 or errors[frame] > START_CHECK_TOLERANCE_MM:
            raise RuntimeError(
                f"start-surface check: ray {number} landed at ({row['x']}, {row['y']}, "
                f"{row['z']}) with error {row['error_code']}; a straight run through the "
                f"{gap_mm} mm gap misses it by {errors[frame]} mm"
            )
    return {"object_gap_mm": gap_mm, "rays": found}


def traced_arrays(replies: list[tuple]) -> dict[str, np.ndarray]:
    """Every ray's raw result as one array for each value of ``RESULT_COLUMNS``."""
    table = np.array(replies, dtype=float).reshape(len(replies), len(RESULT_COLUMNS))
    arrays = {name: table[:, number] for number, name in enumerate(RESULT_COLUMNS)}
    arrays["ok"] = arrays["ok"].astype(bool)
    for name in INTEGER_COLUMNS:
        arrays[name] = arrays[name].astype(np.int32)
    return arrays


def first_error_surfaces(
    run: Run, rays: dict[str, np.ndarray], error_code: np.ndarray, image_surface: int
) -> np.ndarray:
    """For each ray, the first surface (1 to the image) at which a trace to it has an error,
    ``NO_ERROR`` for a ray with none. Only the rays that have an error at the image are traced
    to each surface in turn."""
    first = np.full(error_code.shape, NO_ERROR, dtype=np.int32)
    erring = np.flatnonzero(error_code != 0)
    if not erring.size:
        return first
    subset = {name: values[erring] for name, values in rays.items()}
    unplaced = np.ones(erring.size, dtype=bool)
    for surface in range(1, image_surface + 1):
        if not unplaced.any():
            break
        replies = trace_direct(run, {k: v[unplaced] for k, v in subset.items()}, surface)
        codes = np.array([reply[2] for reply in replies], dtype=int)
        failed = np.zeros(erring.size, dtype=bool)
        failed[np.flatnonzero(unplaced)[codes != 0]] = True
        first[erring[failed]] = surface
        unplaced &= ~failed
    return first


def counts_of(arrays: dict[str, np.ndarray], detector_diameter_mm: float) -> dict[str, int]:
    """Counts of the traced rays for the log and the run record: the rays that missed a surface,
    totally reflected, were stopped by an aperture, reached the image clear and landed on the
    detector (``x**2 + y**2 <= (D / 2)**2`` at the image)."""
    error, vignette = arrays["error_code"], arrays["vignette_code"]
    clear = (error == 0) & (vignette == 0)
    radius_squared = arrays["x"] ** 2 + arrays["y"] ** 2
    return {
        "rays": int(error.size),
        "error_missed": int((error == MISSED_SURFACE_CODE).sum()),
        "error_tir": int((error == TIR_CODE).sum()),
        "error_other": int(
            ((error != 0) & (error != MISSED_SURFACE_CODE) & (error != TIR_CODE)).sum()
        ),
        "vignetted": int((vignette > 0).sum()),
        "clear": int(clear.sum()),
        "on_detector": int((clear & (radius_squared <= (0.5 * detector_diameter_mm) ** 2)).sum()),
    }


def trace_light_guide_rays(run: Run, design_dir: Path, entry: dict[str, Any], name: str) -> None:
    """Trace the design's ray set and write ``light_guide_rays_traced.npz`` and the record.

    Parameters
    ----------
    run : Run
        The connection, with the design's file loaded (``make_zemax_reference.open_design``).
    design_dir : pathlib.Path
        The design's folder, which holds the ray set.
    entry : dict
        The ``light_guide_rays`` entry of the settings.
    name : str
        The system's folder in the output (``as_exported``).

    Raises
    ------
    RuntimeError
        If the ray set is not the one recorded, Zemax has not the surfaces meant, the start check
        fails, or a trace fails; nothing is written then.
    """
    problem = light_guide_rays_problem(design_dir, entry)
    if problem:
        raise RuntimeError(problem)
    loaded = load_rays(design_dir / entry["file"])
    rays = {name: loaded[name] for name in ("x", "y", "z", "L", "M", "N")}
    count = int(rays["x"].size)
    if count != entry["rays"]:
        raise RuntimeError(f"{entry['file']} has {count} rays, the settings say {entry['rays']}")
    started = time.monotonic()
    record: dict[str, Any] = {
        "file": entry["file"],
        "sha256": file_sha256(design_dir / entry["file"]),
        "rays": count,
        "detector_diameter_mm": entry["detector_diameter_mm"],
        "core_diameter_mm": loaded["core_diameter_mm"],
        "numerical_aperture": loaded["numerical_aperture"],
        "seed": loaded["seed"],
        "ray_aiming": set_ray_aiming_off(run),
    }
    run.oss.update_status()
    image = int(run.oss.LDE.NumberOfSurfaces) - 1
    record["image_surface"] = image
    record["start_surface_check"] = start_surface_check(run)
    LOG.info("   tracing %d rays from surface 0 to the image, surface %d", count, image)
    replies = trace_direct(run, rays, to_surface=image, progress_every=5)
    arrays = traced_arrays(replies)
    if arrays["error_code"].size != count:
        raise RuntimeError(f"read {arrays['error_code'].size} results for {count} rays")
    traced_seconds = time.monotonic() - started
    erring = int((arrays["error_code"] != 0).sum())
    LOG.info("   %d rays have an error: tracing them to each surface", erring)
    arrays["first_error_surface"] = first_error_surfaces(run, rays, arrays["error_code"], image)
    record["counts"] = counts_of(arrays, entry["detector_diameter_mm"])
    record["seconds"] = round(time.monotonic() - started, 1)
    record["trace_seconds"] = round(traced_seconds, 1)
    np.savez_compressed(run.path(f"{name}/{TRACED_FILE}"), **arrays)
    run.write_json(f"{name}/{RECORD_FILE}", record)
    run.record["light_guide_rays"] = {
        key: record[key] for key in ("file", "sha256", "rays", "image_surface", "counts")
    }
    counts = record["counts"]
    LOG.info(
        "   %d rays: %d on the %g mm detector, %d clear at the image, %d vignetted, %d missed a "
        "surface, %d TIR (%.0f s)",
        counts["rays"],
        counts["on_detector"],
        entry["detector_diameter_mm"],
        counts["clear"],
        counts["vignetted"],
        counts["error_missed"],
        counts["error_tir"],
        record["seconds"],
    )
