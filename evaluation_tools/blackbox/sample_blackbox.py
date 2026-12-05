# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["zospy==2.2.0", "numpy"]
# ///
"""Sample rays through a vendor black box, for fitting a ray-transfer surrogate (evaluation #31).

Run on the Windows PC that has OpticStudio::

    uv run sample_blackbox.py                 # every forward .zar in the repository's blackbox_files/
    uv run sample_blackbox.py --only SL50     # only archives whose name contains "SL50"
    uv run sample_blackbox.py --range         # many wavelengths across each lens's range

With ``--range`` each lens is sampled at ``RANGES``' wavelengths as well as its file's own, with
fewer rays at each, into ``samples_range/``: to find out how the surrogate can be interpolated in
wavelength. The same rays are traced at every wavelength.

Each ray starts at surface 1 (the flat stop in front of the box) and is followed to the surface
just after the box. Its position and direction at both, and the optical path between them, are
saved to ``samples/<archive>/samples.npz``, with what is needed to read it in ``info.json``.

The rays cover more than the file's own pupil and fields, so that a surrogate can be used with a
wider beam, or with the scan mirror moved. To reach them the entrance pupil and the largest field
are widened; nothing else in the system is changed, and nothing is saved over it.

The optical path comes from the batch trace by field and pupil coordinates: at a surface short of
the image its "OPD" is the path from the ray's point on surface 1 (probe results, 261204). Before
a lens is sampled this is checked again, with the widened settings, against the ``OPTH`` operand
and against a trace from position and direction. A lens that fails the check is not sampled.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import traceback
from pathlib import Path
from typing import Any

import numpy as np

# This is run as a script, so the repository is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from probe_blackbox import (  # noqa: E402
    OPERANDS,
    Probe,
    box_surface,
    load_system,
    read_settings,
    read_surfaces,
)

from evaluation_tools.from_zemax.zemax_archive import (  # noqa: E402
    black_box_folder,
    black_boxes_for_zemax,
    restore_archive,
)

# The sampled domain, relative to the file's own pupil and largest field
PUPIL_MARGIN_MM = 3.0  # added to the file's entrance pupil radius
FIELD_FACTOR = 1.2  # times the file's largest field angle

FIT_RAYS = 100_000  # per wavelength
TEST_RAYS = 20_000  # per wavelength, drawn separately, to measure the error of a fit
CHECK_RAYS = 40
# Wavelengths that must be sampled themselves, not interpolated (Rob, 261204), and some between
# 0.80 and 0.92 um, in every lens
REQUIRED_UM = [0.78, 0.80, 0.92, 0.94, 0.95, 1.04, 1.05]
BETWEEN_UM = [0.84, 0.86, 0.88]
# For --range: (shortest um, longest um, number of spread wavelengths), by a part of the archive's
# name. The SL50's range is its file's title's; the LSM ones reach from 0.75 um past the longest
# required wavelength, the LSM04's to the end of its reverse file's waveband.
RANGES = {"SL50": (0.68, 1.60, 10), "LSM54": (0.75, 1.07, 6), "LSM04": (0.75, 1.38, 9)}
ZEMAX_MOST_WAVELENGTHS = 24
# The reference rays and operands, at the file's own pupil and fields
QUADRATURE_RINGS = 6
QUADRATURE_ARMS = 6
GRID_POINTS = 41  # across the pupil
RANGE_FIT_RAYS = 25_000
RANGE_TEST_RAYS = 5_000
CHUNK = 20_000
RANDOM_SEED = 26  # so that a rerun traces the same rays
# Zemax against itself: these were met to about 1e-14 mm in the probe
CHECK_TOLERANCE_MM = 1e-9

RAY_KEYS = ["x", "y", "z", "l", "m", "n"]


def random_rays(generator: np.random.Generator, count: int) -> np.ndarray:
    """Rays ``(hx, hy, px, py)``, uniform over the unit disc of fields and that of the pupil."""
    radius = np.sqrt(generator.random((count, 2)))
    angle = 2.0 * math.pi * generator.random((count, 2))
    x, y = radius * np.cos(angle), radius * np.sin(angle)
    return np.column_stack([x[:, 0], y[:, 0], x[:, 1], y[:, 1]])


def trace_samples(probe: Probe, rays: np.ndarray, after: int, wave: int) -> dict[str, np.ndarray]:
    """Where each ray is at surface 1 and at ``after``, and the optical path between them.

    Rays that Zemax could not trace have a non-zero ``error`` and NaN numbers. A ray that a
    surface aperture vignetted keeps error 0 and its numbers, with that surface's number as
    ``vignette``; ``fit_blackbox.zemax_blocked`` counts both as blocked.
    """
    starts, ends = [], []
    for first in range(0, len(rays), CHUNK):
        chunk = [tuple(float(v) for v in ray) for ray in rays[first : first + CHUNK]]
        starts += probe.trace(chunk, 1, wave)
        ends += probe.trace(chunk, after, wave)

    error = np.array([a["error"] or b["error"] for a, b in zip(starts, ends)], dtype=np.int32)

    def column(results: list[dict[str, Any]], key: str) -> np.ndarray:
        values = np.array([np.nan if r[key] is None else r[key] for r in results], dtype=float)
        values[error != 0] = np.nan
        return values

    return {
        "normalised": rays,
        "input": np.column_stack([column(starts, key) for key in RAY_KEYS]),
        "output": np.column_stack([column(ends, key) for key in RAY_KEYS]),
        "path_mm": column(ends, "opd"),
        "error": error,
        "vignette": np.array([b["vignette"] for b in ends], dtype=np.int32),
    }


def check_samples(probe: Probe, rays: np.ndarray, box: int, wave: int) -> dict[str, Any]:
    """Compare a few sampled rays with Zemax's other two ways of getting the same numbers."""
    after = box + 1
    sampled = trace_samples(probe, rays, after, wave)
    good = np.flatnonzero(sampled["error"] == 0)
    if len(good) < 5:
        raise RuntimeError(f"only {len(good)} of {len(rays)} check rays were traced")

    # From position and direction, in the axes of the surface before the box. Where that is not
    # surface 1, the ray is first carried there by Zemax itself.
    launched = [tuple(float(v) for v in sampled["input"][i]) for i in good]
    direct = probe.trace(launched, after, wave, from_surface=1)
    position = max(
        abs(result[key] - sampled["output"][i][RAY_KEYS.index(key)])
        for i, result in zip(good, direct)
        for key in ("x", "y", "l", "m")
    )

    # OPTH is measured from the plane wavefront through the origin of surface 1, the batch
    # trace from the ray's own point there: they differ by direction . point
    path = 0.0
    for i in good:
        start = sampled["input"][i]
        wavefront_mm = float(np.dot(start[3:], start[:3]))
        operand = probe.operand("OPTH", after, wave, *(float(v) for v in rays[i]))
        path = max(path, abs(operand - wavefront_mm - sampled["path_mm"][i]))

    result = {
        "rays_checked": int(len(good)),
        "largest_position_or_direction_difference": float(position),
        "largest_path_difference_mm": float(path),
    }
    if not (position < CHECK_TOLERANCE_MM and path < CHECK_TOLERANCE_MM):
        raise RuntimeError(f"the sampled rays do not agree with Zemax's other numbers: {result}")
    return result


def widen(probe: Probe, settings: dict[str, Any]) -> dict[str, float]:
    """Enlarge the entrance pupil and the largest field to the domain to be sampled."""
    if "EntrancePupilDiameter" not in str(settings["aperture_type"]):
        raise RuntimeError(f"expected an entrance pupil diameter, not {settings['aperture_type']}")
    if "Angle" not in str(settings["field_type"]):
        raise RuntimeError(f"expected field angles, not {settings['field_type']}")
    radius_mm = settings["aperture_value"] / 2.0 + PUPIL_MARGIN_MM
    largest_deg = max(math.hypot(f["x"], f["y"]) for f in settings["fields"]) * FIELD_FACTOR
    data = probe.oss.SystemData
    data.Aperture.ApertureValue = 2.0 * radius_mm
    last = data.Fields.GetField(data.Fields.NumberOfFields)
    last.X, last.Y = 0.0, largest_deg
    return {"pupil_radius_mm": radius_mm, "largest_field_deg": largest_deg}


def range_wavelengths(name: str, authored: list[float]) -> list[float]:
    """The wavelengths to sample with ``--range``, in um, ascending.

    The file's own and ``REQUIRED_UM`` always; then ``BETWEEN_UM`` and wavelengths spread over
    the lens's range, crowding towards its ends (Chebyshev points in 1 / wavelength, which suits
    interpolation by a polynomial), where there is none within 4 nm already.
    """
    found = [limits for part, limits in RANGES.items() if part.lower() in name.lower()]
    if len(found) != 1:
        raise RuntimeError(f"no wavelength range is given for {name}")
    shortest, longest, count = found[0]
    middle, half = (1 / shortest + 1 / longest) / 2, (1 / shortest - 1 / longest) / 2
    spread = [1 / (middle + half * math.cos(math.pi * k / (count - 1))) for k in range(count)]
    wavelengths: list[float] = []
    for um in [*authored, *REQUIRED_UM]:
        if all(abs(um - other) > 1e-6 for other in wavelengths):
            wavelengths.append(um)
    for um in [*spread, *BETWEEN_UM]:
        if all(abs(um - other) > 0.004 for other in wavelengths):
            wavelengths.append(round(um, 6))
    if len(wavelengths) > ZEMAX_MOST_WAVELENGTHS:
        raise RuntimeError(f"{len(wavelengths)} wavelengths are more than Zemax holds")
    return sorted(wavelengths)


def reference_pupil() -> np.ndarray:
    """Pupil points (n, 2): a Gaussian quadrature (rings and arms) and then a square grid."""
    nodes = np.polynomial.legendre.leggauss(QUADRATURE_RINGS)[0]
    radius = np.sqrt((nodes + 1) / 2)
    angle = (np.arange(QUADRATURE_ARMS) + 0.5) * 2 * math.pi / QUADRATURE_ARMS
    quadrature = np.column_stack(
        [np.outer(radius, np.cos(angle)).ravel(), np.outer(radius, np.sin(angle)).ravel()]
    )
    axis = np.linspace(-1.0, 1.0, GRID_POINTS)
    grid = np.array([(x, y) for x in axis for y in axis if x * x + y * y <= 1.0])
    return np.vstack([quadrature, grid])


def reference(
    probe: Probe, settings: dict[str, Any], wavelengths_um: list[float]
) -> tuple[list[dict[str, Any]], dict[str, np.ndarray]]:
    """Zemax's own numbers for the file as it is: what a surrogate is to be validated against.

    For each wavelength and file field: rays of ``reference_pupil`` traced to the image, with
    Zemax's OPD, and the RMS spot and wavefront operands.
    """
    image = probe.oss.LDE.NumberOfSurfaces - 1
    largest = max(math.hypot(f["x"], f["y"]) for f in settings["fields"])
    pupil = reference_pupil()
    rows, arrays = [], {}
    for wave, um in enumerate(wavelengths_um, start=1):
        for number, field in enumerate(settings["fields"], start=1):
            hx, hy = field["x"] / largest, field["y"] / largest
            rays = [(hx, hy, float(px), float(py)) for px, py in pupil]
            traced = probe.trace(rays, image, wave)
            prefix = f"reference_w{wave}_f{number}_"
            for key in (*RAY_KEYS, "opd", "error", "vignette"):
                arrays[prefix + key] = np.array(
                    [np.nan if r[key] is None else r[key] for r in traced], dtype=float
                )
            row = {"wavelength": wave, "um": um, "field": number, "hx": hx, "hy": hy}
            for name in ("RSCE", "RWCE", "RSCH", "RWCH"):
                row[name] = probe.operand(name, QUADRATURE_RINGS, wave, hx, hy)
            rows.append(row)
    arrays["reference_pupil"] = pupil
    return rows, arrays


def set_wavelengths(probe: Probe, wavelengths_um: list[float]) -> None:
    """Give the system exactly these wavelengths."""
    held = probe.oss.SystemData.Wavelengths
    while held.NumberOfWavelengths < len(wavelengths_um):
        held.AddWavelength(wavelengths_um[0], 1.0)
    while held.NumberOfWavelengths > len(wavelengths_um):
        held.RemoveWavelength(held.NumberOfWavelengths)
    for number, um in enumerate(wavelengths_um, start=1):
        held.GetWavelength(number).Wavelength = um


def sample_system(
    probe: Probe, output: Path, name_of_lens: str, over_range: bool
) -> dict[str, Any]:
    """Check, then sample, the loaded system at each wavelength."""
    surfaces = read_surfaces(probe)
    settings = read_settings(probe)
    box = box_surface(surfaces)
    first = surfaces[1]
    if not first["is_stop"] or box < 2:
        raise RuntimeError("expected a stop on surface 1, in front of the box")
    info: dict[str, Any] = {
        "surfaces": surfaces,
        "settings_as_authored": settings,
        "operands": {name: probe.operand(name) for name in OPERANDS},
        "box_surface": box,
        "output_surface": box + 1,
        "random_seed": RANDOM_SEED,
        "columns": {"input, output": RAY_KEYS, "normalised": ["hx", "hy", "px", "py"]},
        "path_mm": "optical path from the ray's point on surface 1 to the output surface",
        "wavelengths": [],
    }
    wavelengths_um = settings["wavelengths_um"]
    counts = {"fit": FIT_RAYS, "test": TEST_RAYS}
    if over_range:
        wavelengths_um = range_wavelengths(name_of_lens, wavelengths_um)
        counts = {"fit": RANGE_FIT_RAYS, "test": RANGE_TEST_RAYS}
        set_wavelengths(probe, wavelengths_um)
    # Before the pupil and fields are widened: the file's own
    reference_rows, reference_arrays = reference(probe, settings, wavelengths_um)
    info["reference"] = reference_rows
    info["domain"] = widen(probe, settings)

    generator = np.random.default_rng(RANDOM_SEED)
    arrays: dict[str, np.ndarray] = dict(reference_arrays)
    # The same rays at every wavelength, so that a fit's own error varies smoothly with it
    drawn = {name: random_rays(generator, count) for name, count in counts.items()}
    for wave, wavelength_um in enumerate(wavelengths_um, start=1):
        # Small fields and pupil points for the check, so that most of its rays are traced
        check = check_samples(probe, 0.6 * random_rays(generator, CHECK_RAYS), box, wave)
        entry = {"number": wave, "um": wavelength_um, "check": check}
        for name, rays in drawn.items():
            sampled = trace_samples(probe, rays, box + 1, wave)
            entry[f"{name}_rays_traced"] = int((sampled["error"] == 0).sum())
            arrays.update({f"w{wave}_{name}_{key}": value for key, value in sampled.items()})
        info["wavelengths"].append(entry)
        print(
            f"    {wavelength_um} um: {entry['fit_rays_traced']} of {counts['fit']} fit rays traced"
        )
    np.savez_compressed(output / "samples.npz", **arrays)
    return info


def sample_archive(zos: Any, oss: Any, archive: Path, output: Path, over_range: bool) -> bool:
    """Restore, load and sample one archive; return whether it worked."""
    print(archive.name)
    probe = Probe(zos, oss)
    destination = output / archive.stem
    destination.mkdir(parents=True, exist_ok=True)
    information: dict[str, Any] = {"archive": archive.name, "opticstudio": str(zos.version)}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary) / "restored"
        folder.mkdir()
        try:
            restored = restore_archive(oss, archive, folder)
            information["black_boxes"] = black_boxes_for_zemax(
                folder, black_box_folder(zos), restored["files_in_archive"]
            )
            load_system(probe, folder)
            information.update(sample_system(probe, destination, archive.stem, over_range))
            worked = True
        except Exception:  # noqa: BLE001  (OpticStudio raises .NET exceptions of many kinds)
            information["failed"] = traceback.format_exc()
            print(information["failed"])
            worked = False
        oss.new()  # let go of the files before the temporary folder is removed
    (destination / "info.json").write_text(json.dumps(information, indent=1), encoding="utf-8")
    return worked


def main() -> int:
    """Sample every forward archive."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--files", type=Path, default=Path(__file__).resolve().parents[2] / "blackbox_files"
    )
    parser.add_argument("--only", help="only archives whose name contains this")
    parser.add_argument("--range", action="store_true", help="sample across a wavelength range")
    arguments = parser.parse_args()
    archives = sorted(a for a in arguments.files.glob("*.zar") if "forward" in a.name.lower())
    if arguments.only:
        archives = [a for a in archives if arguments.only.lower() in a.name.lower()]
    if not archives:
        raise SystemExit(f"No forward .zar files to sample in {arguments.files}")
    if sys.platform != "win32":
        raise SystemExit("OpticStudio's API needs Windows: run this on the Zemax PC.")

    import zospy

    zos = zospy.ZOS()
    oss = zos.connect("standalone")
    output = arguments.files / ("samples_range" if arguments.range else "samples")
    failed = [a.name for a in archives if not sample_archive(zos, oss, a, output, arguments.range)]
    print(f"Finished: {len(archives) - len(failed)} of {len(archives)} lenses sampled.")
    for name in failed:
        print(f"  FAILED: {name}")
    print(f"Results in {output}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
