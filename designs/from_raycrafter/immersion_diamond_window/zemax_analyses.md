# Zemax analyses: Custom medium and a diamond window

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

A Thorlabs AC254-100-A, a custom medium (n_d 1.45, V_d 60) up to a 3 mm diamond window, then air to the image, under a collimated 8 mm beam at 550 nm. On axis, at the image distance of the export (RayCrafter's best focus).

## What is tested ([raycrafter #202](https://github.com/raycrafter-optical-design/raycrafter/issues/202), [raycrafter #183](https://github.com/raycrafter-optical-design/raycrafter/issues/183))

A custom medium and diamond written as model glasses.

## Expected (RayCrafter)

| Image distance (mm) | RMS spot radius (um) | Strehl | MTF 50 c/mm | MTF 100 c/mm |
|---|---|---|---|---|
| 125.925 | 1.294 | 0.995 | 0.3611 | 0.0000 |

MTF is tangential. Pass: Strehl within 0.01, MTF within 0.02, RMS spot radius within
5 % (0.05 um when it is below 1 um).
(The achromat's back face meets n = 1.45, which weakens it to about f = 152 mm: the MTF ends
near 96 c/mm.)

## Where to read it in the output

- Materials: `as_exported/system.json`, `surfaces`: where the comment is `RayCrafter medium`,
  `material_solve` should be a model glass with `model_nd` and `model_vd` as below. The comments
  should come through as comments.
- RMS spot radius: `as_exported/fields.csv` and `field_+0_deg/spot.txt`. Strehl:
  `field_+0_deg/huygens_psf.txt`. MTF: `field_+0_deg/fft_mtf.txt`.
- Glass indices against wavelength, where asked for: `as_exported/glass_indices.csv`.

The custom medium is on surface 4: n_d 1.45, V_d 60, dPgF 0. Diamond is on surface 5: model glass n_d 2.41749, V_d 55.19, dPgF 0.0216 (fitted to RayCrafter's index, raycrafter #241).

The export says it cannot hold the exact dispersion of a model glass (`export_leaves_out` in
`design.json`): Zemax estimates it from n_d, V_d and dPgF, fitted so that Zemax's index at the design's wavelength is RayCrafter's (to about 1e-8), and which near 550 nm should be well inside the
limits.
