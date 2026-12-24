# Zemax analyses: SCT, 8 inch f/3.83, schmidt asphere corrector, flat, slower primary secondary

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which
writes `Zemax_reference_output/`. Rebuilt by
`python -m evaluation_tools.from_raycrafter.sct_designs`.

## The design

RayCrafter's SCT instrument (`add_instrument("sct", secondary='flat_slower_primary')`), traced unfolded: a corrector of N-BK7, 203.2 mm across and 4.064 mm thick (front radius 258620.6 mm, back an even asphere with A4 1.284819e-10, A6 -4.935203e-18, A8 -1.263701e-23), the aperture stop; the secondary's shadow, a disc 133.6 mm across with no vanes; a spherical primary of radius 1557.089 mm, 318.731 mm behind the corrector's front; a secondary flat, at normal incidence, 313.667 mm in front of the primary. Collimated beams 203.2 mm across at 0 and 0.25 degrees, at d (587.5618 nm, Zemax's wavelength 1), F (486.1327 nm, 2) and C (656.2725 nm, 3). The image is at the d line's best focus, 150.000 mm behind the primary.

## What is tested ([raycrafter #421](https://github.com/raycrafter-optical-design/raycrafter/issues/421))

A flat secondary done properly: an f/3.8 primary in the same tube, its focus 150 mm behind the primary, with a secondary of about 60 % of the aperture. RayCrafter designs the corrector and mirrors with its own meridional trace (`raycrafter.core.sct_design`); Optiland and Zemax trace the result. The standard set is run, with the Diffraction Encircled Energy, and the `chromatic` step.

## Expected (RayCrafter, at the pin of this commit)

| Number | RayCrafter |
|---|---|
| Effective focal length, d | 777.8278 mm |
| Working f-number | 3.8279 |
| Paraxial focus from the secondary, d | 777.3346 mm |
| Paraxial focus from the secondary, C | 777.3404 mm |
| Paraxial focus from the secondary, F | 777.3215 mm |
| Image from the secondary | 463.6667 mm |
| Image from the primary | 150.000 mm behind the primary |
| Secondary (and shadow) diameter | 133.6 mm (65.7 % of D) |
| RMS spot, d, on the axis | 0.030 um |
| RMS spot, d, 0.25 degrees | 9.421 um |
| Strehl ratio, d, on the axis | 1.0000 |
| RMS wavefront, d, on the axis | 0.0003 waves |
| Chief ray at the image, d, 0.25 degrees | 3.39391 mm |
| Seidel S_I, sum of all surfaces | 0.000058 |
| Seidel S_II, the two mirrors | -0.003009 |

## What counts as a pass

- Effective focal length within 0.01 %; the paraxial foci of `by_wavelength.csv` within 0.002 mm of RayCrafter's (in Zemax the image distance is measured from the secondary, back along the folded path).
- The image where RayCrafter puts it: Zemax's best focus of the d line within 0.02 mm (with a flat plate, within 0.5 mm: the best focus of a large spot is shallow).
- The central obstruction: Zemax's spot and PSF lose the same share of the light (the obstruction's surface in the export is a circular obscuration).
- Seidel sums (`zemax_seidel`, where run) within 2 % of RayCrafter's.
- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual tolerances of the comparison pages.

## Settings asked for in the investigate round ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265))

Zemax's Huygens MTF is asked for on a 512 x 512 pupil and a 512 x 512 image of 1.1 um pixels (a 563 um window, 14 times the largest spot's diameter; Nyquist 455 cycles/mm, above the design's `mtf_max_per_mm`). (`mtf_max_per_mm` 445; [evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265).) The FFT MTF stays as it was, so the two can be compared: Zemax's frequency axis is short by 0.435 % on axis.

Prediction (evaluation #265): each field's Huygens MTF is within about 0.003 of RayCrafter's MTF at 385 rays across the pupil (the Newtonian's axis with its vanes included; at 129 rays the coma fields can be up to about 0.005 further off). If a Huygens MTF is more than 0.005 from RayCrafter on axis, the causes found do not account for that design: reopen it.

**Run 2026-12-24 17:59 (no failed step).** Zemax's Huygens MTF is 0.0039 from RayCrafter on axis and at 0.25 degrees (its FFT MTF: 0.0057 and 0.0022).
Predicted: within about 0.003 (385 rays; a little more at 129). Both MTF rows are now Match (they were Partial at 0.0057, against the FFT MTF). The Huygens cutoff,
442.78 cycles/mm, is 0.16 % above RayCrafter's; the FFT MTF's, 440.14, is 0.4 % below ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265)).
