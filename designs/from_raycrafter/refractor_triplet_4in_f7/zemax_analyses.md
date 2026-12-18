# Zemax analyses: Refractor, triplet apochromat, 4 inch f/7

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which
writes `Zemax_reference_output/`. Rebuilt by
`python -m evaluation_tools.from_raycrafter.refractor_designs`.

## The design

RayCrafter's refractor instrument (`add_instrument("refractor", objective="triplet", aperture_in=4, focal_ratio=7)`): Triplet apochromat, S-FPL53 / N-KZFS2 / S-FPL53, 101.6 mm across. Radii 1290.411, -321.450, -291.135, -10048.347, 501.247, -634.961 mm; centre thicknesses 8.088, 6.096, 7.664 mm; air gaps 0.833, 0.406 mm. The first lens is the stop. Collimated beams 101.6 mm across at 0 and 0.5 degrees, at d (587.5618 nm, Zemax's wavelength 1), F (486.1327 nm, 2) and C (656.2725 nm, 3). The image is at the d line's best focus.

## What is tested ([raycrafter #420](https://github.com/raycrafter-optical-design/raycrafter/issues/420))

The triplet apochromat at its default: three elements, the rear ones widened to pass the beam the negative middle element spreads. RayCrafter designs the objective with its own meridional trace (`raycrafter.core.objective_design`); Optiland and Zemax trace the result. The standard set is run, with the Diffraction Encircled Energy, and the `chromatic` step: each line's first-order and on-axis numbers, Zemax's `AXCL` for each pair of lines, and its Chromatic Focal Shift.

## Expected (RayCrafter, pinned d9d17c3)

| Number | RayCrafter |
|---|---|
| Effective focal length, d | 711.2000 mm |
| Working f-number | 7.0000 |
| Paraxial focus from the last surface, d | 706.7327 mm |
| Paraxial focus from the last surface, C | 706.7413 mm |
| Paraxial focus from the last surface, F | 706.7413 mm |
| Secondary spectrum (d from C and F) | -0.0086 mm, f/82,235 |
| Image from the last surface | 706.6718 mm |
| RMS spot, d, on the axis | 0.536 um |
| RMS spot, d, 0.5 degrees | 3.971 um |
| Strehl ratio, d, on the axis | 0.9961 |
| RMS wavefront, d, on the axis | 0.0099 waves |
| Chief ray at the image, d, 0.5 degrees | 6.20601 mm |

## What counts as a pass

- The glasses: Zemax's index of each at d, C and F (`surfaces.csv`) within 1e-5 of RayCrafter's.
- Effective focal length within 0.01 %; C and F at one paraxial focus in Zemax: `AXCL 2 3` below 0.001 mm (RayCrafter makes it below 1e-6 of the focal length).
- The secondary spectrum: Zemax's `AXCL 1 2` and the paraxial foci of `by_wavelength.csv` within 1 % (or 0.002 mm) of RayCrafter's.
- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual tolerances of the comparison pages.

## Zemax's optimiser from RayCrafter's design (`optimise`)

Zemax's local optimiser (damped least squares) from the file as exported, the radii and the image distance varied, thicknesses and glasses kept, EFFL held and `AXCL 2 3` = 0, with the wizard's RMS spot (and, separately, RMS wavefront) about the centroid over both fields at the d line (C and F weighted 0 for the wizard). Its merit is close to RayCrafter's (the d line's spot on the axis and its coma at 0.5 degrees) but not the same, so this is not pass or fail: it says how much room Zemax finds. Read `optimise/<criterion>/before.json` and `after.json`: if the d-line Strehl or RMS spot on the axis or at 0.5 degrees improves by more than about 10 %, RayCrafter's design is short of a local optimum and worth a look; the radii before and after show where. `system.zmx` there is the optimised design, for RayCrafter to load.
