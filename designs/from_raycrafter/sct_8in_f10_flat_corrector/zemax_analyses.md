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

### Zemax's settings for the re-run ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256))

Zemax's first Geometric MTF (Rob's run eb40f33ac, 2026-12-23: 128 x 128 rays, to the design's `mtf_max_per_mm`, 170 cycles/mm, which Zemax sampled every 2 cycles/mm, 85 frequencies) differed from RayCrafter's by more than 0.03 (0.53 at both fields, as scored), the worst at Zemax's first or second frequency. The geometric MTF of a spot many waves wide falls to near 0 far below the diffraction cutoff, so Zemax had few samples where the curve falls. RayCrafter's curve does not move with its own ray grid (#256), so Zemax is asked again, with finer settings, before the row is scored (`sampling.geometric_mtf`):

- `max_per_mm` 15 cycles/mm: about 8 / (RMS spot radius) at the worst field, 0 degrees, where Zemax's own RMS spot radius (centroid) is 536.2 µm (8 / 0.5362 mm = 14.9 cycles/mm). By then the curve has fallen to near 0. RayCrafter's own geometric MTF goes to at most 8 / (its RMS spot radius) too.
- `sample_size` `S_1024x1024`: 1024 x 1024 rays across the pupil, 64 times as many as before.
- `multiply_by_diffraction_limit` on, as before and as RayCrafter's is.

No ZOS-API setting for the frequency step is known here (the script sets none): Zemax chooses it. In every Geometric MTF it has made here (12 designs), the step is the smallest 1, 2 or 5 times a power of ten that is at least a hundredth of the maximum frequency. So 15 cycles/mm should give a step of 0.2 cycles/mm and 75 frequencies (before: 2 and 85). It did.

**Expected:** if Zemax's coarse sampling caused the Fails, its new curve comes within 0.03 of RayCrafter's at every field, as the pass rule above asks. If it is still more than 0.03 away, the cause is not the sampling, and #256 stays open. The settings changed, so `--pending` runs the whole design again; nothing else was changed, so the other analyses should repeat. The result is below.

## Result: Zemax's re-run of 2026-12-23 (b4adadd7b), RayCrafter dev 54b0ced7

**The pass holds at both fields.** At Zemax's frequencies (every 0.2 cycles/mm to 15; RayCrafter's curve ends at 5.7, so 28 are compared), RayCrafter's geometric MTF is within 0.0062 and 0.0056 of Zemax's at 0 and 0.25 degrees. The row "Geometric MTF, every field" is Partial against the MTF's 0.005 match limit. Scored at Zemax's own frequencies (its `geometric_mtf.txt`), as far as RayCrafter's curve goes, as the pass rule says; before, the row used Zemax's plot series between them. Zemax's first run (eb40f33ac: every 2 cycles/mm to 170, 128 x 128 rays) had no point below 2 cycles/mm, where RayCrafter's curve already falls to 0.30, and was 0.064 and 0.065 away at its own frequencies (scored 0.5340), so that Fail was Zemax's coarse sampling ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)). **Worked out at Zemax's frequencies** ([evaluation #253](https://github.com/raycrafter-optical-design/evaluation/issues/253)): RayCrafter's transfer at each of them, no longer read by straight lines between its own points, is within 0.0072 and 0.0058 of Zemax's (on the axis at 1.2 cycles/mm, near a null: 0.0079 against 0.0007, where Zemax's own rays give about 0.009), so what is left is Zemax's ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)).
