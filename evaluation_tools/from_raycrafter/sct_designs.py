"""The Schmidt-Cassegrain telescopes RayCrafter designs (raycrafter #421), so they can be rebuilt.

Five benches, each RayCrafter's SCT instrument built with the pinned RayCrafter's ``Bench``: a
collimated beam as wide as the corrector, at 0 and 0.25 degrees, at the d, C and F lines (d
first, so it is Zemax's primary wavelength 1; the export writes F as 2 and C as 3), and the
image at the d line's best focus, where RayCrafter puts it.

================================= ===========================================================
``sct_8in_f10``                   the default: Schmidt corrector, convex secondary
``sct_8in_f10_flat_corrector``    a flat plate: the two spheres' spherical aberration
``sct_8in_flat_secondary``        a flat secondary (at normal incidence) on the same primary:
                                  the focus inside the tube
``sct_8in_flat_slower_primary``   a flat secondary on an f/3.8 primary: a 60 % secondary
``sct_14in_f10``                  a larger aperture: higher-order residuals
================================= ===========================================================

Each gets ``chromatic`` (each wavelength's focus in Zemax); the first also gets ``optimise``
(Zemax's optimiser from RayCrafter's design, varying what RayCrafter's design varies: the
corrector's front radius and asphere terms, the secondary's radius and the image distance).

Run from the repository root to write each design's ``.raycrafter``, ``design.json``,
``zemax_analyses.json`` and ``zemax_analyses.md`` (then ``export_zmx`` writes the ``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.sct_designs
"""

from __future__ import annotations

import json
import re
import tempfile
import warnings
from dataclasses import dataclass
from pathlib import Path

from raycrafter.api import Bench
from raycrafter.core import sct
from raycrafter.core.objective_design import C_LINE_NM, D_LINE_NM, F_LINE_NM
from raycrafter.core.sct_design import (
    ASPHERE,
    CORRECTORS,
    FLAT_PLATE,
    FLAT_SAME_PRIMARY,
    FLAT_SLOWER_PRIMARY,
    SECONDARIES,
)

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
FIELD_ANGLES_DEG = (0.0, 0.25)
WAVELENGTHS_NM = (D_LINE_NM, C_LINE_NM, F_LINE_NM)  # d first: Zemax's primary
ISSUE = "https://github.com/raycrafter-optical-design/raycrafter/issues/421"
# The Zemax parameters of the corrector's asphere terms: Par 2 is r^4, 3 r^6, 4 r^8.
ASPHERE_PARAMETERS = (2, 3, 4)
# The flat plate's Zemax Geometric MTF range (cycles/mm; evaluation #256).
GEOMETRIC_MTF_MAX_PER_MM = 15.0
# Why the flat plate's Zemax Geometric MTF has its range and rays (evaluation #256), for
# zemax_analyses.md.
GEOMETRIC_MTF_RERUN = (
    "### Zemax's settings for the re-run ([evaluation "
    "#256](https://github.com/raycrafter-optical-design/evaluation/issues/256))",
    "",
    "Zemax's first Geometric MTF (Rob's run eb40f33ac, 2026-12-23: 128 x 128 rays, to the "
    "design's `mtf_max_per_mm`, 170 cycles/mm, which Zemax sampled every 2 cycles/mm, 85 "
    "frequencies) differed from RayCrafter's by more than 0.03 (0.53 at both fields, as "
    "scored), the worst at Zemax's first or second frequency. The geometric MTF of a spot "
    "many waves wide falls to near 0 far below the diffraction cutoff, so Zemax had few "
    "samples where the curve falls. RayCrafter's curve does not move with its own ray grid "
    "(#256), so Zemax is asked again, with finer settings, before the row is scored "
    "(`sampling.geometric_mtf`):",
    "",
    "- `max_per_mm` 15 cycles/mm: about 8 / (RMS spot radius) at the worst field, 0 degrees, "
    "where Zemax's own RMS spot radius (centroid) is 536.2 µm (8 / 0.5362 mm = 14.9 "
    "cycles/mm). By then the curve has fallen to near 0. RayCrafter's own geometric MTF goes "
    "to at most 8 / (its RMS spot radius) too.",
    "- `sample_size` `S_1024x1024`: 1024 x 1024 rays across the pupil, 64 times as many as before.",
    "- `multiply_by_diffraction_limit` on, as before and as RayCrafter's is.",
    "",
    "No ZOS-API setting for the frequency step is known here (the script sets none): Zemax "
    "chooses it. In every Geometric MTF it has made here (12 designs), the step is the "
    "smallest 1, 2 or 5 times a power of ten that is at least a hundredth of the maximum "
    "frequency. So 15 cycles/mm should give a step of 0.2 cycles/mm and 75 frequencies "
    "(before: 2 and 85). It did.",
    "",
    "**Expected:** if Zemax's coarse sampling caused the Fails, its new curve comes within "
    "0.03 of RayCrafter's at every field, as the pass rule above asks. If it is still more "
    "than 0.03 away, the cause is not the sampling, and #256 stays open. The settings "
    "changed, so `--pending` runs the whole design again; nothing else was changed, so the "
    "other analyses should repeat. The result is below.",
)
# The flat plate's result on Zemax's re-run (evaluation #256), for zemax_analyses.md.
GEOMETRIC_MTF_RESULT = (
    "## Result: Zemax's re-run of 2026-12-23 (b4adadd7b), RayCrafter dev 54b0ced7",
    "",
    (
        "**The pass holds at both fields.** At Zemax's frequencies (every 0.2 cycles/mm to 15; "
        "RayCrafter's curve ends at 5.7, so 28 are compared), RayCrafter's geometric MTF is "
        "within 0.0062 and 0.0056 of Zemax's at 0 and 0.25 degrees. The row \"Geometric MTF, every "
        "field\" is Partial against the MTF's 0.005 match limit. Scored at Zemax's own frequencies "
        "(its `geometric_mtf.txt`), as far as RayCrafter's curve goes, as the pass rule says; "
        "before, the row used Zemax's plot series between them. Zemax's first run (eb40f33ac: "
        "every 2 cycles/mm to 170, 128 x 128 rays) had no point below 2 cycles/mm, where "
        "RayCrafter's curve already falls to 0.30, and was 0.064 and 0.065 away at its own "
        "frequencies (scored 0.5340), so that Fail was Zemax's coarse sampling ([evaluation "
        "#256](https://github.com/raycrafter-optical-design/evaluation/issues/256))."
    ),
)


@dataclass(frozen=True)
class Telescope:
    """One design: its folder name, the SCT's inputs that differ from the defaults, and why."""

    name: str
    inputs: dict
    why: str
    optimise: bool = False

    @property
    def checked_inputs(self) -> dict:
        """Every input, the defaults filled in."""
        return sct.KIND.checked_inputs(self.inputs)


TELESCOPES = (
    Telescope(
        "sct_8in_f10",
        {},
        "the default telescope, the issue's example: an 8 inch f/10 with an f/2 primary",
        optimise=True,
    ),
    Telescope(
        "sct_8in_f10_flat_corrector",
        {"corrector": FLAT_PLATE},
        "the same mirrors behind a flat plate: the spheres' spherical aberration, uncorrected "
        "(an RMS spot of about 0.5 mm at the best focus)",
    ),
    Telescope(
        "sct_8in_flat_secondary",
        {"secondary": FLAT_SAME_PRIMARY},
        "a flat secondary at normal incidence (a flat mirror RayCrafter has allowed since "
        "#421) on the same f/2 primary and tube: the focus about 220 mm in front of the "
        "primary, inside the tube, and the focal length the primary's",
    ),
    Telescope(
        "sct_8in_flat_slower_primary",
        {"secondary": FLAT_SLOWER_PRIMARY},
        "a flat secondary done properly: an f/3.8 primary in the same tube, its focus 150 mm "
        "behind the primary, with a secondary of about 60 % of the aperture",
    ),
    Telescope(
        "sct_14in_f10",
        {"aperture_in": 14.0},
        "a 14 inch f/10: the corrector's higher-order residuals grow with the aperture",
    ),
)


def build(telescope: Telescope) -> Bench:
    """The bench: the instrument, its beam as wide as the corrector, two angles, three lines."""
    bench = Bench(empty=True)
    bench.add_instrument("sct", **telescope.inputs)
    # Placing a telescope gives it fields of its own (an edge field since raycrafter #459):
    # these designs have only their own, as Zemax was run on them.
    bench.remove_fields(list(range(len(bench.fields))))
    diameter_mm = sct.design(telescope.checked_inputs).diameter_mm
    bench.set_field(0, diameter_mm=diameter_mm, angle_deg=FIELD_ANGLES_DEG[0])
    for angle_deg in FIELD_ANGLES_DEG[1:]:
        bench.add_field(angle_deg=angle_deg)
    bench.set_field_wavelengths(list(WAVELENGTHS_NM))
    return bench


def exported_surfaces(bench: Bench) -> dict[str, int | list[int]]:
    """The surface numbers of the exported file: the corrector's front and its asphere, and the
    secondary, read from RayCrafter's own export (the order of ``sct.build``'s elements)."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "sct.zmx"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # what a ZMX file leaves out, said in design.json
            bench.save_zmx(str(path))
        text = path.read_text(encoding="utf-8", errors="replace")
    blocks = re.split(r"(?m)^SURF\s+(\d+)\s*$", text)
    numbers = [int(number) for number in blocks[1::2]]
    asphere = [n for n, block in zip(numbers, blocks[2::2]) if "TYPE EVENASPH" in block]
    mirrors = [n for n, block in zip(numbers, blocks[2::2]) if "GLAS MIRROR" in block]
    if len(asphere) != 1 or len(mirrors) != 2:
        raise ValueError(f"Expected one asphere and two mirrors, found {asphere}, {mirrors}")
    return {"corrector_front": asphere[0] - 1, "asphere": asphere[0], "secondary": mirrors[1]}


def expected(telescope: Telescope, bench: Bench) -> dict[str, float]:
    """RayCrafter's numbers for ``zemax_analyses.md``."""
    design = sct.design(telescope.checked_inputs)
    summary = bench.summary()
    paraxial = {}
    for wavelength_nm in WAVELENGTHS_NM:
        bench.set_field_wavelengths([wavelength_nm])
        paraxial[wavelength_nm] = bench.summary().back_focal_length_mm
    bench.set_field_wavelengths(list(WAVELENGTHS_NM))
    on_axis_d = bench.psf(0)  # field 0 is on the axis at the d line
    seidel = bench.seidel(0)
    # The mirrors' rows by name: a flat mirror adds nothing, and has no row.
    mirror_rows = [
        row for row, label in enumerate(seidel.surface_labels) if label in ("Primary", "Secondary")
    ]
    return {
        "effective_focal_length_mm": summary.effective_focal_length_mm,
        "f_number": summary.f_number,
        "primary_radius_mm": design.primary_radius_mm,
        "secondary_radius_mm": design.secondary_radius_mm or float("inf"),
        "spacing_mm": design.spacing_mm,
        "paraxial_back_focus_d_mm": paraxial[D_LINE_NM],
        "paraxial_back_focus_c_mm": paraxial[C_LINE_NM],
        "paraxial_back_focus_f_mm": paraxial[F_LINE_NM],
        "image_from_secondary_mm": design.image_distance_mm,
        "back_focus_behind_primary_mm": design.back_focus_mm,
        "secondary_diameter_mm": 2 * design.secondary_semi_aperture_mm,
        "obstruction_ratio": design.obstruction_share,
        "rms_spot_d_on_axis_um": summary.rms_spot_radius_um[0],
        "rms_spot_d_quarter_degree_um": summary.rms_spot_radius_um[3],
        "strehl_d_on_axis": on_axis_d.strehl,
        "rms_wavefront_d_on_axis_waves": on_axis_d.rms_wavefront_waves,
        "chief_ray_d_quarter_degree_mm": summary.chief_ray_image_mm[3][1],
        "seidel_s1_sum": float(seidel.terms[:, 0].sum()),
        "seidel_s2_mirrors": float(seidel.terms[mirror_rows, 1].sum()),
    }


def settings(telescope: Telescope, numbers: dict[str, float], bench: Bench) -> dict:
    """``zemax_analyses.json``: the standard set, plus ``chromatic`` and maybe ``optimise``."""
    design = sct.design(telescope.checked_inputs)
    # The MTF to the d line's cutoff, 1 / (lambda N), rounded up.
    cutoff_per_mm = 1.0 / (D_LINE_NM * 1e-6 * design.focal_ratio)
    content: dict = {
        "zmx": f"{telescope.name}.zmx",
        "as_exported": {
            "field_type": "Angle",
            "fields_y": list(FIELD_ANGLES_DEG),
            "afocal_image_space": False,
            "wavelengths_um": [round(nm / 1000, 7) for nm in (D_LINE_NM, F_LINE_NM, C_LINE_NM)],
            "aperture_type": "FloatByStopSize",
            "aperture_value": design.diameter_mm / 2,
        },
        "sampling": {
            "ray_rings": 12,
            "fft_pupil": "S_256x256",
            "wavefront_map": "S_64x64",
            "huygens_pupil": "S_128x128",
            "huygens_image": "S_128x128",
            # A tenth of a micrometre per unit of focal ratio: the 128-pixel grid spans about
            # 18 Airy radii; the flat plate's spot, about 1 mm across, needs 30 times more.
            "huygens_image_delta_um": [
                round(0.1 * design.focal_ratio * (30 if design.corrector == FLAT_PLATE else 1), 3)
            ]
            * len(FIELD_ANGLES_DEG),
            "mtf_max_per_mm": float(round(cutoff_per_mm)),
            "focus_range_mm": 2.0 if design.corrector == FLAT_PLATE else 0.5,
            "encircled_energy": True,
        },
        "chromatic": {
            "reason": "raycrafter #421: each line's focus in Zemax, the corrector's colour",
        },
    }
    if design.corrector == FLAT_PLATE:
        # Too aberrated for a diffraction MTF: RayCrafter gives its geometric MTF, compared only
        # with Zemax's Geometric MTF (raycrafter #551; evaluation #225, WP8).
        # The range and rays of evaluation #256: about 8 / (RMS spot radius) at the worst field
        # (Zemax's 536 um at 0 degrees, run eb40f33ac), where the curve has fallen to near 0,
        # and 1024 x 1024 rays.
        content["sampling"]["geometric_mtf"] = {
            "max_per_mm": GEOMETRIC_MTF_MAX_PER_MM,
            "sample_size": "S_1024x1024",
            "multiply_by_diffraction_limit": True,
        }
    if telescope.optimise:
        surfaces = exported_surfaces(bench)
        content["optimise"] = {
            "focal_length_mm": round(numbers["effective_focal_length_mm"], 6),
            "same_focus_wavelengths": None,
            "merit_wavelengths": None,
            "criteria": ["spot", "wavefront"],
            "radius_surfaces": [surfaces["corrector_front"], surfaces["secondary"]],
            "asphere_terms": [[surfaces["asphere"], number] for number in ASPHERE_PARAMETERS],
            # The corrector stays a plate: its edge at least half its centre thickness. No air
            # limits: the thicknesses after a mirror are negative (evaluation #217).
            "boundaries": {"glass_edge_mm": round(0.5 * design.corrector_thickness_mm, 6)},
            "reason": "raycrafter #421: how much Zemax's optimiser improves RayCrafter's design",
        }
    return content


def title(telescope: Telescope) -> str:
    """The design's title, e.g. "SCT, 8 inch f/10, Schmidt corrector, convex secondary"."""
    design = sct.design(telescope.checked_inputs)
    inches = telescope.checked_inputs["aperture_in"]
    return (
        f"SCT, {inches:g} inch f/{design.focal_ratio:.3g}, {CORRECTORS[design.corrector].lower()} "
        f"corrector, {SECONDARIES[design.secondary].lower()} secondary"
    )


def design_record(telescope: Telescope, numbers: dict[str, float]) -> dict:
    """``design.json``."""
    design = sct.design(telescope.checked_inputs)
    return {
        "name": telescope.name,
        "group": "schmidt_cassegrains",
        "title": title(telescope),
        "summary": (
            "RayCrafter's Schmidt-Cassegrain instrument, which it designs itself: a corrector "
            f"plate {design.diameter_mm:g} mm across (the stop), a spherical primary of "
            f"f/{design.primary_focal_ratio:.2f} and a "
            f"{SECONDARIES[design.secondary].lower().split(',')[0]} secondary, "
            f"f = {numbers['effective_focal_length_mm']:.1f} mm; collimated beams as wide as the "
            "corrector at 0 and 0.25 degrees, at the d, C and F lines; image at the d line's best "
            "focus. The secondary's shadow is a central obstruction with no vanes."
        ),
        "tests": (
            f"{telescope.why}. The telescope is designed by RayCrafter (raycrafter #421): its "
            "focal length, focus, obstruction and aberrations, the corrector an even asphere."
        ),
        "raycrafter_issues": [421],
        "raycrafter_project": f"{telescope.name}.raycrafter",
        "zmx": f"{telescope.name}.zmx",
        "wavelengths_um": [round(nm / 1000, 7) for nm in WAVELENGTHS_NM],
        "lede": (
            "A Schmidt-Cassegrain RayCrafter designs live from its aperture and focal ratios. "
            "The expected numbers and passes are in zemax_analyses.md."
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
    design = sct.design(telescope.checked_inputs)
    inputs = ", ".join(f"{name}={value!r}" for name, value in telescope.inputs.items())
    a4, a6, a8 = design.corrector_coefficients
    corrector = (
        f"front radius {design.corrector_front_radius_mm:.1f} mm, back an even asphere with "
        f"A4 {a4:.6e}, A6 {a6:.6e}, A8 {a8:.6e}"
        if design.corrector == ASPHERE
        else "flat both sides"
    )
    secondary = (
        "flat, at normal incidence"
        if design.secondary_radius_mm is None
        else f"convex, radius {design.secondary_radius_mm:.3f} mm"
    )
    back = numbers["back_focus_behind_primary_mm"]
    strehl = (
        f"{numbers['strehl_d_on_axis']:.4f}"
        if numbers["strehl_d_on_axis"] == numbers["strehl_d_on_axis"]  # not NaN
        else "none (RayCrafter gives none: the wavefront is too far from a sphere)"
    )
    where = (
        f"{-back:.3f} mm in front of the primary, inside the tube"
        if back < 0
        else f"{back:.3f} mm behind the primary"
    )
    lines = [
        f"# Zemax analyses: {title(telescope)}",
        "",
        "What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs",
        "`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which",
        "writes `Zemax_reference_output/`. Rebuilt by",
        "`python -m evaluation_tools.from_raycrafter.sct_designs`.",
        "",
        "## The design",
        "",
        f'RayCrafter\'s SCT instrument (`add_instrument("sct"{", " + inputs if inputs else ""})`), '
        f"traced unfolded: a corrector of N-BK7, {design.diameter_mm:g} mm across and "
        f"{design.corrector_thickness_mm:.3f} mm thick ({corrector}), the aperture stop; the "
        f"secondary's shadow, a disc {numbers['secondary_diameter_mm']:.1f} mm across with no "
        f"vanes; a spherical primary of radius {design.primary_radius_mm:.3f} mm, "
        f"{design.tube_length_mm:.3f} mm behind the corrector's front; a secondary {secondary}, "
        f"{design.spacing_mm:.3f} mm in front of the primary. Collimated beams "
        f"{design.diameter_mm:g} mm across at 0 and 0.25 degrees, at d (587.5618 nm, Zemax's "
        "wavelength 1), F (486.1327 nm, 2) and C (656.2725 nm, 3). The image is at the d line's "
        f"best focus, {where}.",
        "",
        f"## What is tested ([raycrafter #421]({ISSUE}))",
        "",
        f"{telescope.why[0].upper()}{telescope.why[1:]}. RayCrafter designs the corrector and "
        "mirrors with its own meridional trace (`raycrafter.core.sct_design`); Optiland and Zemax "
        "trace the result. The standard set is run, with the Diffraction Encircled Energy, and "
        "the `chromatic` step.",
        "",
        "## Expected (RayCrafter, at the pin of this commit)",
        "",
        "| Number | RayCrafter |",
        "|---|---|",
        f"| Effective focal length, d | {numbers['effective_focal_length_mm']:.4f} mm |",
        f"| Working f-number | {numbers['f_number']:.4f} |",
        f"| Paraxial focus from the secondary, d | {numbers['paraxial_back_focus_d_mm']:.4f} mm |",
        f"| Paraxial focus from the secondary, C | {numbers['paraxial_back_focus_c_mm']:.4f} mm |",
        f"| Paraxial focus from the secondary, F | {numbers['paraxial_back_focus_f_mm']:.4f} mm |",
        f"| Image from the secondary | {numbers['image_from_secondary_mm']:.4f} mm |",
        f"| Image from the primary | {where} |",
        f"| Secondary (and shadow) diameter | {numbers['secondary_diameter_mm']:.1f} mm "
        f"({100 * numbers['obstruction_ratio']:.1f} % of D) |",
        f"| RMS spot, d, on the axis | {numbers['rms_spot_d_on_axis_um']:.3f} um |",
        f"| RMS spot, d, 0.25 degrees | {numbers['rms_spot_d_quarter_degree_um']:.3f} um |",
        f"| Strehl ratio, d, on the axis | {strehl} |",
        f"| RMS wavefront, d, on the axis | {numbers['rms_wavefront_d_on_axis_waves']:.4f} waves |",
        f"| Chief ray at the image, d, 0.25 degrees | "
        f"{numbers['chief_ray_d_quarter_degree_mm']:.5f} mm |",
        f"| Seidel S_I, sum of all surfaces | {numbers['seidel_s1_sum']:.6f} |",
        f"| Seidel S_II, the two mirrors | {numbers['seidel_s2_mirrors']:.6f} |",
        "",
        "## What counts as a pass",
        "",
        "- Effective focal length within 0.01 %; the paraxial foci of `by_wavelength.csv` within "
        "0.002 mm of RayCrafter's (in Zemax the image distance is measured from the secondary, "
        "back along the folded path).",
        "- The image where RayCrafter puts it: Zemax's best focus of the d line within 0.02 mm "
        "(with a flat plate, within 0.5 mm: the best focus of a large spot is shallow).",
        "- The central obstruction: Zemax's spot and PSF lose the same share of the light "
        "(the obstruction's surface in the export is a circular obscuration).",
        "- Seidel sums (`zemax_seidel`, where run) within 2 % of RayCrafter's.",
        "- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual "
        "tolerances of the comparison pages.",
    ]
    if design.corrector == FLAT_PLATE:
        lines += [
            "",
            "## Geometric MTF ([raycrafter #551]"
            "(https://github.com/raycrafter-optical-design/raycrafter/issues/551); "
            "evaluation #225, WP8)",
            "",
            "At 0 and 0.25 degrees the aberrations are too large for a diffraction MTF, so "
            "RayCrafter (since raycrafter #551) gives its geometric MTF there: from where the rays "
            "land, times the diffraction limit. It is compared only with Zemax's Geometric MTF, "
            'asked for here (`sampling.geometric_mtf`: a 128 x 128 pupil of rays, "Multiply by '
            "diffraction limit\" on, to the design's `mtf_max_per_mm`).",
            "",
            "**Pass:** RayCrafter's geometric MTF within 0.03 of Zemax's at every one of its "
            "frequencies up to Zemax's last, both azimuths, at those fields.",
            "",
            *GEOMETRIC_MTF_RERUN,
            "",
            *GEOMETRIC_MTF_RESULT,
        ]
    if telescope.optimise:
        lines += [
            "",
            "## Zemax's optimiser from RayCrafter's design (`optimise`)",
            "",
            "Zemax's local optimiser (damped least squares) from the file as exported, varying "
            "what RayCrafter's design varies: the corrector's front radius, its asphere's r^4, "
            "r^6 and r^8 terms, the secondary's radius and the image distance; the primary (its "
            "focal ratio an input), the spacing, thicknesses and glass kept; EFFL held; the "
            "wizard's RMS spot (and, separately, RMS wavefront) about the centroid over both "
            "fields and all three lines. RayCrafter's own merit is the on-axis rays at d, C and F "
            "(C and F at half weight), so this is not pass or fail: it says how much room Zemax "
            "finds. Read `optimise/<criterion>/before.json` and `after.json`: the coma at 0.25 "
            "degrees is the classic SCT's and no variable here removes it, so look at the "
            "on-axis spot and wavefront. If either improves by more than about 10 %, RayCrafter's "
            "corrector is short of a local optimum and worth a look (the asphere terms before "
            "and after show where).",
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
        ("zemax_analyses.json", settings(telescope, numbers, bench)),
    ):
        text = json.dumps(content, indent=1) + "\n"
        (folder / file_name).write_text(text, encoding="utf-8")
    (folder / "zemax_analyses.md").write_text(markdown(telescope, numbers), encoding="utf-8")
    print(f"{telescope.name}: written")


def main() -> None:
    """Write every SCT design."""
    for telescope in TELESCOPES:
        write(telescope)


if __name__ == "__main__":
    main()
