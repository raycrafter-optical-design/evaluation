"""Designs of catalogue cylindrical lenses (raycrafter #365), so they can be rebuilt.

Two benches of vendors' parts, each an anamorphic beam expander in front of a spherical
achromat: a Thorlabs LK1662L1-A plano-concave cylinder (f = -50 mm, 22 x 20 mm, rectangular) and
a Thorlabs ACY254-100-A cylindrical achromat (f = 100 mm, two glasses), spaced so that together
they expand the beam twice in their power section and leave it collimated (afocal), then a
Thorlabs AC254-100-A achromat that focuses it. The image is anamorphic: f/12.5 in the section
the cylinders leave alone, about f/6.25 in their power section. A collimated 8 mm beam at 0 and
0.5 degrees
(in y), at the d, C and F lines (d first, so it is Zemax's primary wavelength 1; the export writes
F as 2 and C as 3); the image at the d line's best focus (RMS wavefront).

=================================== ===================================================
``cylinder_catalogue_expander_y``   the cylinders at turn 0: power in y, the fields cross
                                    their power section
``cylinder_catalogue_expander_x``   the same turned 90 degrees: power in x, the fields lie
                                    along their axes
=================================== ===================================================

Each gets ``sections`` (each section's focal lengths at each wavelength, in Zemax).

The benches use catalogue cylinders, which RayCrafter offers from the ``dev`` commit that merges
its branch ``cylinder-catalogues-365``. Until the pin reaches it, run this with a RayCrafter
checkout that has them on ``PYTHONPATH`` (and check ``raycrafter.__file__``); the pinned
RayCrafter opens and exports the saved projects, whose lenses are stored in full. Run from the
repository root to write each design's ``.raycrafter``, ``design.json``,
``zemax_analyses.json`` and ``zemax_analyses.md`` (then ``export_zmx`` writes the ``.zmx``)::

    PYTHONPATH=<raycrafter checkout> uv run python -m evaluation_tools.from_raycrafter.cylinder_designs
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace

from raycrafter.api import Bench
from raycrafter.core.cylinder_focus import section_summaries
from raycrafter.core.state import OpticalState
from scipy.optimize import brentq

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
D_LINE_NM, F_LINE_NM, C_LINE_NM = 587.5618, 486.1327, 656.2725
WAVELENGTHS_NM = (D_LINE_NM, C_LINE_NM, F_LINE_NM)  # d first: Zemax's primary
ZEMAX_WAVELENGTHS = {D_LINE_NM: 1, F_LINE_NM: 2, C_LINE_NM: 3}  # the numbers in the export
FIELD_ANGLES_DEG = (0.0, 0.5)
BEAM_DIAMETER_MM = 8.0
NEGATIVE_CYLINDER = "LK1662L1-A"  # f = -50 mm, 22 x 20 mm
CYLINDRICAL_ACHROMAT = "ACY254-100-A"  # f = 100 mm, N-BK7 / N-SF2 (Thorlabs)
FOCUSING_ACHROMAT = "AC254-100-A"
FIRST_LENS_Z_MM = 20.0
FOCUSING_GAP_MM = 20.0  # from the cylindrical achromat to the focusing one
ISSUE = "https://github.com/raycrafter-optical-design/raycrafter/issues/365"


@dataclass(frozen=True)
class CylinderDesign:
    """One design: its folder name, the cylinders' turn (degrees) and why it is here."""

    name: str
    turn_deg: float
    why: str

    @property
    def power_section(self) -> str:
        """The section the cylinders have their power in: "y" at turn 0, "x" at 90."""
        return "y" if self.turn_deg == 0.0 else "x"


DESIGNS = (
    CylinderDesign(
        "cylinder_catalogue_expander_y",
        0.0,
        "the cylinders' power in y, so the 0.5 degree field crosses their power section",
    ),
    CylinderDesign(
        "cylinder_catalogue_expander_x",
        90.0,
        "the same turned 90 degrees, power in x, so the 0.5 degree field lies along the "
        "cylinders' axes, and the rectangular LK1662L1-A is turned with them",
    ),
)


def expander_power(bench: Bench, section: str) -> float:
    """1 / the expander's effective focal length (1/mm) in its power section: zero when afocal.
    The focusing lens is not yet on the bench."""
    sections = section_summaries(bench.state())
    return 1.0 / getattr(sections, section).effective_focal_length


def build(design: CylinderDesign) -> Bench:
    """The bench: the expander made afocal at the d line, the achromat, the beams, the image at
    the d line's best focus."""
    bench = Bench(empty=True)
    bench.add_lens(NEGATIVE_CYLINDER, front_z_mm=FIRST_LENS_Z_MM)
    bench.add_lens(CYLINDRICAL_ACHROMAT, front_z_mm=FIRST_LENS_Z_MM + 60.0)
    for index in (0, 1):
        bench.set_lens_rotation(index, design.turn_deg)
    bench.set_field(0, diameter_mm=BEAM_DIAMETER_MM, angle_deg=FIELD_ANGLES_DEG[0])
    bench.set_field_wavelengths([D_LINE_NM])

    def power(gap_mm: float) -> float:
        bench.set_gap(0, gap_mm)
        return expander_power(bench, design.power_section)

    bench.set_gap(0, round(brentq(power, 30.0, 80.0, xtol=1e-10), 6))
    back_z = bench.state().elements[1].back_z
    bench.add_lens(FOCUSING_ACHROMAT, front_z_mm=back_z + FOCUSING_GAP_MM)
    for angle_deg in FIELD_ANGLES_DEG[1:]:
        bench.add_field(angle_deg=angle_deg)
    bench.set_field_wavelengths(list(WAVELENGTHS_NM))
    bench.select_field(0)  # on the axis, at the d line
    bench.autofocus("wavefront")
    return bench


def at_wavelength(state: OpticalState, wavelength_nm: float) -> OpticalState:
    """The design with its selected field at another wavelength: what ``section_summaries``
    works the first order out at."""
    fields = list(state.fields)
    index = state.selected_field_index
    fields[index] = replace(fields[index], wavelength_nm=wavelength_nm)
    return replace(state, fields=fields)


def sections_by_zemax_wavelength(state: OpticalState) -> dict[int, dict[str, dict[str, float]]]:
    """RayCrafter's effective and back focal lengths (mm) of each section ("x", "y") at each
    wavelength, by Zemax's number for it in the export: what the ``sections`` step is checked
    against (``step_checks.cylinder_checks``)."""
    by_wavelength = {}
    for wavelength_nm in WAVELENGTHS_NM:
        sections = section_summaries(at_wavelength(state, wavelength_nm))
        by_wavelength[ZEMAX_WAVELENGTHS[wavelength_nm]] = {
            name: {
                "effective_focal_length_mm": getattr(sections, name).effective_focal_length,
                "back_focal_length_mm": getattr(sections, name).back_focal_length,
            }
            for name in ("x", "y")
        }
    return by_wavelength


def expected(bench: Bench) -> dict:
    """RayCrafter's numbers for ``zemax_analyses.md``."""
    state = bench.state()
    by_wavelength = sections_by_zemax_wavelength(state)
    summary = bench.summary()
    psfs = [bench.psf(index) for index in range(len(FIELD_ANGLES_DEG))]  # d-line fields first
    return {
        "sections_by_zemax_wavelength": by_wavelength,
        "image_from_last_surface_mm": state.image_z - state.elements[-1].back_z,
        "rms_spot_d_um": [summary.rms_spot_radius_um[index] for index in range(2)],
        "rms_wavefront_d_waves": [psf.rms_wavefront_waves for psf in psfs],
        "strehl_d": [psf.strehl for psf in psfs],
        "expander_gap_mm": state.elements[1].z - state.elements[0].back_z,
    }


def settings(design: CylinderDesign) -> dict:
    """``zemax_analyses.json``: the standard set, plus ``sections``."""
    return {
        "zmx": f"{design.name}.zmx",
        "as_exported": {
            "field_type": "Angle",
            "fields_y": list(FIELD_ANGLES_DEG),
            "afocal_image_space": False,
            "wavelengths_um": [round(nm / 1000, 7) for nm in (D_LINE_NM, F_LINE_NM, C_LINE_NM)],
            "aperture_type": "EntrancePupilDiameter",
            "aperture_value": BEAM_DIAMETER_MM,
        },
        "sampling": {
            "ray_rings": 10,
            "fft_pupil": "S_256x256",
            "wavefront_map": "S_64x64",
            "huygens_pupil": "S_128x128",
            "huygens_image": "S_256x256",
            "huygens_image_delta_um": 1.0,
            # The faster section is f/6.25: its cutoff at the d line is 272 cycles/mm.
            "mtf_max_per_mm": 300.0,
            # Zemax's own rays depart from a plane in the pupil by 0.013 (the f/6.25 section's
            # spherical aberration), over the 0.005 where its FFT MTF is itself an
            # approximation (``zemax_settings.huygens_mtf_analysis``): its Huygens MTF as well.
            # A window of 853 um (Nyquist at 300 cycles/mm) against a spot about 150 um across.
            "huygens_mtf": True,
            "huygens_mtf_pupil": "S_256x256",
            "huygens_mtf_image": "S_512x512",
            "focus_range_mm": 0.5,
            "encircled_energy": True,
        },
        "sections": {
            "reason": "raycrafter #365: each section's focal lengths at d, F and C, in Zemax",
        },
    }


def design_record(design: CylinderDesign, numbers: dict) -> dict:
    """``design.json``."""
    power = design.power_section
    return {
        "name": design.name,
        "group": "cylinders",
        "title": f"Catalogue cylinders: anamorphic beam expander, power in {power}",
        "summary": (
            f"Thorlabs {NEGATIVE_CYLINDER} and {CYLINDRICAL_ACHROMAT}, turned "
            f"{design.turn_deg:g} degrees (power in {power}), "
            f"{numbers['expander_gap_mm']:.4f} mm apart, a 2x expander in {power}, then an "
            f"{FOCUSING_ACHROMAT} {FOCUSING_GAP_MM:g} mm behind; a collimated "
            f"{BEAM_DIAMETER_MM:g} mm beam at 0 and 0.5 degrees, at the d, C and F lines; image "
            "at the d line's best focus."
        ),
        "tests": (
            f"{design.why[0].upper()}{design.why[1:]}. Catalogue cylinders as RayCrafter reads "
            "them from the vendor's files (raycrafter #365): a rectangle, a cylindrical "
            "achromat of two glasses, both sections' focal lengths at three wavelengths."
        ),
        "raycrafter_issues": [365],
        "raycrafter_project": f"{design.name}.raycrafter",
        "zmx": f"{design.name}.zmx",
        "wavelengths_um": [round(nm / 1000, 7) for nm in WAVELENGTHS_NM],
        "lede": (
            "Catalogue cylindrical lenses in an anamorphic beam expander. Each section's effective "
            "and back focal lengths match Zemax at d, F and C to 2e-6 mm "
            '(zemax_step_checks.json), and the standard set matches. The MTF is "Zemax unsure": '
            "Zemax's FFT and Huygens MTFs differ by 0.03, and RayCrafter's lies within 0.009 of "
            "the range between them."
        ),
        "findings": [],
        "export_leaves_out": [
            "- which wavelength each field has (they come back as the angles at the main "
            "wavelength, plus an on-axis field for each other wavelength)",
        ],
    }


def _number(value: float | None, digits: int = 4) -> str:
    """A length for the table: "inf" for no power."""
    if value is None or math.isinf(value):
        return "inf"
    return f"{value:.{digits}f}"


def markdown(design: CylinderDesign, numbers: dict) -> str:
    """``zemax_analyses.md``: the design, what is tested, the expected numbers and the passes."""
    record = design_record(design, numbers)
    rows = []
    names = {1: "d", 2: "F", 3: "C"}
    for zemax_number, sections in sorted(numbers["sections_by_zemax_wavelength"].items()):
        for name in ("y", "x"):
            rows.append(
                f"| {names[zemax_number]} ({zemax_number}) | {name} | "
                f"{_number(sections[name]['effective_focal_length_mm'])} | "
                f"{_number(sections[name]['back_focal_length_mm'])} |"
            )
    spots = ", ".join(f"{value:.3f}" for value in numbers["rms_spot_d_um"])
    waves = ", ".join(f"{value:.4f}" for value in numbers["rms_wavefront_d_waves"])
    strehls = ", ".join(f"{value:.4f}" for value in numbers["strehl_d"])
    lines = [
        f"# Zemax analyses: {record['title']}",
        "",
        "What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs",
        "`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which",
        "writes `Zemax_reference_output/`. Rebuilt by",
        "`python -m evaluation_tools.from_raycrafter.cylinder_designs`.",
        "",
        "## The design",
        "",
        f"{record['summary']} The expander is made afocal at the d line in its power section "
        "(RayCrafter's paraxial x and y sections, `cylinder_focus.section_summaries`); the other "
        "section passes it unchanged, so the image is anamorphic: f/12.5 in one section, about "
        "f/6.25 in the other. Every lens is read from RayCrafter's catalogue as the vendor's file "
        "gives it.",
        "",
        f"## What is tested ([raycrafter #365]({ISSUE}))",
        "",
        f"{record['tests']} The standard set (rays, spots, fans, wavefront, Strehl ratio, MTF, "
        "encircled energy), Zemax's Huygens MTF beside its FFT MTF (its rays depart from a "
        "plane in the pupil by 0.013), and the `sections` step: each section's effective and "
        "back focal "
        "lengths at d, F and C by a paraxial ray and a near-axis real ray, and `EFLX` / `EFLY`. "
        "Zemax's own first-order data (`EFFL`, pupils) are of the y-z section alone.",
        "",
        "## Expected (RayCrafter, branch `cylinder-catalogues-365`)",
        "",
        "Each section's first order (mm; the back focal length from the last surface):",
        "",
        "| Wavelength (Zemax's number) | Section | EFL | BFL |",
        "|---|---|---|---|",
        *rows,
        "",
        f"- Image from the last surface: {numbers['image_from_last_surface_mm']:.4f} mm.",
        f"- RMS spot at d, 0 and 0.5 degrees: {spots} um.",
        f"- RMS wavefront at d, 0 and 0.5 degrees: {waves} waves; Strehl ratio {strehls}.",
        "",
        "## What counts as a pass",
        "",
        "- No `as_exported:` warning; the glasses' indices at d, F and C within 1e-5.",
        "- `sections/by_wavelength.csv`: every section's effective and back focal length at every "
        "wavelength within 0.01 % (or 0.002 mm) of the table above, by both rays; an afocal "
        "section is infinite in both. `EFLX` and `EFLY` agree with the d rows.",
        "- The standard set within the usual tolerances of the comparison pages.",
    ]
    return "\n".join(lines) + "\n"


def write(design: CylinderDesign) -> dict:
    """Write one design's folder (all but the ``.zmx``); return its expected numbers."""
    folder = FROM_RAYCRAFTER / design.name
    folder.mkdir(exist_ok=True)
    bench = build(design)
    bench.save_project(str(folder / f"{design.name}.raycrafter"))
    numbers = expected(bench)
    for file_name, content in (
        ("design.json", design_record(design, numbers)),
        ("zemax_analyses.json", settings(design)),
    ):
        text = json.dumps(content, indent=1) + "\n"
        (folder / file_name).write_text(text, encoding="utf-8")
    (folder / "zemax_analyses.md").write_text(markdown(design, numbers), encoding="utf-8")
    print(f"{design.name}: written")
    return numbers


def main() -> None:
    """Write every design."""
    for design in DESIGNS:
        write(design)


if __name__ == "__main__":
    main()
