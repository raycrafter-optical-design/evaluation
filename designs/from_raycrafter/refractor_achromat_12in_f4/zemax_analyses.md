# Zemax analyses: Refractor, achromat, 12 inch f/4

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which
writes `Zemax_reference_output/`. Rebuilt by
`python -m evaluation_tools.from_raycrafter.refractor_designs`.

## The design

RayCrafter's refractor instrument (`add_instrument("refractor", objective="achromat", aperture_in=12, focal_ratio=4)`): Achromat, N-BK7 / N-F2, 304.8 mm across. Radii 714.769, -422.962, -427.352, -1890.234 mm; centre thicknesses 53.990, 18.288 mm; air gaps 1.219 mm. The first lens is the stop. Collimated beams 304.8 mm across at 0 and 0.5 degrees, at d (587.5618 nm, Zemax's wavelength 1), F (486.1327 nm, 2) and C (656.2725 nm, 3). The image is at the d line's best focus.

## What is tested ([raycrafter #420](https://github.com/raycrafter-optical-design/raycrafter/issues/420))

A large fast achromat that RayCrafter builds although it is poor (about 0.5 waves RMS): the PSF, Strehl ratio and MTF far from the diffraction limit. RayCrafter designs the objective with its own meridional trace (`raycrafter.core.objective_design`); Optiland and Zemax trace the result. The standard set is run, with the Diffraction Encircled Energy, and the `chromatic` step: each line's first-order and on-axis numbers, Zemax's `AXCL` for each pair of lines, and its Chromatic Focal Shift.

## Expected (RayCrafter, pinned d9d17c3)

| Number | RayCrafter |
|---|---|
| Effective focal length, d | 1219.2000 mm |
| Working f-number | 4.0000 |
| Paraxial focus from the last surface, d | 1178.0520 mm |
| Paraxial focus from the last surface, C | 1178.6655 mm |
| Paraxial focus from the last surface, F | 1178.6655 mm |
| Secondary spectrum (d from C and F) | -0.6135 mm, f/1,987 |
| Image from the last surface | 1177.7142 mm |
| RMS spot, d, on the axis | 14.252 um |
| RMS spot, d, 0.5 degrees | 18.950 um |
| Strehl ratio, d, on the axis | 0.1075 |
| RMS wavefront, d, on the axis | 0.4579 waves |
| Chief ray at the image, d, 0.5 degrees | 10.63685 mm |

## What counts as a pass

- The glasses: Zemax's index of each at d, C and F (`surfaces.csv`) within 1e-5 of RayCrafter's.
- Effective focal length within 0.01 %; C and F at one paraxial focus in Zemax: `AXCL 2 3` below 0.001 mm (RayCrafter makes it below 1e-6 of the focal length).
- The secondary spectrum: Zemax's `AXCL 1 2` and the paraxial foci of `by_wavelength.csv` within 1 % (or 0.002 mm) of RayCrafter's.
- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual tolerances of the comparison pages.
