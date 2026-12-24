# Zemax analyses: SCT, 8 inch f/2, schmidt asphere corrector, flat, same primary secondary

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which
writes `Zemax_reference_output/`. Rebuilt by
`python -m evaluation_tools.from_raycrafter.sct_designs`.

## The design

RayCrafter's SCT instrument (`add_instrument("sct", secondary='flat_same_primary')`), traced unfolded: a corrector of N-BK7, 203.2 mm across and 4.064 mm thick (front radius 39769.6 mm, back an even asphere with A4 9.042053e-10, A6 3.920159e-16, A8 -1.029218e-21), the aperture stop; the secondary's shadow, a disc 64.0 mm across with no vanes; a spherical primary of radius 812.800 mm, 318.731 mm behind the corrector's front; a secondary flat, at normal incidence, 313.667 mm in front of the primary. Collimated beams 203.2 mm across at 0 and 0.25 degrees, at d (587.5618 nm, Zemax's wavelength 1), F (486.1327 nm, 2) and C (656.2725 nm, 3). The image is at the d line's best focus, 223.079 mm in front of the primary, inside the tube.

## What is tested ([raycrafter #421](https://github.com/raycrafter-optical-design/raycrafter/issues/421))

A flat secondary at normal incidence (a flat mirror RayCrafter has allowed since #421) on the same f/2 primary and tube: the focus about 220 mm in front of the primary, inside the tube, and the focal length the primary's. RayCrafter designs the corrector and mirrors with its own meridional trace (`raycrafter.core.sct_design`); Optiland and Zemax trace the result. The standard set is run, with the Diffraction Encircled Energy, and the `chromatic` step.

## Expected (RayCrafter, at the pin of this commit)

| Number | RayCrafter |
|---|---|
| Effective focal length, d | 405.9302 mm |
| Working f-number | 1.9977 |
| Paraxial focus from the secondary, d | 404.2562 mm |
| Paraxial focus from the secondary, C | 404.2665 mm |
| Paraxial focus from the secondary, F | 404.2331 mm |
| Image from the secondary | 90.5874 mm |
| Image from the primary | 223.079 mm in front of the primary, inside the tube |
| Secondary (and shadow) diameter | 64.0 mm (31.5 % of D) |
| RMS spot, d, on the axis | 0.141 um |
| RMS spot, d, 0.25 degrees | 14.081 um |
| Strehl ratio, d, on the axis | 0.9977 |
| RMS wavefront, d, on the axis | 0.0075 waves |
| Chief ray at the image, d, 0.25 degrees | 1.77120 mm |
| Seidel S_I, sum of all surfaces | 0.000409 |
| Seidel S_II, the two mirrors | -0.008429 |

## What counts as a pass

- Effective focal length within 0.01 %; the paraxial foci of `by_wavelength.csv` within 0.002 mm of RayCrafter's (in Zemax the image distance is measured from the secondary, back along the folded path).
- The image where RayCrafter puts it: Zemax's best focus of the d line within 0.02 mm (with a flat plate, within 0.5 mm: the best focus of a large spot is shallow).
- The central obstruction: Zemax's spot and PSF lose the same share of the light (the obstruction's surface in the export is a circular obscuration).
- Seidel sums (`zemax_seidel`, where run) within 2 % of RayCrafter's.
- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual tolerances of the comparison pages.

## Settings asked for in the investigate round ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265))

Zemax's Huygens MTF is asked for on a 512 x 512 pupil and a 512 x 512 image of 0.58 um pixels (a 297 um window, 4.3 times the largest spot's diameter; Nyquist 862 cycles/mm, above the design's `mtf_max_per_mm`). (`mtf_max_per_mm` 852; [evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265).) The FFT MTF stays as it was, so the two can be compared: Zemax's frequency axis is short by 0.435 % on axis.

Prediction (evaluation #265): each field's Huygens MTF is within about 0.003 of RayCrafter's MTF at 385 rays across the pupil (the Newtonian's axis with its vanes included; at 129 rays the coma fields can be up to about 0.005 further off). If a Huygens MTF is more than 0.005 from RayCrafter on axis, the causes found do not account for that design: reopen it.

**Run 2026-12-24 17:59 (no failed step).** Zemax's Huygens MTF is 0.0025 from RayCrafter on axis and 0.0026 at 0.25 degrees (its FFT MTF: 0.0044 and 0.0056).
Predicted: within about 0.003, as found. Both MTF rows are now Match (they were Partial at 0.0056, against the FFT MTF). The Huygens cutoff, 842.49 cycles/mm, is 0.11 % above RayCrafter's;
the FFT MTF's, 837.56, is 0.5 % below ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265)).
