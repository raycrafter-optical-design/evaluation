# Zemax analyses: SCT, 8 inch f/10, schmidt asphere corrector, convex secondary

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which
writes `Zemax_reference_output/`. Rebuilt by
`python -m evaluation_tools.from_raycrafter.sct_designs`.

## The design

RayCrafter's SCT instrument (`add_instrument("sct")`), traced unfolded: a corrector of N-BK7, 203.2 mm across and 4.064 mm thick (front radius 54084.9 mm, back an even asphere with A4 6.664847e-10, A6 3.426383e-16, A8 -8.276444e-22), the aperture stop; the secondary's shadow, a disc 49.8 mm across with no vanes; a spherical primary of radius 812.800 mm, 317.476 mm behind the corrector's front; a secondary convex, radius -230.978 mm, 312.412 mm in front of the primary. Collimated beams 203.2 mm across at 0 and 0.25 degrees, at d (587.5618 nm, Zemax's wavelength 1), F (486.1327 nm, 2) and C (656.2725 nm, 3). The image is at the d line's best focus, 150.000 mm behind the primary.

## What is tested ([raycrafter #421](https://github.com/raycrafter-optical-design/raycrafter/issues/421))

The default telescope, the issue's example: an 8 inch f/10 with an f/2 primary. RayCrafter designs the corrector and mirrors with its own meridional trace (`raycrafter.core.sct_design`); Optiland and Zemax trace the result. The standard set is run, with the Diffraction Encircled Energy, and the `chromatic` step.

## Expected (RayCrafter, at the pin of this commit)

| Number | RayCrafter |
|---|---|
| Effective focal length, d | 2032.0000 mm |
| Working f-number | 10.0000 |
| Paraxial focus from the secondary, d | 462.4537 mm |
| Paraxial focus from the secondary, C | 462.6430 mm |
| Paraxial focus from the secondary, F | 462.0283 mm |
| Image from the secondary | 462.4121 mm |
| Image from the primary | 150.000 mm behind the primary |
| Secondary (and shadow) diameter | 49.8 mm (24.5 % of D) |
| RMS spot, d, on the axis | 0.517 um |
| RMS spot, d, 0.25 degrees | 24.043 um |
| Strehl ratio, d, on the axis | 0.9984 |
| RMS wavefront, d, on the axis | 0.0063 waves |
| Chief ray at the image, d, 0.25 degrees | 8.86638 mm |
| Seidel S_I, sum of all surfaces | 0.000336 |
| Seidel S_II, the two mirrors | -0.002720 |

## What counts as a pass

- Effective focal length within 0.01 %; the paraxial foci of `by_wavelength.csv` within 0.002 mm of RayCrafter's (in Zemax the image distance is measured from the secondary, back along the folded path).
- The image where RayCrafter puts it: Zemax's best focus of the d line within 0.02 mm (with a flat plate, within 0.5 mm: the best focus of a large spot is shallow).
- The central obstruction: Zemax's spot and PSF lose the same share of the light (the obstruction's surface in the export is a circular obscuration).
- Seidel sums (`zemax_seidel`, where run) within 2 % of RayCrafter's.
- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual tolerances of the comparison pages.

## Zemax's optimiser from RayCrafter's design (`optimise`)

Zemax's local optimiser (damped least squares) from the file as exported, varying what RayCrafter's design varies: the corrector's front radius, its asphere's r^4, r^6 and r^8 terms, the secondary's radius and the image distance; the primary (its focal ratio an input), the spacing, thicknesses and glass kept; EFFL held; the wizard's RMS spot (and, separately, RMS wavefront) about the centroid over both fields and all three lines. RayCrafter's own merit is the on-axis rays at d, C and F (C and F at half weight), so this is not pass or fail: it says how much room Zemax finds. Read `optimise/<criterion>/before.json` and `after.json`: the coma at 0.25 degrees is the classic SCT's and no variable here removes it, so look at the on-axis spot and wavefront. If either improves by more than about 10 %, RayCrafter's corrector is short of a local optimum and worth a look (the asphere terms before and after show where).
