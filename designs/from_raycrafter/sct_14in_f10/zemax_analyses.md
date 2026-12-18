# Zemax analyses: SCT, 14 inch f/10, schmidt asphere corrector, convex secondary

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which
writes `Zemax_reference_output/`. Rebuilt by
`python -m evaluation_tools.from_raycrafter.sct_designs`.

## The design

RayCrafter's SCT instrument (`add_instrument("sct", aperture_in=14.0)`), traced unfolded: a corrector of N-BK7, 355.6 mm across and 7.112 mm thick (front radius 91004.5 mm, back an even asphere with A4 1.294390e-10, A6 2.267885e-17, A8 -1.779560e-23), the aperture stop; the secondary's shadow, a disc 75.2 mm across with no vanes; a spherical primary of radius 1422.400 mm, 573.469 mm behind the corrector's front; a secondary convex, radius -357.361 mm, 565.357 mm in front of the primary. Collimated beams 355.6 mm across at 0 and 0.25 degrees, at d (587.5618 nm, Zemax's wavelength 1), F (486.1327 nm, 2) and C (656.2725 nm, 3). The image is at the d line's best focus, 150.000 mm behind the primary.

## What is tested ([raycrafter #421](https://github.com/raycrafter-optical-design/raycrafter/issues/421))

A 14 inch f/10: the corrector's higher-order residuals grow with the aperture. RayCrafter designs the corrector and mirrors with its own meridional trace (`raycrafter.core.sct_design`); Optiland and Zemax trace the result. The standard set is run, with the Diffraction Encircled Energy, and the `chromatic` step.

## Expected (RayCrafter, at the pin of this commit)

| Number | RayCrafter |
|---|---|
| Effective focal length, d | 3555.9998 mm |
| Working f-number | 10.0000 |
| Paraxial focus from the secondary, d | 715.4329 mm |
| Paraxial focus from the secondary, C | 715.7773 mm |
| Paraxial focus from the secondary, F | 714.6587 mm |
| Image from the secondary | 715.3570 mm |
| Image from the primary | 150.000 mm behind the primary |
| Secondary (and shadow) diameter | 75.2 mm (21.1 % of D) |
| RMS spot, d, on the axis | 0.940 um |
| RMS spot, d, 0.25 degrees | 41.198 um |
| Strehl ratio, d, on the axis | 0.9940 |
| RMS wavefront, d, on the axis | 0.0123 waves |
| Chief ray at the image, d, 0.25 degrees | 15.51633 mm |
| Seidel S_I, sum of all surfaces | 0.000617 |
| Seidel S_II, the two mirrors | -0.004605 |

## What counts as a pass

- Effective focal length within 0.01 %; the paraxial foci of `by_wavelength.csv` within 0.002 mm of RayCrafter's (in Zemax the image distance is measured from the secondary, back along the folded path).
- The image where RayCrafter puts it: Zemax's best focus of the d line within 0.02 mm (with a flat plate, within 0.5 mm: the best focus of a large spot is shallow).
- The central obstruction: Zemax's spot and PSF lose the same share of the light (the obstruction's surface in the export is a circular obscuration).
- Seidel sums (`zemax_seidel`, where run) within 2 % of RayCrafter's.
- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual tolerances of the comparison pages.
