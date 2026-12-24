# Zemax analyses: Object in water under a coverslip

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

An object point in water (object-space NA 0.03 = n sin theta) under a 0.17 mm N-BK7 coverslip, imaged by a Thorlabs AC254-050-A at 550 nm. On axis, at the image distance of the export (RayCrafter's best focus).

## What is tested ([raycrafter #202](https://github.com/raycrafter-optical-design/raycrafter/issues/202))

An object in a medium: Zemax's surface 0 glass, and what Zemax takes object-space NA to be there.

## Expected (RayCrafter)

| Image distance (mm) | RMS spot radius (um) | Strehl | MTF 50 c/mm | MTF 100 c/mm |
|---|---|---|---|---|
| 97.715 | 3.522 | 0.9594 | 0.3684 | 0.0005 |

MTF is tangential. Pass: Strehl within 0.01, MTF within 0.02, RMS spot radius within
5 % (0.05 um when it is below 1 um).

## Where to read it in the output

- Materials: `as_exported/system.json`, `surfaces`: where the comment is `RayCrafter medium`,
  `material_solve` should be a model glass with `model_nd` and `model_vd` as below. The comments
  should come through as comments.
- RMS spot radius: `as_exported/fields.csv` and `field_+0_mm/spot.txt`. Strehl:
  `field_+0_mm/huygens_psf.txt`. MTF: `field_+0_mm/fft_mtf.txt`.
- Glass indices against wavelength, where asked for: `as_exported/glass_indices.csv`.

Water is on surface 0: model glass n_d 1.33340, V_d 55.85, dPgF -0.0399 (fitted to RayCrafter's index, raycrafter #241).

The export says it cannot hold the exact dispersion of a model glass (`export_leaves_out` in
`design.json`): Zemax estimates it from n_d, V_d and dPgF, fitted so that Zemax's index at the design's wavelength is RayCrafter's (to about 1e-8), and which near 550 nm should be well inside the
limits.

## FFT PSF and its Strehl ratio ([evaluation #84](https://github.com/raycrafter-optical-design/evaluation/issues/84))

Zemax's FFT PSF (built from the wavefront map, 256 x 256 pupil and image) is now also saved at each
beam, `field_*/fft_psf.txt`, beside the Huygens PSF, with its Strehl ratio in the text.
As fold_one_up: Zemax has the exit pupil at a positive position.
**Pass:** the run has `fft_psf.txt` (and `_grid.csv`) at every field, with a Strehl ratio. Nothing
is compared by pass or fail: the question is whether Zemax's FFT Strehl agrees with RayCrafter's (and
with the Strehl of Zemax's own wavefront map) where Zemax's Huygens PSF does not.

## Zemax's Huygens integral forced to planar ([evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288))

`sampling.huygens_integral` is `ForcePlanar` (set through Zemax, read back, status checked). Prediction (on-axis
Huygens Strehl): **0.9589**, against 0.961 under Auto. The difference is small; it tests whether Auto is spherical here.

**Not yet run with these settings.**
