# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["zospy==2.2.0", "numpy"]
# ///
"""Sample rays through a vendor black box, for fitting a ray-transfer surrogate (evaluation #31).

Run on the Windows PC that has OpticStudio::

    uv run sample_blackbox.py                 # every forward .zar in the repository's blackbox_files/
    uv run sample_blackbox.py --only SL50     # only archives whose name contains "SL50"
    uv run sample_blackbox.py --range         # many wavelengths across each lens's range
    uv run sample_blackbox.py --design Cousa --range   # a design that has no archive (below)
    uv run sample_blackbox.py --design Cousa --range --band visible   # one band of its runs

With ``--design`` the lens is that of a design in ``designs/blackbox/``, opened as
``make_zemax_reference.py`` opens it (``zemax_archive.opened_lens_file``: an archive, or a loose
lens file, black box and ``.ZDA`` in the design's ``vendor/``). The results are in
``samples/<design>/`` (or ``samples_range/``).

With ``--range`` each lens is sampled at ``RANGES``' wavelengths as well as its file's own, with
fewer rays at each, into ``samples_range/``: to find out how the surrogate can be interpolated in
wavelength. The same rays are traced at every wavelength. A lens sampled over more than Zemax's
24 wavelengths (``EXTRA_BANDS``: Cousa, 0.40 to 1.30 um) has one run per band, in
``samples_range/<design>/<band>/``, with the same rays; ``fit_blackbox`` merges them. If the black
box refuses the shortest wavelengths of a band, the band is sampled from the shortest it takes, and
the run says so (``wavelength_fall_back`` in ``info.json``).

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

from prepare_box import fields_as_angles, set_field_angles, unfold_before_box  # noqa: E402
from probe_blackbox import (  # noqa: E402
    OPERANDS,
    Probe,
    box_surface,
    load_lens_file,
    load_system,
    read_settings,
    read_surfaces,
)

from evaluation_tools.blackbox.pupil import (  # noqa: E402
    FLOAT_BY_STOP_SIZE,
    STOP_SURFACE,
    entrance_pupil_radius_mm,
)
from evaluation_tools.from_zemax import zemax_replaced_glass  # noqa: E402
from evaluation_tools.from_zemax.zemax_archive import (  # noqa: E402
    black_box_folder,
    black_boxes_for_zemax,
    opened_lens_file,
    restore_archive,
)
from evaluation_tools.from_zemax.zemax_settings import find_design, load_settings  # noqa: E402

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
RANGES = {
    "SL50": (0.68, 1.60, 10),
    "LSM54": (0.75, 1.07, 6),
    "LSM04": (0.75, 1.38, 9),
    # Cousa's full range (Pacific Optica: 800 to 1300 nm; its primary band is 910 to 930 nm)
    "Cousa": (0.80, 1.30, 8),
    "TL200": (0.68, 1.60, 10),
    "FTH100": (1.062, 1.066, 3),  # a 1064 nm lens: its file's three wavelengths
}
# Where a lens has its own, these replace ``REQUIRED_UM`` and ``BETWEEN_UM`` (the Thorlabs lists
# are Rob's, for 780 to 1050 nm; Cousa's box is for 800 to 1300 nm, and the 1.09 to 1.12 um
# wavelengths are the ones its file stores beside its 0.91 to 0.93 um ones).
REQUIRED_BY_LENS = {
    "Cousa": [0.80, 0.91, 0.92, 0.93, 1.09, 1.10, 1.12, 1.30],
    "FTH100": [1.064],
}
BETWEEN_BY_LENS = {"Cousa": [0.86, 1.00, 1.20], "FTH100": []}
# The largest field angle (degrees) to sample, where the vendor gives a usable range wider than
# ``FIELD_FACTOR`` times the file's own (Cousa: scan +-3 deg nominal, +-5 deg usable; 7 deg
# covers a point 2 mm off the axis at f = 20.03 mm, which is 5.7 deg, when it is used backwards,
# raycrafter #299)
SAMPLED_FIELD_DEG = {"Cousa": 7.0}
# A lens used outside the range of its vendor's file is sampled in more than one run, one per
# band, as Zemax holds 24 wavelengths at most. ``RANGES`` is the first band (``INFRARED``); the
# others are explicit lists, um (``--range`` runs them all, ``--band`` one). Their samples go in
# ``samples_range/<design>/<band>/`` and ``fit_blackbox`` merges them.
# Cousa is also used backwards, to collect fluorescence (raycrafter #299), so it is sampled from
# 0.40 um. Rob (2026-12-06): 0.45, 0.51 and 0.65 um are required, and anything between 0.40 and
# 0.675 um may be asked for, so that sweep is dense, and denser towards the blue where glass
# dispersion is steepest. The last three bridge the gap to the infrared band's 0.80 um.
INFRARED = "infrared"
EXTRA_BANDS = {
    "Cousa": {
        "visible": [
            0.40,
            0.42,
            0.44,
            0.45,
            0.47,
            0.49,
            0.51,
            0.535,
            0.56,
            0.59,
            0.62,
            0.65,
            0.675,
            0.71,
            0.75,
            0.78,
        ]  # fmt: skip
    }
}
# The shortest wavelength asked of Zemax in a band is tried and, if the black box refuses it,
# the shortest that works (found in steps of this) is used instead
FALLBACK_STEP_UM = 0.005
NOTICES: list[str] = []  # fall-backs taken, printed again at the end of the run
FIRST_INFRARED_UM = 0.80  # a fall-back that ends here or beyond has found no visible wavelength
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


def set_stop_radius(zos: Any, probe: Probe, radius_mm: float) -> None:
    """Make the stop (surface 1) ``radius_mm`` in semi-diameter, as wide an aperture as that.

    For "Float By Stop Size" the stop is the entrance pupil, so its semi-diameter is the pupil's;
    a clear aperture on the stop would also block every ray beyond the file's own pupil, so it is
    made circular and as large. Everything is read back.
    """
    surface = probe.oss.LDE.GetSurfaceAt(STOP_SURFACE)
    # A file may give the stop a mechanical semi-diameter (Cousa's is 10 mm). A clear
    # semi-diameter beyond it makes Zemax call the system invalid ("Invalid mechanical
    # semi-diameter value") and trace every ray as zeros, so the mount is widened first.
    if float(surface.MechanicalSemiDiameter) < radius_mm:
        surface.MechanicalSemiDiameterCell.MakeSolveFixed()
        surface.MechanicalSemiDiameter = radius_mm
    surface.SemiDiameterCell.MakeSolveFixed()
    surface.SemiDiameter = radius_mm
    circular = zos.ZOSAPI.Editors.LDE.SurfaceApertureTypes.CircularAperture
    wanted = surface.ApertureData.CreateApertureTypeSettings(circular)
    wanted._S_CircularAperture.MaximumRadius = radius_mm  # noqa: SLF001
    surface.ApertureData.ChangeApertureTypeSettings(wanted)
    probe.oss.update_status()
    held = surface.ApertureData.CurrentTypeSettings._S_CircularAperture  # noqa: SLF001
    if (
        str(surface.ApertureData.CurrentType) != "CircularAperture"
        or abs(float(surface.SemiDiameter) - radius_mm) > 1e-9
        or abs(float(held.MaximumRadius) - radius_mm) > 1e-9
        or float(surface.MechanicalSemiDiameter) < radius_mm - 1e-9
    ):
        raise RuntimeError(f"the stop did not take a radius of {radius_mm} mm")
    status = str(probe.oss.update_status() or "Okay")
    if status.strip().lower() != "okay":
        raise RuntimeError(f"after the stop was widened to {radius_mm} mm, Zemax says: {status}")


def widen(probe: Probe, settings: dict[str, Any], name: str = "") -> dict[str, float]:
    """Enlarge the entrance pupil and the largest field to the domain to be sampled.

    The largest field is ``FIELD_FACTOR`` times the file's, or the lens's own
    (``SAMPLED_FIELD_DEG``) where the vendor's usable range is wider.
    """
    if "Angle" not in str(settings["field_type"]):
        raise RuntimeError(f"expected field angles, not {settings['field_type']}")
    own_radius_mm = entrance_pupil_radius_mm(settings, read_surfaces(probe))
    radius_mm = own_radius_mm + PUPIL_MARGIN_MM
    largest_deg = max(math.hypot(f["x"], f["y"]) for f in settings["fields"]) * FIELD_FACTOR
    for part, sampled_deg in SAMPLED_FIELD_DEG.items():
        if part.lower() in name.lower():
            largest_deg = max(largest_deg, sampled_deg)
    data = probe.oss.SystemData
    if str(settings["aperture_type"]) == FLOAT_BY_STOP_SIZE:
        set_stop_radius(probe.zos, probe, radius_mm)
    else:
        data.Aperture.ApertureValue = 2.0 * radius_mm
    last = data.Fields.GetField(data.Fields.NumberOfFields)
    last.X, last.Y = 0.0, largest_deg
    return {"pupil_radius_mm": radius_mm, "largest_field_deg": largest_deg}


def check_traceable(probe: Probe, stage: str) -> None:
    """Trace the on-axis chief ray and a pupil-edge ray to the stop at the first wavelength;
    stop, naming ``stage`` (what was just changed), if Zemax cannot trace the system or gives
    a ray with no direction. Every value Zemax gave is in the message."""
    rays = [(0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)]
    try:
        traced = probe.trace(rays, STOP_SURFACE, 1)
    except RuntimeError as error:
        raise RuntimeError(f"{stage}: {error}") from error
    if any(not result.get("n") for result in traced):
        raise RuntimeError(
            f"{stage}: Zemax gives a ray with no direction at the stop (surface {STOP_SURFACE}); "
            f"rays {rays}, results {traced}; system status: {probe.status()}"
        )


def check_domain(probe: Probe, domain: dict[str, float], wave: int = 1, waves: int = 1) -> None:
    """Check that Zemax launches rays where the widened domain says: the pupil's edge at the
    stop's radius, and the largest field at its angle. A fit that finds the rays elsewhere
    (``fit_blackbox.fit_wavelength``) has been made from the wrong samples, so stop first.

    The four check rays are first traced at every wavelength (1 to ``waves``): a ray Zemax
    does not trace comes back as zeros, so its error and vignetting codes are reported, with the
    wavelengths at which it fails, instead of being read as a position.

    Raises
    ------
    RuntimeError
        If Zemax does not trace a check ray, or a ray is more than ``CHECK_TOLERANCE_MM`` (or in
        direction, the same number) away.
    """
    rays = [
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, -1.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, -1.0, 0.0, 0.0),
    ]
    failures = []
    for number in range(1, max(waves, wave) + 1):
        for ray, result in zip(rays, probe.trace(rays, STOP_SURFACE, number), strict=True):
            if result.get("error") or result.get("vignette") or not result.get("n"):
                failures.append(f"wavelength {number}, (hx, hy, px, py) = {ray}: {result}")
    if failures:
        raise RuntimeError(
            f"after widening to {domain}, Zemax does not trace these rays to the stop "
            f"(surface {STOP_SURFACE}); system status: {probe.status()}; "
            + "; ".join(failures[:8])
            + (f"; and {len(failures) - 8} more" if len(failures) > 8 else "")
        )
    traced = probe.trace(rays, STOP_SURFACE, wave)
    radius, tangent = domain["pupil_radius_mm"], math.tan(math.radians(domain["largest_field_deg"]))
    wanted = [
        ("x", traced[0]["x"], radius),
        ("y", traced[1]["y"], -radius),
        ("m / n", traced[2]["m"] / traced[2]["n"], tangent),
        ("m / n", traced[3]["m"] / traced[3]["n"], -tangent),
    ]
    for name, found, expected in wanted:
        if abs(found - expected) > CHECK_TOLERANCE_MM:
            raise RuntimeError(
                f"after widening, Zemax launches {name} = {found} where {expected} was wanted: "
                f"{domain}"
            )


def band_names(name: str) -> list[str]:
    """The bands ``--range`` samples a lens in: ``INFRARED`` (the lens's ``RANGES`` entry) first,
    then any in ``EXTRA_BANDS``. A lens with no extra band has the one, and no folder for it."""
    found = [part for part in EXTRA_BANDS if part.lower() in name.lower()]
    return [INFRARED, *EXTRA_BANDS[found[0]]] if found else [INFRARED]


def range_wavelengths(name: str, authored: list[float], band: str = INFRARED) -> list[float]:
    """The wavelengths to sample with ``--range``, in um, ascending.

    For an ``EXTRA_BANDS`` band, its list. Otherwise: the file's own and ``REQUIRED_UM`` always
    (the lens's own, ``REQUIRED_BY_LENS``, if it has one); then ``BETWEEN_UM``
    (``BETWEEN_BY_LENS``) and wavelengths spread over the lens's range, crowding towards its ends
    (Chebyshev points in 1 / wavelength, which suits interpolation by a polynomial), where there
    is none within 4 nm already.
    """
    extra = [part for part in EXTRA_BANDS if part.lower() in name.lower()]
    if band != INFRARED:
        if not extra or band not in EXTRA_BANDS[extra[0]]:
            raise RuntimeError(f"{name} has no band {band!r}")
        listed = sorted(EXTRA_BANDS[extra[0]][band])
        if len(listed) > ZEMAX_MOST_WAVELENGTHS:
            raise RuntimeError(f"{len(listed)} wavelengths are more than Zemax holds")
        return listed
    found = [part for part in RANGES if part.lower() in name.lower()]
    if len(found) != 1:
        raise RuntimeError(f"no wavelength range is given for {name}")
    shortest, longest, count = RANGES[found[0]]
    required = REQUIRED_BY_LENS.get(found[0], REQUIRED_UM)
    between = BETWEEN_BY_LENS.get(found[0], BETWEEN_UM)
    middle, half = (1 / shortest + 1 / longest) / 2, (1 / shortest - 1 / longest) / 2
    spread = [1 / (middle + half * math.cos(math.pi * k / (count - 1))) for k in range(count)]
    wavelengths: list[float] = []
    for um in [*authored, *required]:
        if all(abs(um - other) > 1e-6 for other in wavelengths):
            wavelengths.append(um)
    for um in [*spread, *between]:
        if all(abs(um - other) > 0.004 for other in wavelengths):
            wavelengths.append(round(um, 6))
    if len(wavelengths) > ZEMAX_MOST_WAVELENGTHS:
        raise RuntimeError(f"{len(wavelengths)} wavelengths are more than Zemax holds")
    return sorted(wavelengths)


def refused_wavelengths(probe: Probe, box: int, wavelengths_um: list[float]) -> list[float]:
    """Which of ``wavelengths_um`` the black box refuses: Zemax gives an error (or no direction)
    for a ray at the box's output. The wavelengths are set in the system, one wavelength number
    each, so there are at most ``ZEMAX_MOST_WAVELENGTHS`` of them."""
    set_wavelengths(probe, wavelengths_um)
    rays = [(0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.9), (0.0, 0.9, 0.9, 0.0), (0.0, 0.9, -0.9, 0.0)]
    refused = []
    for number, um in enumerate(wavelengths_um, start=1):
        traced = probe.trace(rays, box + 1, number)
        if any(result.get("error") or not result.get("n") for result in traced):
            refused.append(um)
    return refused


def shortest_working_um(probe: Probe, box: int, shortest_um: float, longest_um: float) -> float:
    """The shortest wavelength from ``shortest_um`` to ``longest_um`` (in steps of
    ``FALLBACK_STEP_UM``) from which the black box works at every longer step.

    Raises
    ------
    RuntimeError
        If the box refuses a wavelength above one it takes (it would need more than a shorter
        limit), or refuses every wavelength.
    """
    steps = int(round((longest_um - shortest_um) / FALLBACK_STEP_UM))
    scan = [round(shortest_um + k * FALLBACK_STEP_UM, 6) for k in range(steps + 1)]
    refused = [um for um in scan if refused_wavelengths(probe, box, [um])]
    if not refused:
        return scan[0]
    if len(refused) == len(scan):
        raise RuntimeError(
            f"Zemax's black box refuses every wavelength from {scan[0]:g} to {scan[-1]:g} um: "
            "nothing in the visible can be sampled. Send this message (do not change anything "
            "in OpticStudio)."
        )
    if len(refused) != scan.index(refused[-1]) + 1:
        raise RuntimeError(
            "the black box refuses wavelengths that are not only the shortest ones: "
            f"{', '.join(f'{um:g}' for um in refused[:12])}"
            f"{' ...' if len(refused) > 12 else ''} um. Send this message (do not change "
            "anything in OpticStudio)."
        )
    return scan[len(refused)]


def fall_back_to_working(
    probe: Probe, box: int, wavelengths_um: list[float], first_infrared_um: float
) -> tuple[list[float], dict[str, Any] | None]:
    """``wavelengths_um`` with those the black box refuses removed from the short end.

    Returns the wavelengths to sample (every one traced, the shortest the shortest that works
    among steps of ``FALLBACK_STEP_UM``), and what was done (None if the box refused none). It
    is a scripted fall-back, for Rob: the glass data behind a vendor's black box may not reach
    the shortest wavelength asked, and he is never asked to set anything in OpticStudio by hand.

    Raises
    ------
    RuntimeError
        If the box works only from ``first_infrared_um`` (no visible wavelength), or refuses a
        wavelength in the middle of the list.
    """
    if not refused_wavelengths(probe, box, wavelengths_um):
        return wavelengths_um, None
    # With one wavelength out of its range in the table the box gave an error at every wavelength
    # (Cousa, visible: all 16 were reported refused, and all were traced once 0.40 was dropped),
    # so the wavelengths it refuses are those it refuses on their own.
    refused = [um for um in wavelengths_um if refused_wavelengths(probe, box, [um])]
    if not refused:
        raise RuntimeError(
            "Zemax's black box gives an error for the wavelengths set together but for none of "
            "them alone. Send this message (do not change anything in OpticStudio)."
        )
    shortest = shortest_working_um(probe, box, wavelengths_um[0], wavelengths_um[-1])
    if shortest >= first_infrared_um:
        raise RuntimeError(
            f"Zemax's black box refuses {', '.join(f'{um:g}' for um in refused)} um, and works "
            f"only from {shortest:g} um, which is no further than the infrared ({first_infrared_um:g} "
            "um): nothing in the visible can be sampled. Send this message (do not change anything "
            "in OpticStudio)."
        )
    kept = [um for um in wavelengths_um if um > shortest + 1e-9]
    used = sorted({shortest, *kept})
    still = refused_wavelengths(probe, box, used)
    if still:
        raise RuntimeError(f"the box still refuses {still} um from {shortest:g} um")
    done = {
        "asked_shortest_um": wavelengths_um[0],
        "used_shortest_um": shortest,
        "refused_um": refused,
        "dropped_um": [um for um in wavelengths_um if um not in used],
    }
    notice = (
        f"WARNING: Zemax's black box refuses {', '.join(f'{um:g}' for um in refused)} um. "
        f"Sampled from {shortest:g} um instead, the shortest that works (steps of "
        f"{FALLBACK_STEP_UM:g} um); {len(done['dropped_um'])} shorter wavelengths were dropped. "
        "Nothing to do by hand: send back the whole output."
    )
    print(f"  {notice}")
    NOTICES.append(notice)
    return used, done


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
    probe: Probe, settings: dict[str, Any], wavelengths_um: list[float], to_surface: int
) -> tuple[list[dict[str, Any]], dict[str, np.ndarray]]:
    """Zemax's own numbers for the file as it is: what a surrogate is to be validated against.

    For each wavelength and file field: rays of ``reference_pupil`` traced to ``to_surface``, with
    Zemax's OPD, and the RMS spot and wavefront operands (at the image).

    ``to_surface`` is the surface at the end of the air gap behind the box's output plane
    (``box + 2``): the file's image for the Thorlabs boxes, where the fit's air propagation
    (``fit_blackbox.reference_check``) lands, and the front of Cousa's coverslip, where the glass
    and water that follow are not the surrogate's business.
    """
    image = to_surface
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


def traced_message(wavelength_um: float, entry: dict[str, Any], counts: dict[str, int]) -> str:
    """One line saying how many of the rays drawn at a wavelength Zemax traced (and so are in
    the samples); the rest are outside the rays the black box accepts and are left out."""
    parts = [
        f"{entry[f'{name}_rays_traced']} of {count} {name} rays "
        f"({100 * entry[f'{name}_rays_traced'] / count:.0f} %)"
        for name, count in counts.items()
    ]
    return f"{wavelength_um:g} um: traced {' and '.join(parts)}; the rest are outside the box's accepted rays"


def sample_system(
    probe: Probe,
    output: Path,
    name_of_lens: str,
    over_range: bool,
    band: str = INFRARED,
    field_angles: list[float] | None = None,
) -> dict[str, Any]:
    """Check, then sample, the loaded system at each wavelength.

    With ``over_range`` the wavelengths are those of the lens's ``band`` (``range_wavelengths``);
    a black box that refuses the shortest ones of a band is sampled from the shortest it takes
    (``fall_back_to_working``), which is written to ``info.json`` as ``wavelength_fall_back``.
    """
    settings_as_authored = read_settings(probe)
    unfolded = unfold_before_box(probe)
    if field_angles:
        set_field_angles(probe, field_angles)
    field_angles_deg = field_angles or fields_as_angles(probe)
    surfaces = read_surfaces(probe)
    settings = read_settings(probe)
    box = box_surface(surfaces)
    first = surfaces[1]
    if not first["is_stop"] or box < 2:
        raise RuntimeError("expected a stop on surface 1, in front of the box")
    info: dict[str, Any] = {
        "surfaces": surfaces,
        "settings_as_authored": settings_as_authored,
        "unfolded_before_box": unfolded,
        "field_angles_deg": field_angles_deg,  # None where the file gives angles itself
        "operands": {name: probe.operand(name) for name in OPERANDS},
        "box_surface": box,
        "output_surface": box + 1,
        "random_seed": RANDOM_SEED,
        "columns": {"input, output": RAY_KEYS, "normalised": ["hx", "hy", "px", "py"]},
        "path_mm": "optical path from the ray's point on surface 1 to the output surface",
        "band": band,
        "wavelengths": [],
    }
    wavelengths_um = settings["wavelengths_um"]
    counts = {"fit": FIT_RAYS, "test": TEST_RAYS}
    check_traceable(probe, "the lens file as loaded")
    if over_range:
        wavelengths_um = range_wavelengths(name_of_lens, wavelengths_um, band)
        counts = {"fit": RANGE_FIT_RAYS, "test": RANGE_TEST_RAYS}
        if band != INFRARED:
            wavelengths_um, fall_back = fall_back_to_working(
                probe, box, wavelengths_um, FIRST_INFRARED_UM
            )
            if fall_back:
                info["wavelength_fall_back"] = fall_back
        set_wavelengths(probe, wavelengths_um)
        check_traceable(probe, f"after setting the sampling wavelengths {wavelengths_um} um")
    # Before the pupil and fields are widened: the file's own
    if box + 2 >= len(surfaces):
        raise RuntimeError(f"expected a surface behind the box's output plane, not {surfaces[-1]}")
    reference_rows, reference_arrays = reference(probe, settings, wavelengths_um, box + 2)
    info["reference"] = reference_rows
    info["domain"] = widen(probe, settings, name_of_lens)
    check_traceable(probe, f"after widening the pupil and field to {info['domain']}")
    check_domain(probe, info["domain"], waves=len(wavelengths_um))

    generator = np.random.default_rng(RANDOM_SEED)
    arrays: dict[str, np.ndarray] = dict(reference_arrays)
    # The same rays at every wavelength, so that a fit's own error varies smoothly with it
    drawn = {name: random_rays(generator, count) for name, count in counts.items()}
    # Small fields and pupil points for the check, so that most of its rays are traced. Every
    # wavelength is checked before any is sampled: a box that refuses one (the end of its range)
    # is found in seconds, not after the others have been sampled.
    checks = {
        wave: check_samples(probe, 0.6 * random_rays(generator, CHECK_RAYS), box, wave)
        for wave in range(1, len(wavelengths_um) + 1)
    }
    for wave, wavelength_um in enumerate(wavelengths_um, start=1):
        entry = {"number": wave, "um": wavelength_um, "check": checks[wave]}
        for name, rays in drawn.items():
            sampled = trace_samples(probe, rays, box + 1, wave)
            entry[f"{name}_rays_traced"] = int((sampled["error"] == 0).sum())
            arrays.update({f"w{wave}_{name}_{key}": value for key, value in sampled.items()})
        info["wavelengths"].append(entry)
        print(f"    {traced_message(wavelength_um, entry, counts)}")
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


def sample_design(
    zos: Any,
    oss: Any,
    design_dir: Path,
    output: Path,
    over_range: bool,
    only_band: str | None = None,
) -> bool:
    """Open a design's vendor files as ``make_zemax_reference.py`` does and sample its box;
    return whether it worked. Results are in ``output / <design name>``.

    A lens with ``EXTRA_BANDS`` is sampled over a range in one run per band (the file opened
    afresh for each, as sampling changes the system), each in ``<design name>/<band>/``; with
    ``only_band``, that band only.
    """
    print(design_dir.name)
    probe = Probe(zos, oss)
    names = band_names(design_dir.name) if over_range else [INFRARED]
    if only_band:
        names = [only_band]
    banded = over_range and len(band_names(design_dir.name)) > 1
    worked = True
    for band in names:
        destination = output / design_dir.name / (band if banded else "")
        destination.mkdir(parents=True, exist_ok=True)
        if banded:
            print(f"  band {band}")
        information: dict[str, Any] = {"name": design_dir.name, "opticstudio": str(zos.version)}
        try:
            settings = load_settings(design_dir)
            information["archive"] = Path(settings.get("zar") or settings["zmx"]).name
            with opened_lens_file(zos, oss, design_dir, settings) as (source, record):
                information["vendor_files"] = record
                load_lens_file(probe, source)
                if zemax_replaced_glass.SETTING in settings:  # as make_zemax_reference runs it
                    plan = settings[zemax_replaced_glass.SETTING]
                    information["replaced_glass"] = zemax_replaced_glass.replace_glass(
                        zos, probe.oss, plan
                    )
                own = settings.get("own_fields", {})
                angles = own["fields_y"] if own.get("unfold_before_box") else None
                information.update(
                    sample_system(probe, destination, design_dir.name, over_range, band, angles)
                )
        except (Exception, SystemExit):  # noqa: BLE001  (OpticStudio raises .NET exceptions of many kinds)
            information["failed"] = traceback.format_exc()
            print(information["failed"])
            worked = False
        (destination / "info.json").write_text(json.dumps(information, indent=1), encoding="utf-8")
    return worked


def main() -> int:
    """Sample every forward archive, or the named designs."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--files", type=Path, default=Path(__file__).resolve().parents[2] / "blackbox_files"
    )
    parser.add_argument("--only", help="only archives whose name contains this")
    parser.add_argument("--range", action="store_true", help="sample across a wavelength range")
    parser.add_argument(
        "--band", help="with --range and --design: only this band (see EXTRA_BANDS)"
    )
    parser.add_argument(
        "--design", nargs="+", help="designs in designs/blackbox/ (instead of the archives)"
    )
    arguments = parser.parse_args()
    designs = [find_design(name) for name in arguments.design or []]
    archives = []
    if not designs:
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
    failed += [
        d.name
        for d in designs
        if not sample_design(zos, oss, d, output, arguments.range, arguments.band)
    ]
    total = len(archives) + len(designs)
    print(f"Finished: {total - len(failed)} of {total} lenses sampled.")
    for name in failed:
        print(f"  FAILED: {name}")
    for notice in NOTICES:
        print(notice)
    print(f"Results in {output}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
