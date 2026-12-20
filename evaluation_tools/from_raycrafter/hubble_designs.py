"""The Hubble Space Telescope RayCrafter builds (raycrafter #422), so it can be rebuilt.

Two benches, each RayCrafter's Hubble instrument (``add_instrument("hubble")``, the prescription
of the Allen report, 1990, Appendix E): a collimated beam as wide as the primary, 2400 mm, at 0
and 0.05 degrees (3 arcmin), at 550 nm, and the image at the wavefront's best focus, where
RayCrafter puts it.

================================= ===========================================================
``hubble_original``               the primary as flown, with its spherical aberration (about
                                  0.45 waves RMS at 550 nm)
``hubble_corrected``              the primary with its intended conic: diffraction limited
================================= ===========================================================

There are no ``chromatic`` or ``optimise`` steps: the mirrors have no colour, and the design is a
published prescription, not one RayCrafter solves.

Run from the repository root to write each design's ``.raycrafter``, ``design.json``,
``zemax_analyses.json`` and ``zemax_analyses.md`` (then ``export_zmx`` writes the ``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.hubble_designs
"""

from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
from raycrafter.api import Bench
from raycrafter.core import hubble
from raycrafter.core.encircled_energy import compute_encircled_energy
from raycrafter.core.hubble_design import CORRECTED, MIRRORS, ORIGINAL, design_hubble

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
FIELD_ANGLES_DEG = (0.0, 0.05)
WAVELENGTH_NM = 550.0
ARCSEC_PER_RADIAN = 206264.806
ENCIRCLED_RADII_ARCSEC = (0.1, 0.5)
ISSUE = "https://github.com/raycrafter-optical-design/raycrafter/issues/422"
SOURCE = (
    "J. L. Allen et al., *The Hubble Space Telescope Optical Systems Failure Report* (NASA, "
    "November 1990), Appendix E, Tables E-1 and E-2; secondary diameter and obstruction from "
    "M. D. Lallo, Opt. Eng. 51, 011011 (2012), Table 1"
)


@dataclass(frozen=True)
class Telescope:
    """One design: its folder name, the Hubble's mirror input, and why."""

    name: str
    mirror: str
    why: str


TELESCOPES = (
    Telescope(
        "hubble_original",
        ORIGINAL,
        "the primary as flown (conic -1.013236, Table E-2), with the spherical aberration the "
        "Allen report puts at 0.4 wave RMS at 632.8 nm (0.253 um at best focus)",
    ),
    Telescope(
        "hubble_corrected",
        CORRECTED,
        "the same telescope with the primary's intended conic (-1.0022985, Table E-1): the "
        "report's observation that as-built parts with the design conic are ideal",
    ),
)


def build(telescope: Telescope) -> Bench:
    """The bench: the instrument, its beam as wide as the primary, two angles, 550 nm."""
    bench = Bench(empty=True)
    bench.add_instrument("hubble", mirror=telescope.mirror)
    # Placing a telescope gives it fields of its own (an edge field since raycrafter #459):
    # these designs have only their own, as Zemax was run on them.
    bench.remove_fields(list(range(len(bench.fields))))
    bench.set_field(0, diameter_mm=hubble.APERTURE_MM, angle_deg=FIELD_ANGLES_DEG[0])
    for angle_deg in FIELD_ANGLES_DEG[1:]:
        bench.add_field(angle_deg=angle_deg)
    bench.set_field_wavelengths([WAVELENGTH_NM])
    return bench


def encircled_shares(bench: Bench, focal_length_mm: float) -> dict[str, float]:
    """RayCrafter's diffraction encircled energy on the axis, at each radius in arcsec."""
    bench.select_field(0)
    result = compute_encircled_energy(bench._tools.model.state)
    shares = {}
    for radius_arcsec in ENCIRCLED_RADII_ARCSEC:
        radius_um = radius_arcsec / ARCSEC_PER_RADIAN * focal_length_mm * 1000.0
        shares[f"encircled_{radius_arcsec:g}_arcsec"] = float(
            np.interp(radius_um, result.radius_um, result.diffraction)
        )
    return shares


def expected(telescope: Telescope, bench: Bench) -> dict[str, float]:
    """RayCrafter's numbers for ``zemax_analyses.md``."""
    design = design_hubble(telescope.mirror)
    summary = bench.summary()
    on_axis = bench.psf(0)
    seidel = bench.seidel(0)
    return {
        "effective_focal_length_mm": summary.effective_focal_length_mm,
        "f_number": summary.f_number,
        "image_from_secondary_mm": design.image_distance_mm,
        "back_focus_behind_primary_mm": design.back_focus_mm,
        "obstruction_diameter_mm": design.obstruction_diameter_mm,
        "rms_spot_on_axis_um": summary.rms_spot_radius_um[0],
        "rms_spot_3_arcmin_um": summary.rms_spot_radius_um[1],
        "strehl_on_axis": on_axis.strehl,
        "rms_wavefront_on_axis_waves": on_axis.rms_wavefront_waves,
        "chief_ray_3_arcmin_mm": summary.chief_ray_image_mm[1][1],
        "seidel_s1_sum": float(seidel.terms[:, 0].sum()),
        **encircled_shares(bench, summary.effective_focal_length_mm),
    }


def settings(telescope: Telescope) -> dict:
    """``zemax_analyses.json``: the standard set, with the Diffraction Encircled Energy."""
    design = design_hubble(telescope.mirror)
    cutoff_per_mm = 1.0 / (WAVELENGTH_NM * 1e-6 * design.focal_ratio)
    # About 0.1 um per unit of focal ratio, 128 pixels: 20 Airy radii for the corrected
    # primary; the as-flown halo reaches about 1 arcsec (280 um), so 4 um there.
    pixel_um = 2.4 if telescope.mirror == CORRECTED else 4.0
    return {
        "zmx": f"{telescope.name}.zmx",
        "as_exported": {
            "field_type": "Angle",
            "fields_y": list(FIELD_ANGLES_DEG),
            "afocal_image_space": False,
            "wavelengths_um": [WAVELENGTH_NM / 1000],
            "aperture_type": "FloatByStopSize",
            "aperture_value": hubble.APERTURE_MM / 2,
        },
        "sampling": {
            "ray_rings": 12,
            "fft_pupil": "S_256x256",
            "wavefront_map": "S_64x64",
            "huygens_pupil": "S_128x128",
            "huygens_image": "S_128x128",
            "huygens_image_delta_um": [pixel_um] * len(FIELD_ANGLES_DEG),
            "mtf_max_per_mm": float(round(cutoff_per_mm)),
            "focus_range_mm": 5.0,
            "encircled_energy": True,
        },
    }


def title(telescope: Telescope) -> str:
    """The design's title, e.g. "Hubble Space Telescope, original primary (as flown)"."""
    return f"Hubble Space Telescope, {MIRRORS[telescope.mirror].lower()} primary"


def design_record(telescope: Telescope, numbers: dict[str, float]) -> dict:
    """``design.json``."""
    return {
        "name": telescope.name,
        "group": "hubble",
        "title": title(telescope),
        "summary": (
            "RayCrafter's Hubble Space Telescope instrument: a 2400 mm f/24 Ritchey-Chretien "
            "from the published prescription, two hyperboloids, f = "
            f"{numbers['effective_focal_length_mm']:.0f} mm; collimated beams as wide as the "
            "primary at 0 and 0.05 degrees, at 550 nm; image at the wavefront's best focus. The "
            "secondary's baffle is a 33 % central obstruction with no vanes."
        ),
        "tests": (
            f"{telescope.why}. No COSTAR, no atmosphere (raycrafter #422).<!--more-->"
            f"Prescription from {SOURCE}."
        ),
        "raycrafter_issues": [422],
        "raycrafter_project": f"{telescope.name}.raycrafter",
        "zmx": f"{telescope.name}.zmx",
        "wavelengths_um": [WAVELENGTH_NM / 1000],
        "lede": (
            "The Hubble Space Telescope as RayCrafter builds it from a published prescription, "
            "not yet run in Zemax; the expected numbers and passes are in zemax_analyses.md."
        ),
        "findings": [],
        "export_leaves_out": [
            "- which wavelength each field has (they come back as the angles at the main "
            "wavelength, plus an on-axis field for each other wavelength)",
            "- which lenses form an assembly (they come back as separate lenses)",
            "- the instrument's recipe (its inputs: it comes back as plain elements)",
        ],
    }


def markdown(telescope: Telescope, numbers: dict[str, float]) -> str:
    """``zemax_analyses.md``: the design, what is tested, the expected numbers and the passes."""
    design = design_hubble(telescope.mirror)
    back = numbers["back_focus_behind_primary_mm"]
    corrected = telescope.mirror == CORRECTED
    lines = [
        f"# Zemax analyses: {title(telescope)}",
        "",
        "What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs",
        "`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which",
        "writes `Zemax_reference_output/`. Rebuilt by",
        "`python -m evaluation_tools.from_raycrafter.hubble_designs`.",
        "",
        "## The design",
        "",
        f'RayCrafter\'s Hubble instrument (`add_instrument("hubble", mirror="{telescope.mirror}")`),'
        f" traced unfolded: the secondary's baffle, a disc {numbers['obstruction_diameter_mm']:.0f} "
        "mm across with no vanes (33 % of the aperture); the primary, 2400 mm across (the stop), "
        f"radius 11041.70 mm, conic {design.primary_conic:.7f}, 4906.888 mm behind the baffle; the "
        "secondary, 281 mm across, convex, radius -1358.065 mm, conic -1.496, 4906.888 mm in "
        "front of the primary. Collimated beams 2400 mm across at 0 and 0.05 degrees, at "
        f"{WAVELENGTH_NM:g} nm. The image is at the wavefront's best focus, {back:.3f} mm behind "
        "the primary (the nominal 1500 mm is the instruments').",
        "",
        f"Source: {SOURCE}.",
        "",
        f"## What is tested ([raycrafter #422]({ISSUE}))",
        "",
        f"{telescope.why[0].upper()}{telescope.why[1:]}. The standard set is run, with the "
        "Diffraction Encircled Energy.",
        "",
        "## Expected (RayCrafter, at the version that built this design)",
        "",
        "| Number | RayCrafter |",
        "|---|---|",
        f"| Effective focal length | {numbers['effective_focal_length_mm']:.4f} mm |",
        f"| Working f-number | {numbers['f_number']:.4f} |",
        f"| Image from the secondary | {numbers['image_from_secondary_mm']:.4f} mm |",
        f"| Image from the primary | {back:.3f} mm behind the primary |",
        f"| RMS spot, on the axis | {numbers['rms_spot_on_axis_um']:.3f} um |",
        f"| RMS spot, 0.05 degrees | {numbers['rms_spot_3_arcmin_um']:.3f} um |",
        f"| Strehl ratio, on the axis | {numbers['strehl_on_axis']:.4f} |",
        f"| RMS wavefront, on the axis | {numbers['rms_wavefront_on_axis_waves']:.4f} waves |",
        f"| Encircled energy within 0.1 arcsec | {numbers['encircled_0.1_arcsec']:.3f} |",
        f"| Encircled energy within 0.5 arcsec | {numbers['encircled_0.5_arcsec']:.3f} |",
        f"| Chief ray at the image, 0.05 degrees | {numbers['chief_ray_3_arcmin_mm']:.5f} mm |",
        f"| Seidel S_I, sum of all surfaces | {numbers['seidel_s1_sum']:.6f} |",
        "",
        "## What counts as a pass",
        "",
        "- Effective focal length within 0.01 %, and the working f-number within 0.01 %.",
        "- The image where RayCrafter puts it: Zemax's best focus of the RMS wavefront (the "
        "through-focus minimum) within 0.5 mm; the best focus of the spot is shallower, and "
        "nearer the paraxial focus.",
        "- The central obstruction: Zemax's spot and PSF lose the same share of the light "
        "(the obstruction's surface in the export is a circular obscuration).",
        "- The RMS wavefront on the axis within 3 % "
        + (
            "(a hundredth of a wave or less: within 0.005 waves)."
            if corrected
            else "of RayCrafter's."
        ),
        "- The Strehl ratio on the axis within "
        + ("0.01 of RayCrafter's (above 0.95)." if corrected else "0.02 of RayCrafter's."),
        "- Diffraction encircled energy at the two radii within 0.02.",
        "- Seidel S_I sum within 2 % (of its value without the mirrors' difference: for the "
        "corrected primary it is near zero, so within 0.01 waves' worth).",
        "- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual "
        "tolerances of the comparison pages.",
    ]
    return "\n".join(lines) + "\n"


def write(telescope: Telescope) -> None:
    """Write one design's folder (all but the ``.zmx``)."""
    folder = FROM_RAYCRAFTER / telescope.name
    folder.mkdir(exist_ok=True)
    bench = build(telescope)
    bench.save_project(str(folder / f"{telescope.name}.raycrafter"))
    numbers = expected(telescope, bench)
    for file_name, content in (
        ("design.json", design_record(telescope, numbers)),
        ("zemax_analyses.json", settings(telescope)),
    ):
        (folder / file_name).write_text(json.dumps(content, indent=1) + "\n", encoding="utf-8")
    (folder / "zemax_analyses.md").write_text(markdown(telescope, numbers), encoding="utf-8")
    print(f"{telescope.name}: written")


def main() -> None:
    """Write both Hubble designs."""
    for telescope in TELESCOPES:
        write(telescope)


if __name__ == "__main__":
    main()
