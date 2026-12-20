"""The refractor objectives RayCrafter designs (raycrafter #420), so they can be rebuilt.

Five benches, each RayCrafter's refractor instrument built with the pinned RayCrafter's ``Bench``:
a collimated beam as wide as the objective, at 0 and 0.5 degrees, at the d, C and F lines (d
first, so it is Zemax's primary wavelength 1; the export writes F as 2 and C as 3), and the
image at the d line's best focus, where RayCrafter puts it.

=========================== ====================================================
``refractor_achromat_4in_f10``  the default objective, the issue's example
``refractor_ed_4in_f7``         the ED doublet apochromat at its default: new glasses
``refractor_triplet_4in_f7``    the triplet apochromat at its default: three elements
``refractor_achromat_12in_f4``  a large fast achromat: far from the diffraction limit
``refractor_triplet_4in_f4``    the steepest curves and thickest glass
=========================== ====================================================

Each gets ``chromatic`` (each wavelength's focus in Zemax); the first and the third also get
``optimise`` (Zemax's optimiser started from RayCrafter's design).

Run from the repository root to write each design's ``.raycrafter``, ``design.json``,
``zemax_analyses.json`` and ``zemax_analyses.md`` (then ``export_zmx`` writes the ``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.refractor_designs
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from raycrafter.api import Bench
from raycrafter.core.objective_design import (
    AIR_CLEARANCE_FLOOR_MM,
    AIR_CLEARANCE_SHARE,
    C_LINE_NM,
    CENTRE_THICKNESS_FLOOR_MM,
    CENTRE_THICKNESS_SHARE,
    D_LINE_NM,
    EDGE_THICKNESS_FLOOR_MM,
    EDGE_THICKNESS_SHARE,
    F_LINE_NM,
    OBJECTIVE_TYPES,
    design_objective,
)

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
INCH_MM = 25.4
FIELD_ANGLES_DEG = (0.0, 0.5)
WAVELENGTHS_NM = (D_LINE_NM, C_LINE_NM, F_LINE_NM)  # d first: Zemax's primary
ZEMAX_D, ZEMAX_F, ZEMAX_C = 1, 2, 3  # Zemax's wavelength numbers in the export
BOUNDARY_MARGIN = 0.9  # of RayCrafter's thickness limits, for the optimise step
ISSUE = "https://github.com/raycrafter-optical-design/raycrafter/issues/420"


@dataclass(frozen=True)
class Refractor:
    """One design: its folder name, objective type, aperture (inch) and focal ratio."""

    name: str
    objective: str
    aperture_in: float
    focal_ratio: float
    why: str
    optimise: bool = False

    @property
    def diameter_mm(self) -> float:
        """The aperture in mm."""
        return self.aperture_in * INCH_MM


REFRACTORS = (
    Refractor(
        "refractor_achromat_4in_f10",
        "achromat",
        4.0,
        10.0,
        "the default objective, the issue's example",
        optimise=True,
    ),
    Refractor(
        "refractor_ed_4in_f7",
        "ed_doublet",
        4.0,
        7.0,
        "the ED doublet apochromat at its default focal ratio: S-FPL53 and N-KZFS2, glasses "
        "no design here has used before",
    ),
    Refractor(
        "refractor_triplet_4in_f7",
        "triplet",
        4.0,
        7.0,
        "the triplet apochromat at its default: three elements, the rear ones widened to pass "
        "the beam the negative middle element spreads",
        optimise=True,
    ),
    Refractor(
        "refractor_achromat_12in_f4",
        "achromat",
        12.0,
        4.0,
        "a large fast achromat that RayCrafter builds although it is poor (about 0.5 waves RMS): "
        "the PSF, Strehl ratio and MTF far from the diffraction limit",
    ),
    Refractor(
        "refractor_triplet_4in_f4",
        "triplet",
        4.0,
        4.0,
        "the steepest curves and thickest glass of any objective RayCrafter offers",
    ),
)


def build(refractor: Refractor) -> Bench:
    """The bench: the instrument, its beam as wide as the objective, two angles, three lines."""
    bench = Bench(empty=True)
    bench.add_instrument(
        "refractor",
        objective=refractor.objective,
        aperture_in=refractor.aperture_in,
        focal_ratio=refractor.focal_ratio,
    )
    # Placing a telescope gives it fields of its own (an edge field since raycrafter #459):
    # these designs have only their own, as Zemax was run on them.
    bench.remove_fields(list(range(len(bench.fields))))
    bench.set_field(0, diameter_mm=refractor.diameter_mm, angle_deg=FIELD_ANGLES_DEG[0])
    for angle_deg in FIELD_ANGLES_DEG[1:]:
        bench.add_field(angle_deg=angle_deg)
    bench.set_field_wavelengths(list(WAVELENGTHS_NM))
    return bench


def expected(refractor: Refractor, bench: Bench) -> dict[str, float]:
    """RayCrafter's numbers for ``zemax_analyses.md``."""
    design = design_objective(refractor.objective, refractor.diameter_mm, refractor.focal_ratio)
    summary = bench.summary()
    back_focus = design.paraxial_back_focus_mm
    on_axis_d = bench.psf(0)  # field 0 is on the axis at the d line
    return {
        "effective_focal_length_mm": summary.effective_focal_length_mm,
        "f_number": summary.f_number,
        "paraxial_back_focus_d_mm": back_focus[D_LINE_NM],
        "paraxial_back_focus_c_mm": back_focus[C_LINE_NM],
        "paraxial_back_focus_f_mm": back_focus[F_LINE_NM],
        "secondary_spectrum_mm": design.secondary_spectrum_mm,
        "image_from_last_surface_mm": design.back_focus_mm,
        "rms_spot_d_on_axis_um": summary.rms_spot_radius_um[0],
        "rms_spot_d_half_degree_um": summary.rms_spot_radius_um[3],
        "strehl_d_on_axis": on_axis_d.strehl,
        "rms_wavefront_d_on_axis_waves": on_axis_d.rms_wavefront_waves,
        "chief_ray_d_half_degree_mm": summary.chief_ray_image_mm[3][1],
    }


def boundaries(diameter_mm: float) -> dict[str, float]:
    """Zemax's glass and air limits for the ``optimise`` step: those RayCrafter's design keeps to
    (``objective_design``). A positive element is ``EDGE_THICKNESS_SHARE`` of D thick at its rim
    and at least half ``CENTRE_THICKNESS_SHARE`` at its centre; neighbours come no closer than
    ``AIR_CLEARANCE_SHARE`` of D, at the centre or the edge (evaluation #217).

    Each is given at ``BOUNDARY_MARGIN`` of RayCrafter's: Zemax measures an edge at the surface's
    semi-diameter, which the export rounds up to the next 0.1 mm, beyond the beam's edge where
    RayCrafter measures it. There the triplet's start is up to 2 % under RayCrafter's limits.
    """
    edge_mm = max(EDGE_THICKNESS_FLOOR_MM, EDGE_THICKNESS_SHARE * diameter_mm)
    centre_mm = max(CENTRE_THICKNESS_FLOOR_MM, CENTRE_THICKNESS_SHARE * diameter_mm)
    clearance_mm = max(AIR_CLEARANCE_FLOOR_MM, AIR_CLEARANCE_SHARE * diameter_mm)
    return {
        "glass_min_mm": round(BOUNDARY_MARGIN * 0.5 * centre_mm, 6),
        "glass_edge_mm": round(BOUNDARY_MARGIN * edge_mm, 6),
        "air_min_mm": round(BOUNDARY_MARGIN * clearance_mm, 6),
        "air_edge_mm": round(BOUNDARY_MARGIN * clearance_mm, 6),
    }


def settings(refractor: Refractor, numbers: dict[str, float]) -> dict:
    """``zemax_analyses.json``: the standard set, plus ``chromatic`` and maybe ``optimise``."""
    radius_mm = refractor.diameter_mm / 2
    # The MTF to the d line's cutoff, 1 / (lambda N), rounded up.
    cutoff_per_mm = 1.0 / (D_LINE_NM * 1e-6 * refractor.focal_ratio)
    content: dict = {
        "zmx": f"{refractor.name}.zmx",
        "as_exported": {
            "field_type": "Angle",
            "fields_y": list(FIELD_ANGLES_DEG),
            "afocal_image_space": False,
            "wavelengths_um": [round(nm / 1000, 7) for nm in (D_LINE_NM, F_LINE_NM, C_LINE_NM)],
            "aperture_type": "FloatByStopSize",
            "aperture_value": radius_mm,
        },
        "sampling": {
            "ray_rings": 12,
            "fft_pupil": "S_256x256",
            "wavefront_map": "S_64x64",
            "huygens_pupil": "S_128x128",
            "huygens_image": "S_128x128",
            # One pixel size per field: a tenth of a micrometre per unit of focal ratio, so that
            # the 128-pixel grid spans about 18 Airy radii at any ratio.
            "huygens_image_delta_um": [round(0.1 * refractor.focal_ratio, 3)]
            * len(FIELD_ANGLES_DEG),
            "mtf_max_per_mm": float(round(cutoff_per_mm)),
            "focus_range_mm": 0.5,
            "encircled_energy": True,
        },
        "chromatic": {
            "reason": "raycrafter #420: each line's focus, and the secondary spectrum, in Zemax",
        },
    }
    if refractor.optimise:
        content["optimise"] = {
            "focal_length_mm": round(numbers["effective_focal_length_mm"], 6),
            "same_focus_wavelengths": [ZEMAX_F, ZEMAX_C],
            "merit_wavelengths": [ZEMAX_D],
            "boundaries": boundaries(refractor.diameter_mm),
            "criteria": ["spot", "wavefront"],
            "reason": "raycrafter #420: how much Zemax's optimiser improves RayCrafter's design",
        }
    return content


def design_record(refractor: Refractor, numbers: dict[str, float]) -> dict:
    """``design.json``."""
    label = OBJECTIVE_TYPES[refractor.objective].label
    title = (
        f"Refractor, {label.lower()}, {refractor.aperture_in:g} inch f/{refractor.focal_ratio:g}"
    )
    return {
        "name": refractor.name,
        "group": "refractor_objectives",
        "title": title,
        "summary": (
            f"RayCrafter's refractor instrument: an air-spaced {label.lower()} objective it "
            f"designs itself, {refractor.diameter_mm:g} mm across, f/{refractor.focal_ratio:g} "
            f"(f = {numbers['effective_focal_length_mm']:.1f} mm); collimated beams as wide as "
            "the objective at 0 and 0.5 degrees, at the d, C and F lines; image at the d line's "
            "best focus."
        ),
        "tests": (
            f"{refractor.why}. The objective is designed by RayCrafter (raycrafter #420): its "
            "focal length, its C and F lines at one paraxial focus, its secondary spectrum and "
            "its aberrations at d."
        ),
        "raycrafter_issues": [420],
        "raycrafter_project": f"{refractor.name}.raycrafter",
        "zmx": f"{refractor.name}.zmx",
        "wavelengths_um": [round(nm / 1000, 7) for nm in WAVELENGTHS_NM],
        "lede": (
            "An objective RayCrafter designs live from its type, aperture and focal ratio, run "
            "in Zemax on 2026-12-18. Zemax's chromatic and optimise outputs are not yet "
            "compared; the expected numbers and passes are in zemax_analyses.md."
        ),
        "findings": [],
        "export_leaves_out": [
            "- which wavelength each field has (they come back as the angles at the main "
            "wavelength, plus an on-axis field for each other wavelength)",
            "- which lenses form an assembly (they come back as separate lenses)",
            "- the instrument's recipe (its inputs: it comes back as plain elements)",
        ],
    }


def markdown(refractor: Refractor, numbers: dict[str, float]) -> str:
    """``zemax_analyses.md``: the design, what is tested, the expected numbers and the passes."""
    design = design_objective(refractor.objective, refractor.diameter_mm, refractor.focal_ratio)
    label = OBJECTIVE_TYPES[refractor.objective].label
    glasses = " / ".join(OBJECTIVE_TYPES[refractor.objective].glasses)
    focal_length = numbers["effective_focal_length_mm"]
    secondary = numbers["secondary_spectrum_mm"]
    ratio = focal_length / abs(secondary) if secondary else float("inf")
    radii = ", ".join(f"{radius:.3f}" for radius in design.radii_mm)
    thicknesses = ", ".join(f"{value:.3f}" for value in design.thicknesses_mm)
    gaps = ", ".join(f"{value:.3f}" for value in design.air_gaps_mm) or "none"
    lines = [
        f"# Zemax analyses: {design_record(refractor, numbers)['title']}",
        "",
        "What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs",
        "`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which",
        "writes `Zemax_reference_output/`. Rebuilt by",
        "`python -m evaluation_tools.from_raycrafter.refractor_designs`.",
        "",
        "## The design",
        "",
        f'RayCrafter\'s refractor instrument (`add_instrument("refractor", '
        f'objective="{refractor.objective}", aperture_in={refractor.aperture_in:g}, '
        f"focal_ratio={refractor.focal_ratio:g})`): {label}, {glasses}, "
        f"{refractor.diameter_mm:g} mm across. Radii {radii} mm; centre thicknesses "
        f"{thicknesses} mm; air gaps {gaps} mm. The first lens is the stop. Collimated beams "
        f"{refractor.diameter_mm:g} mm across at 0 and 0.5 degrees, at d (587.5618 nm, Zemax's "
        "wavelength 1), F (486.1327 nm, 2) and C (656.2725 nm, 3). The image is at the d line's "
        "best focus.",
        "",
        f"## What is tested ([raycrafter #420]({ISSUE}))",
        "",
        f"{refractor.why[0].upper()}{refractor.why[1:]}. RayCrafter designs the objective with its "
        "own meridional trace (`raycrafter.core.objective_design`); Optiland and Zemax trace the "
        "result. The standard set is run, with the Diffraction Encircled Energy, and the "
        "`chromatic` step: each line's first-order and on-axis numbers, Zemax's `AXCL` for each "
        "pair of lines, and its Chromatic Focal Shift.",
        "",
        "## Expected (RayCrafter, pinned d9d17c3)",
        "",
        "| Number | RayCrafter |",
        "|---|---|",
        f"| Effective focal length, d | {focal_length:.4f} mm |",
        f"| Working f-number | {numbers['f_number']:.4f} |",
        f"| Paraxial focus from the last surface, d | {numbers['paraxial_back_focus_d_mm']:.4f} mm |",
        f"| Paraxial focus from the last surface, C | {numbers['paraxial_back_focus_c_mm']:.4f} mm |",
        f"| Paraxial focus from the last surface, F | {numbers['paraxial_back_focus_f_mm']:.4f} mm |",
        f"| Secondary spectrum (d from C and F) | {secondary:.4f} mm, f/{ratio:,.0f} |",
        f"| Image from the last surface | {numbers['image_from_last_surface_mm']:.4f} mm |",
        f"| RMS spot, d, on the axis | {numbers['rms_spot_d_on_axis_um']:.3f} um |",
        f"| RMS spot, d, 0.5 degrees | {numbers['rms_spot_d_half_degree_um']:.3f} um |",
        f"| Strehl ratio, d, on the axis | {numbers['strehl_d_on_axis']:.4f} |",
        f"| RMS wavefront, d, on the axis | {numbers['rms_wavefront_d_on_axis_waves']:.4f} waves |",
        f"| Chief ray at the image, d, 0.5 degrees | {numbers['chief_ray_d_half_degree_mm']:.5f} mm |",
        "",
        "## What counts as a pass",
        "",
        "- The glasses: Zemax's index of each at d, C and F (`surfaces.csv`) within 1e-5 of "
        "RayCrafter's.",
        "- Effective focal length within 0.01 %; C and F at one paraxial focus in Zemax: `AXCL 2 3` "
        "below 0.001 mm (RayCrafter makes it below 1e-6 of the focal length).",
        "- The secondary spectrum: Zemax's `AXCL 1 2` and the paraxial foci of `by_wavelength.csv` "
        "within 1 % (or 0.002 mm) of RayCrafter's.",
        "- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual "
        "tolerances of the comparison pages.",
    ]
    if refractor.optimise:
        lines += [
            "",
            "## Zemax's optimiser from RayCrafter's design (`optimise`)",
            "",
            "Zemax's local optimiser (damped least squares) from the file as exported, the radii "
            "and the image distance varied, thicknesses and glasses kept, EFFL held and `AXCL 2 3` "
            "= 0, with the wizard's RMS spot (and, separately, RMS wavefront) about the centroid "
            "over both fields at the d line (C and F weighted 0 for the wizard). Its merit is "
            "close to RayCrafter's (the d line's spot on the axis and its coma at 0.5 degrees) but "
            "not the same, so this is not pass or fail: it says how much room Zemax finds. Read "
            "`optimise/<criterion>/before.json` and `after.json`: if the d-line Strehl or RMS "
            "spot on the axis or at 0.5 degrees improves by more than about 10 %, RayCrafter's "
            "design is short of a local optimum and worth a look; the radii "
            "before and after show where. `system.zmx` there is the optimised design, for "
            "RayCrafter to load.",
        ]
    return "\n".join(lines) + "\n"


def write(refractor: Refractor) -> None:
    """Write one design's folder (all but the ``.zmx``)."""
    folder = FROM_RAYCRAFTER / refractor.name
    folder.mkdir(exist_ok=True)
    bench = build(refractor)
    bench.save_project(str(folder / f"{refractor.name}.raycrafter"))
    numbers = expected(refractor, bench)
    for file_name, content in (
        ("design.json", design_record(refractor, numbers)),
        ("zemax_analyses.json", settings(refractor, numbers)),
    ):
        text = json.dumps(content, indent=1) + "\n"
        (folder / file_name).write_text(text, encoding="utf-8")
    (folder / "zemax_analyses.md").write_text(markdown(refractor, numbers), encoding="utf-8")
    print(f"{refractor.name}: written")


def main() -> None:
    """Write every refractor design."""
    for refractor in REFRACTORS:
        write(refractor)


if __name__ == "__main__":
    main()
