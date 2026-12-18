# Zemax analyses: Refractor, ed doublet apochromat, 4 inch f/7

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which
writes `Zemax_reference_output/`. Rebuilt by
`python -m evaluation_tools.from_raycrafter.refractor_designs`.

## The design

RayCrafter's refractor instrument (`add_instrument("refractor", objective="ed_doublet", aperture_in=4, focal_ratio=7)`): ED doublet apochromat, S-FPL53 / N-KZFS2, 101.6 mm across. Radii 392.402, -201.695, -206.905, -686.295 mm; centre thicknesses 12.852, 6.096 mm; air gaps 0.406 mm. The first lens is the stop. Collimated beams 101.6 mm across at 0 and 0.5 degrees, at d (587.5618 nm, Zemax's wavelength 1), F (486.1327 nm, 2) and C (656.2725 nm, 3). The image is at the d line's best focus.

## What is tested ([raycrafter #420](https://github.com/raycrafter-optical-design/raycrafter/issues/420))

The ED doublet apochromat at its default focal ratio: S-FPL53 and N-KZFS2, glasses no design here has used before. RayCrafter designs the objective with its own meridional trace (`raycrafter.core.objective_design`); Optiland and Zemax trace the result. The standard set is run, with the Diffraction Encircled Energy, and the `chromatic` step: each line's first-order and on-axis numbers, Zemax's `AXCL` for each pair of lines, and its Chromatic Focal Shift.

## Expected (RayCrafter, pinned d9d17c3)

| Number | RayCrafter |
|---|---|
| Effective focal length, d | 711.2000 mm |
| Working f-number | 7.0000 |
| Paraxial focus from the last surface, d | 701.4715 mm |
| Paraxial focus from the last surface, C | 701.4801 mm |
| Paraxial focus from the last surface, F | 701.4801 mm |
| Secondary spectrum (d from C and F) | -0.0086 mm, f/82,966 |
| Image from the last surface | 701.4456 mm |
| RMS spot, d, on the axis | 1.049 um |
| RMS spot, d, 0.5 degrees | 4.139 um |
| Strehl ratio, d, on the axis | 0.9848 |
| RMS wavefront, d, on the axis | 0.0196 waves |
| Chief ray at the image, d, 0.5 degrees | 6.20632 mm |

## What counts as a pass

- The glasses: Zemax's index of each at d, C and F (`surfaces.csv`) within 1e-5 of RayCrafter's.
- Effective focal length within 0.01 %; C and F at one paraxial focus in Zemax: `AXCL 2 3` below 0.001 mm (RayCrafter makes it below 1e-6 of the focal length).
- The secondary spectrum: Zemax's `AXCL 1 2` and the paraxial foci of `by_wavelength.csv` within 1 % (or 0.002 mm) of RayCrafter's.
- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual tolerances of the comparison pages.
