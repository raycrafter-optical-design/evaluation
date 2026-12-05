# Zemax analyses: Ideal lens focusing into water

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

An ideal (paraxial) lens of f = 50 mm with water behind it, under a collimated 10 mm beam at 550 nm. On axis, at the image distance of the export (RayCrafter's best focus).

## What is tested ([raycrafter #202](https://github.com/raycrafter-optical-design/raycrafter/issues/202))

RayCrafter, like Optiland, takes the focal length of an ideal lens as its power in air, so it
focuses n f = 66.73 mm behind the lens in water. Does Zemax's paraxial surface do the same?

## Expected (RayCrafter)

| Image distance (mm) | RMS spot radius (um) | Strehl | MTF 50 c/mm | MTF 100 c/mm |
|---|---|---|---|---|
| 66.734 | 0.000 | 1.0000 | 0.8246 | 0.6526 |

MTF is tangential. Pass: Strehl within 0.01, MTF within 0.02, RMS spot radius within
5 % (0.05 um when it is below 1 um).
Quick Focus should leave the thickness of surface 2 within 0.05 mm of 66.73 mm; about 50 mm
would mean that Zemax takes f as the distance to the focus in the medium.

## Where to read it in the output

- Materials: `as_exported/system.json`, `surfaces`: where the comment is `RayCrafter medium`,
  `material_solve` should be a model glass with `model_nd` and `model_vd` as below. The comments
  should come through as comments.
- RMS spot radius: `as_exported/fields.csv` and `field_+0_deg/spot.txt`. Strehl:
  `field_+0_deg/huygens_psf.txt`. MTF: `field_+0_deg/fft_mtf.txt`.
- Glass indices against wavelength, where asked for: `as_exported/glass_indices.csv`.

Water is on surface 2: model glass n_d 1.33340, V_d 55.85, dPgF -0.0399 (fitted to RayCrafter's index, raycrafter #241). Quick Focus: `as_exported_quick_focus/quick_focus.json`.

The export says it cannot hold the exact dispersion of a model glass (`export_leaves_out` in
`design.json`): Zemax estimates it from n_d, V_d and dPgF, fitted so that Zemax's index at the design's wavelength is RayCrafter's (to about 1e-8), and which near 550 nm should be well inside the
limits.
