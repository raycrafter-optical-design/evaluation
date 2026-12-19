"""The evaluation plane rows of a design made in RayCrafter (raycrafter #245).

RayCrafter's analyses at a plane inside the design against Zemax's, in the two ways the Zemax run
makes them (``from_raycrafter/evaluation_plane_comparison.py``): its image moved to the plane
(``truncated``), and its whole system analysed at a dummy surface there (``whole_design``). Each
has the rows of the image-plane comparison, with the label said to be at the plane, and the same
tolerances. Until Zemax has been run with the plane's settings each system has one row that says
so, with no verdict.

The whole system's wavefront, Strehl ratio and MTF are shown but not scored: at a surface that is
not the image, Zemax's Wavefront Map, FFT PSF and FFT MTF leave out the defocus between that
surface and the beam's paraxial focus (``NOT_COMPARABLE_DETAIL``; log.md, review of round 12).
"""

from __future__ import annotations

import numpy as np

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.raycrafter_image_rows import (
    distortion_rows,
    mtf_rows,
    spot_rows,
    wavefront_rows,
)
from evaluation_tools.pages.raycrafter_rows import (
    chief_ray_row,
    field_curvature_rows,
    paired_ray_rows,
    stopped_rows,
    unpaired_rays_row,
    vignetting_declined_rows,
)
from evaluation_tools.pages.rows import (
    WAVEFRONT_MAP_PLANE_NOTE,
    join_notes,
    node_wavefront_note,
    not_given,
    row,
    spot_row,
    wavefront_row,
    with_detail,
)

PREFIX = {
    "truncated": "Evaluation plane, Zemax's image moved there",
    "whole_design": "Evaluation plane, Zemax's whole system analysed there",
}
WHOLE_DESIGN_LIMITS = (
    "Zemax's Spot Diagram, ray fans, Huygens PSF and field operands have no Surface setting, so "
    "this system gives the rays, the Wavefront Map, the FFT MTF and the FFT PSF at the plane"
)
# Why the whole system's Wavefront Map, FFT PSF and FFT MTF are not RayCrafter's quantity at the
# plane (review of round 12, from Zemax run 8; the numbers are those of the two designs).
NOT_COMPARABLE_REASON = (
    "not scored: at a surface that is not the image, Zemax's Wavefront Map, FFT PSF and FFT MTF "
    "leave out the defocus between that surface and the paraxial focus, the same at every field; "
    "RayCrafter's are at the plane itself"
)
NOT_COMPARABLE_DETAIL = (
    "On 4f_scan_system Zemax ran both systems: the whole system's Wavefront Map equals that of "
    "its image moved to the plane (which RayCrafter matches) once 0.0442 waves of rho^2 are "
    "added, at all three fields, every other term alike to 1e-4 waves. On axis the whole "
    "system's map has no rho^2 term on either design (0.0000 and 0.0004 waves), so it is "
    "referred to the paraxial focus. On evaluation_plane_stop_behind, Zemax's own rays at the "
    "plane (their optical paths, about a sphere centred on the chief ray) give 0.0295 waves RMS "
    "on axis against RayCrafter's 0.0294 and Zemax's map's 0.0044; with that defocus put back, "
    "Zemax's map at 0.25 deg gives 0.0226 against RayCrafter's 0.0219. The rays and RMS spot at "
    "the plane need no reference sphere and are scored."
)


def evaluation_plane_rows(entry: dict | None) -> list[dict]:
    """The verdict rows of ``results["evaluation_plane"]``; none if the design has no plane."""
    if not entry:
        return []
    rows: list[dict] = []
    for kind, prefix in PREFIX.items():
        system = entry.get(kind)
        if system is None:
            continue
        if "not_run" in system:
            rows.append(
                not_given(
                    prefix,
                    f"{system['not_run']}: Zemax has not been run with this plane's settings "
                    f"(z = {entry['plan']['z_mm']:.3f} mm)",
                )
            )
            continue
        rows += [
            {**each, "label": f"{prefix}: {each['label']}"} for each in system_rows(system, kind)
        ]
    if entry.get("zemax_systems_against_each_other"):
        rows.append(zemax_systems_row(entry["zemax_systems_against_each_other"]))
    if "truncated" not in entry and any(kind in entry for kind in PREFIX):
        rows.append(
            not_given(
                "Evaluation plane: field curvature and distortion",
                with_detail(
                    "Zemax's field operands act on its image surface, and the stop behind the "
                    "plane means its system cannot be cut off there",
                    WHOLE_DESIGN_LIMITS,
                ),
            )
        )
    return rows


def zemax_systems_row(pairs: list[dict]) -> dict:
    """Zemax's two systems against each other: the check on its reference sphere at a surface
    that is not the image. Not RayCrafter's, so not scored."""
    worst = max(abs(pair["truncated"] - pair["whole_design"]) for pair in pairs)
    listed = "; ".join(f"{pair['truncated']:.4f} and {pair['whole_design']:.4f}" for pair in pairs)
    return not_given(
        "Evaluation plane: Zemax's two systems against each other (Wavefront Map RMS)",
        f"Image moved to the plane and whole system, by field: {listed} waves; largest "
        f"difference {worst:.2g} waves. The whole system's map leaves out the defocus to the "
        "paraxial focus, so its wavefront, Strehl and MTF rows are not scored",
    )


def system_rows(results: dict, kind: str) -> list[dict]:
    """The rows of one system's numbers (``PlaneComparison.results``)."""
    fields, unit = results["fields"], results["field_unit"]
    rows = [{**chief_ray_row(fields), "label": "Chief ray at the plane, every field"}]
    scored = [entry for entry in fields if "rays_compared" in entry]
    unpaired = [entry for entry in fields if not entry.get("rays_paired", True)]
    if scored:
        rows += [
            {**each, "label": each["label"].replace("at the image", "at the plane")}
            for each in paired_ray_rows(scored, results["prescription"])
        ]
    if unpaired:
        rows.append(unpaired_rays_row(unpaired))
    rows += stopped_rows(fields)
    rows += vignetting_declined_rows(fields)
    if kind == "truncated":
        rows += spot_rows(results)
        rows += wavefront_rows(results)
        rows += mtf_rows(fields, results["afocal"], unit)
        if "distortion" in results:
            rows += distortion_rows(results["distortion"], unit, results["afocal"])
        rows += field_curvature_rows(results)
        return rows
    rows += whole_design_rows(results, unit)
    return rows


def whole_design_rows(results: dict, unit: str) -> list[dict]:
    """RMS spot, wavefront, Strehl ratio and MTF where Zemax analysed the whole system at the plane."""
    fields = results["fields"]
    rows = [
        spot_row(
            "RMS spot radius, every field",
            [entry["rms_spot_mm"]["raycrafter"] for entry in fields],
            [entry["rms_spot_mm"]["zemax"] for entry in fields],
            with_detail(
                "Zemax's rays traced to the plane, each weighted by the pupil area it stands "
                "for, against RayCrafter's rays launched at the same pupil points, summed alike",
                WHOLE_DESIGN_LIMITS,
            ),
        )
    ]
    diffraction: list[dict] = []
    pairs = [
        entry["rms_wavefront_waves_through"]
        for entry in fields
        if "rms_wavefront_waves_through" in entry
    ]
    if pairs:
        diffraction.append(
            wavefront_row(
                "RMS wavefront (Wavefront Map), every field",
                [pair["raycrafter"] for pair in pairs],
                [pair["zemax"] for pair in pairs],
                join_notes(
                    WAVEFRONT_MAP_PLANE_NOTE,
                    node_wavefront_note(
                        pairs,
                        [
                            f"{entry['field']:g}"
                            for entry in fields
                            if "rms_wavefront_waves_through" in entry
                        ],
                    ),
                ),
            )
        )
    strehl = [entry["strehl"] for entry in fields if "zemax" in entry["strehl"]]
    scored = [entry for entry in strehl if "raycrafter" in entry]
    if scored:
        diffraction.append(
            row(
                "Strehl ratio, every field (Zemax's FFT PSF peak)",
                max(abs(entry["raycrafter"] - entry["zemax"]) for entry in scored),
                tolerances.STREHL,
                "The peak of Zemax's FFT PSF at the plane, read as a Strehl ratio "
                "(zemax_reference.fft_psf_peak); RayCrafter's Strehl ratio there",
            )
        )
    elif strehl:
        diffraction.append(
            not_given("Strehl ratio", "RayCrafter gives no Strehl ratio at the plane")
        )
    diffraction += mtf_rows(fields, results["afocal"], unit)
    rows += [not_comparable(each) for each in diffraction]
    naive = results.get("naive_cut")
    if naive:
        ours, cut = np.asarray(naive["rms_spot_mm"]), np.asarray(naive["rms_spot_naive_cut_mm"])
        rows.append(
            not_given(
                "The stop behind the plane is honoured",
                "RayCrafter's RMS spot radius at the plane, aimed by the whole design: "
                + ", ".join(f"{1000 * value:.4g}" for value in ours)
                + " um. The same design cut off and aimed on its own, as if the first aperture "
                "left were the stop: " + ", ".join(f"{1000 * value:.4g}" for value in cut) + " um",
            )
        )
    return rows


def not_comparable(entry: dict) -> dict:
    """A whole-system wavefront, Strehl or MTF row, shown with its largest difference but with no
    verdict (``NOT_COMPARABLE_REASON``); a row that already has none is left as it is, and so is
    the MTF's cutoff frequency, which is set by the cone of light, not by the defocus."""
    if entry["result"] is None or "cutoff" in entry["label"]:
        return entry
    return {
        **entry,
        "difference": "not comparable",
        "tolerance": "",
        "note": with_detail(
            f"Largest difference {entry['difference']}, {NOT_COMPARABLE_REASON}",
            NOT_COMPARABLE_DETAIL,
        ),
        "result": None,
    }
