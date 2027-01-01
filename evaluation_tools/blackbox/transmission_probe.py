"""What OpticStudio gives for the transmission of a vendor's black box (RayCrafter #289).

A surrogate (``FORMAT.md``) holds where rays go, not how much light they lose, and the box's
glass and coatings are encrypted. RayCrafter can give a black box's group delay dispersion from the
surrogate, but its transmission only if Zemax itself says something about it. This asks
OpticStudio: it traces the same rays to the surface before the box, to the box's output plane and
to the image, unpolarised and polarised (a polarised trace applies coatings and Fresnel losses; an
unpolarised one may not), at every wavelength the surrogate was sampled at, and records the ray
intensities. It is run through ``probe_blackbox.py --transmission`` (``main`` there), on the
Windows PC that has OpticStudio, and writes ``transmission.json`` beside ``probe.json``.

Controls, since an intensity of 1 could mean "no loss" or "this trace does not model loss":

- the surfaces behind the box, if there are any (Cousa's file has a BK7 coverslip and water behind
  it): their loss must show in the polarised trace (bare glass reflects about 4 %);
- a long path in that glass (``THICK_GLASS_MM`` of it, on axis): its bulk absorption must show in
  the traces that model absorption.

A second, independent route is OpticStudio's own Polarization Transmission analysis
(``AnalysisIDM.Transmission``: Analyze > Polarization > Transmission), which reports the
transmission per field and wavelength, run on the whole system and then on the system cut off
after the box's output plane. Its text and, through ZOSPy's ``PolarizationTransmission``, its
numbers are recorded. Either route answering is enough.

Nothing in the black box is read or changed. The thick-glass control changes the loaded system
(a temporary copy), after everything else is measured.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from probe_blackbox import PUPIL_POINTS, Probe, box_span, field_points, plain

# Intensity differs from 1 by less than this: Zemax gives the box no loss at all
LOSSLESS_TOLERANCE = 1e-6
# A control sees loss when the intensity is at least this much below 1
CONTROL_SEES_LOSS = 1e-4
THICK_GLASS_MM = 100.0
JONES_VECTORS = {"x": (1.0, 0.0), "y": (0.0, 1.0)}


def intensities(results: list[dict[str, Any]]) -> list[float | None]:
    """The intensity of each traced ray; None where there was an error or the ray was vignetted."""
    return [
        r["intensity"]
        if r["error"] == 0 and r["vignette"] == 0 and r["intensity"] is not None
        else None
        for r in results
    ]


def ratios(after: list[float | None], before: list[float | None]) -> list[float | None]:
    """The share of the light that gets from one surface to the next, ray by ray."""
    return [
        a / b if a is not None and b is not None and b > 0.0 else None
        for a, b in zip(after, before)
    ]


def spread(values: list[float | None]) -> dict[str, float | None]:
    """The smallest, mean and largest of the values that exist."""
    found = [v for v in values if v is not None and math.isfinite(v)]
    if not found:
        return {"min": None, "mean": None, "max": None, "count": 0}
    return {
        "min": min(found),
        "mean": sum(found) / len(found),
        "max": max(found),
        "count": len(found),
    }


def measure(probe: Probe, rays: list[tuple], surfaces: dict[str, int], wave: int) -> dict[str, Any]:
    """The intensity of each ray at each named surface, in each kind of trace.

    ``surfaces`` maps a name ("before", "after_box", "image") to a surface number. A trace that
    fails is recorded as an error under its own key, and the others go on.
    """
    found: dict[str, Any] = {"unpolarised": {}, "polarised_x": {}, "polarised_y": {}, "errors": {}}
    for name, surface in surfaces.items():
        kinds = {"unpolarised": lambda s=surface: probe.trace(rays, s, wave)}
        for axis, jones in JONES_VECTORS.items():
            kinds[f"polarised_{axis}"] = lambda s=surface, j=jones: probe.trace_polarised(
                rays, s, wave, j
            )
        for kind, run in kinds.items():
            try:
                found[kind][name] = intensities(run())
            except Exception as error:  # noqa: BLE001  (a .NET exception, or Zemax's own)
                found["errors"][f"{kind} to {name}"] = f"{type(error).__name__}: {error}"
    return found


def transmissions(measured: dict[str, Any]) -> dict[str, dict[str, list[float | None]]]:
    """From ``measure``: for the box (before to its output plane) and for what is behind it (output
    plane to image), the share passed by each ray, unpolarised and polarised (the two Jones
    vectors averaged: unpolarised light)."""
    shares: dict[str, dict[str, list[float | None]]] = {"box": {}, "behind": {}}
    for part, (start, end) in {
        "box": ("before", "after_box"),
        "behind": ("after_box", "image"),
    }.items():
        for kind in ("unpolarised", "polarised_x", "polarised_y"):
            first, last = measured[kind].get(start), measured[kind].get(end)
            if first is not None and last is not None:
                shares[part][kind] = ratios(last, first)
        x, y = shares[part].get("polarised_x"), shares[part].get("polarised_y")
        if x is not None and y is not None:
            shares[part]["polarised"] = [
                None if a is None or b is None else (a + b) / 2.0 for a, b in zip(x, y)
            ]
    return shares


def rays_to_trace(settings: dict[str, Any]) -> tuple[list[tuple], list[dict[str, Any]]]:
    """The rays (hx, hy, px, py) and a label for each: the file's fields, each with the chief
    ray and the probe's usual pupil points."""
    rays, labels = [], []
    for number, (hx, hy) in enumerate(field_points(settings), start=1):
        for px, py in PUPIL_POINTS:
            rays.append((hx, hy, px, py))
            labels.append({"field": number, "chief": px == 0.0 and py == 0.0})
    return rays, labels


def transmission_rows(
    probe: Probe, box: int, last: int, settings: dict[str, Any], wavelengths_um: list[float]
) -> list[dict[str, Any]]:
    """One row per wavelength: the box's and the glass behind it's transmission, for every ray."""
    image = probe.oss.LDE.NumberOfSurfaces - 1
    surfaces = {"before": box - 1, "after_box": last + 1, "image": image}
    rays, labels = rays_to_trace(settings)
    rows = []
    for wave, um in enumerate(wavelengths_um, start=1):
        measured = measure(probe, rays, surfaces, wave)
        shares = transmissions(measured)
        chief = [i for i, label in enumerate(labels) if label["chief"]]
        row: dict[str, Any] = {"wavelength": wave, "um": um, "errors": measured["errors"]}
        for part, kinds in shares.items():
            row[part] = {
                kind: {
                    "all_rays": spread(values),
                    "chief_rays": spread([values[i] for i in chief]),
                    "chief_ray_by_field": [values[i] for i in chief],
                }
                for kind, values in kinds.items()
            }
        row["intensity_before_box"] = measured["unpolarised"].get("before")
        rows.append(row)
        print(f"    {um} um done")
    return rows


def thick_glass_control(probe: Probe, box: int, wave: int) -> dict[str, Any]:
    """The on-axis chief ray's intensity at the image, unpolarised and polarised, with the glass
    surface behind the box as thick as in the file and then ``THICK_GLASS_MM`` thick.

    Changes the loaded system. Records why it cannot be done, if there is no glass behind the box.
    """
    lens_data = probe.oss.LDE
    image = lens_data.NumberOfSurfaces - 1
    glass = next(
        (
            number
            for number in range(box + 2, image)
            if str(plain(lens_data.GetSurfaceAt(number).Material) or "").strip()
            and lens_data.GetSurfaceAt(number).Thickness > 0.0
        ),
        None,
    )
    if glass is None:
        return {"done": False, "why": "no glass surface behind the box to make thick"}
    surface = lens_data.GetSurfaceAt(glass)
    material, thickness = str(plain(surface.Material)), float(surface.Thickness)
    axis = [(0.0, 0.0, 0.0, 0.0)]

    def at_image() -> dict[str, float | None]:
        kinds = {
            "unpolarised": intensities(probe.trace(axis, image, wave))[0],
            "polarised": None,
        }
        both = [
            intensities(probe.trace_polarised(axis, image, wave, j))[0]
            for j in JONES_VECTORS.values()
        ]
        if None not in both:
            kinds["polarised"] = sum(both) / 2.0
        return kinds

    normal = at_image()
    surface.Thickness = THICK_GLASS_MM
    thick = at_image()
    surface.Thickness = thickness
    passed = {
        kind: None if normal[kind] is None or thick[kind] is None else thick[kind] / normal[kind]
        for kind in normal
    }
    return {
        "done": True,
        "surface": glass,
        "material": material,
        "thickness_mm": thickness,
        "thick_mm": THICK_GLASS_MM,
        "image_intensity": {"normal": normal, "thick": thick},
        "share_passed_by_the_extra_glass": passed,
    }


def reading(rows: list[dict[str, Any]], control: dict[str, Any] | None) -> list[str]:
    """What the numbers say, in plain sentences (checked by a person against the rows)."""
    lines = []

    def extremes(part: str, kind: str) -> tuple[float | None, float | None]:
        values = [row[part][kind]["all_rays"] for row in rows if kind in row.get(part, {})]
        lows = [v["min"] for v in values if v["min"] is not None]
        highs = [v["max"] for v in values if v["max"] is not None]
        return (min(lows) if lows else None, max(highs) if highs else None)

    def lossless(low: float | None, high: float | None) -> bool | None:
        if low is None or high is None:
            return None
        return abs(low - 1.0) < LOSSLESS_TOLERANCE and abs(high - 1.0) < LOSSLESS_TOLERANCE

    verdicts = {}
    for kind in ("unpolarised", "polarised"):
        low, high = extremes("box", kind)
        verdicts[kind] = lossless(low, high)
        if low is None:
            lines.append(f"The {kind} trace through the box gave no usable rays (see the errors).")
        else:
            lines.append(
                f"Box transmission, {kind} trace, all rays and wavelengths: {low:.6f} to {high:.6f}"
                f" ({'no loss at all' if verdicts[kind] else 'loss'})."
            )
    behind_low, behind_high = extremes("behind", "polarised")
    if behind_low is not None:
        sees = behind_low < 1.0 - CONTROL_SEES_LOSS
        meaning = (
            "the polarised trace models surface loss"
            if sees
            else "NO LOSS EVEN THERE: the polarised trace may not model surface loss"
        )
        lines.append(
            f"Control, the surfaces and glass behind the box, polarised: {behind_low:.4f} to "
            f"{behind_high:.4f} ({meaning})."
        )
    unpolarised_low, _ = extremes("behind", "unpolarised")
    if unpolarised_low is not None:
        meaning = (
            "it models surface loss too"
            if unpolarised_low < 1.0 - CONTROL_SEES_LOSS
            else "unpolarised intensity ignores surface loss"
        )
        lines.append(f"Same control, unpolarised: lowest {unpolarised_low:.4f} ({meaning}).")
    if control and control.get("done"):
        shares = control["share_passed_by_the_extra_glass"]
        lines.append(
            f"Control, {control['thick_mm']:g} mm of {control['material']} on axis: passed "
            f"{shares['unpolarised']} unpolarised, {shares['polarised']} polarised "
            "(below 1: that trace models bulk absorption)."
        )
    elif control:
        lines.append(f"Thick-glass control not done: {control['why']}.")
    if (
        verdicts.get("polarised") is True
        and behind_low is not None
        and behind_low < 1.0 - CONTROL_SEES_LOSS
    ):
        lines.append(
            "So Zemax's box is LOSSLESS where its own bare glass is not: Zemax models no loss "
            "inside the box (a Zemax-side approximation: the real lens has coatings and glass)."
        )
    elif verdicts.get("polarised") is False:
        lines.append("Zemax's box has loss: its transmission against wavelength can be stored.")
    return lines


ANALYSIS_VARIANTS = {
    "unpolarized": {"unpolarized": True},
    "jones_x": {"unpolarized": False, "jx": 1.0, "jy": 0.0},
    "jones_y": {"unpolarized": False, "jx": 0.0, "jy": 1.0},
}


def analysis_text(probe: Probe, scratch: Path) -> str:
    """The Transmission analysis window's text (as OpticStudio shows it, default settings).

    The system's wavelengths are those set for the probe, so the text covers each of them.
    """
    ids = probe.zos.ZOSAPI.Analysis.AnalysisIDM
    analysis = probe.oss.Analyses.New_Analysis(ids.Transmission)
    try:
        analysis.ApplyAndWaitForCompletion()
        target = scratch / "transmission_analysis.txt"
        analysis.GetResults().GetTextFile(str(target))
        raw = target.read_bytes()
    finally:
        analysis.Close()
    for encoding in ("utf-16", "utf-8", "cp1252"):  # OpticStudio writes UTF-16
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def zospy_transmission(oss: Any, **settings: Any) -> dict[str, Any]:
    """ZOSPy's parsed ``PolarizationTransmission`` result (per field and wavelength) as JSON data.

    Raises whatever ZOSPy raises (an older ZOSPy has no such class; it parses only some layouts).
    """
    from zospy.analyses.polarization import PolarizationTransmission

    result = PolarizationTransmission(**settings).run(oss)
    return json.loads(result.to_json())


def transmission_analysis(probe: Probe, scratch: Path, label: str) -> dict[str, Any]:
    """Zemax's Transmission analysis on the loaded system: the text, and ZOSPy's numbers for
    unpolarised light and for each Jones vector. Every part is tried on its own; a part that fails
    is recorded with its error."""
    found: dict[str, Any] = {"system": label, "errors": {}}
    steps = {"text": lambda: analysis_text(probe, scratch)}
    for name, settings in ANALYSIS_VARIANTS.items():
        steps[f"zospy {name}"] = lambda s=settings: zospy_transmission(probe.oss, **s)
    for step, run in steps.items():
        try:
            found[step] = run()
        except Exception as error:  # noqa: BLE001  (a .NET exception, or ZOSPy's own)
            found["errors"][step] = f"{type(error).__name__}: {error}"
    return found


def cut_after(probe: Probe, last: int) -> int:
    """Remove the surfaces between ``last`` and the image, so ``last`` is traced to the image.

    Changes the loaded system for good: do it after everything else. Returns how many went.
    """
    lens_data = probe.oss.LDE
    count = lens_data.NumberOfSurfaces - 1 - (last + 1)
    if count > 0:
        lens_data.RemoveSurfacesAt(last + 1, count)
    return max(count, 0)


def analyses_of_the_box(probe: Probe, scratch: Path, box: int) -> dict[str, Any]:
    """The Transmission analysis of the whole system, then of the system cut off after the box's
    output plane (so only the box is in it). The second changes the loaded system."""
    whole = transmission_analysis(probe, scratch, "whole system")
    removed = cut_after(probe, box + 1)
    box_only = transmission_analysis(probe, scratch, f"cut after surface {box + 1}")
    box_only["surfaces_removed"] = removed
    return {"whole_system": whole, "box_only": box_only}


def probe_transmission_loaded(
    probe: Probe,
    name_of_lens: str,
    surfaces: list[dict[str, Any]],
    settings: dict[str, Any],
    scratch: Path | None = None,
) -> None:
    """Everything asked of a loaded system, each step on its own (as ``probe_loaded``).

    Sets the system's wavelengths to those the lens's surrogate is sampled at
    (``sample_blackbox.range_wavelengths``).
    """
    from sample_blackbox import range_wavelengths, set_wavelengths

    span = probe.attempt("box span", lambda: box_span(probe, surfaces))
    if not span or span[0] < 2:
        return
    box, last = span
    wavelengths_um = probe.attempt(
        "wavelengths", lambda: range_wavelengths(name_of_lens, settings["wavelengths_um"])
    )
    if not wavelengths_um:
        return
    probe.attempt("set wavelengths", lambda: set_wavelengths(probe, wavelengths_um) or True)
    rows = probe.attempt(
        "transmission", lambda: transmission_rows(probe, box, last, settings, wavelengths_um)
    )
    control = probe.attempt("thick glass control", lambda: thick_glass_control(probe, last, 1))
    if scratch is not None:  # last: it cuts the system short
        probe.attempt("transmission analysis", lambda: analyses_of_the_box(probe, scratch, last))
    if rows:
        lines = reading(rows, control)
        probe.found["reading"] = lines
        print("\n".join(f"    {line}" for line in lines))
