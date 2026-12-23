# Zemax analyses: SCT, 8 inch f/10, flat plate corrector, convex secondary

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which
writes `Zemax_reference_output/`. Rebuilt by
`python -m evaluation_tools.from_raycrafter.sct_designs`.

## The design

RayCrafter's SCT instrument (`add_instrument("sct", corrector='flat')`), traced unfolded: a corrector of N-BK7, 203.2 mm across and 4.064 mm thick (flat both sides), the aperture stop; the secondary's shadow, a disc 48.8 mm across with no vanes; a spherical primary of radius 812.800 mm, 318.731 mm behind the corrector's front; a secondary convex, radius -231.833 mm, 313.667 mm in front of the primary. Collimated beams 203.2 mm across at 0 and 0.25 degrees, at d (587.5618 nm, Zemax's wavelength 1), F (486.1327 nm, 2) and C (656.2725 nm, 3). The image is at the d line's best focus, 112.638 mm behind the primary.

## What is tested ([raycrafter #421](https://github.com/raycrafter-optical-design/raycrafter/issues/421))

The same mirrors behind a flat plate: the spheres' spherical aberration, uncorrected (an RMS spot of about 0.5 mm at the best focus). RayCrafter designs the corrector and mirrors with its own meridional trace (`raycrafter.core.sct_design`); Optiland and Zemax trace the result. The standard set is run, with the Diffraction Encircled Energy, and the `chromatic` step.

## Expected (RayCrafter, at the pin of this commit)

| Number | RayCrafter |
|---|---|
| Effective focal length, d | 2032.0000 mm |
| Working f-number | 10.0000 |
| Paraxial focus from the secondary, d | 463.6667 mm |
| Paraxial focus from the secondary, C | 463.6667 mm |
| Paraxial focus from the secondary, F | 463.6667 mm |
| Image from the secondary | 426.3043 mm |
| Image from the primary | 112.638 mm behind the primary |
| Secondary (and shadow) diameter | 48.8 mm (24.0 % of D) |
| RMS spot, d, on the axis | 474.406 um |
| RMS spot, d, 0.25 degrees | 474.988 um |
| Strehl ratio, d, on the axis | none (RayCrafter gives none: the wavefront is too far from a sphere) |
| RMS wavefront, d, on the axis | 6.4815 waves |
| Chief ray at the image, d, 0.25 degrees | 8.28827 mm |
| Seidel S_I, sum of all surfaces | 0.292550 |
| Seidel S_II, the two mirrors | -0.002726 |

## What counts as a pass

- Effective focal length within 0.01 %; the paraxial foci of `by_wavelength.csv` within 0.002 mm of RayCrafter's (in Zemax the image distance is measured from the secondary, back along the folded path).
- The image where RayCrafter puts it: Zemax's best focus of the d line within 0.02 mm (with a flat plate, within 0.5 mm: the best focus of a large spot is shallow).
- The central obstruction: Zemax's spot and PSF lose the same share of the light (the obstruction's surface in the export is a circular obscuration).
- Seidel sums (`zemax_seidel`, where run) within 2 % of RayCrafter's.
- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual tolerances of the comparison pages.

## Geometric MTF ([raycrafter #551](https://github.com/raycrafter-optical-design/raycrafter/issues/551); evaluation #225, WP8)

At 0 and 0.25 degrees the aberrations are too large for a diffraction MTF, so RayCrafter (since raycrafter #551) gives its geometric MTF there: from where the rays land, times the diffraction limit. It is compared only with Zemax's Geometric MTF, asked for here (`sampling.geometric_mtf`: a 128 x 128 pupil of rays, "Multiply by diffraction limit" on, to the design's `mtf_max_per_mm`).

**Pass:** RayCrafter's geometric MTF within 0.03 of Zemax's at every one of its frequencies up to Zemax's last, both azimuths, at those fields.

## Result: Zemax run of 2026-12-23 (eb40f33ac), RayCrafter dev 54b0ced7

**The pass fails at both fields.** Zemax has no point below 2 cycles/mm, but RayCrafter's curve already falls to 0.30 at 0.7 cycles/mm (the spot is 1.8 mm wide). At 2 cycles/mm, RayCrafter gives 0.142 and Zemax 0.206, where Zemax's FFT MTF gives 0.093. At 4 cycles/mm they agree (0.063 and 0.064 in size). Scored against Zemax's plotted curve, which is drawn straight from 1 to 0.206: 0.5340 and 0.5296. The row Fails. Cause not located ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)): Zemax computes its Geometric MTF at only 80 to 100 round steps up to `mtf_max_per_mm`, and where it differs, Zemax's own FFT MTF is mostly nearer RayCrafter's. RayCrafter's curve does not change with a finer pupil grid (129 to 513 rays across).
