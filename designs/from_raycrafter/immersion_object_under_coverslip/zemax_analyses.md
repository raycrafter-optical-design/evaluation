# Zemax analyses: Object in water under a coverslip

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run 2026-12-22 (the reference); a test run of 2026-12-24 (#288) is kept in `superseded/`.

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

## Test run: Zemax's Huygens integral forced to planar ([evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288))

A diagnostic test, not the reference: it is kept as #288 evidence in `superseded/2026-12-24_huygens_integral_test/Zemax_reference_output/`, and the
reference is the Auto run of 2026-12-22 (`Zemax_reference_output/`, restored on 2026-12-24 by the operator's decision; the
settings have no `huygens_integral`). The test had `sampling.huygens_integral` set to `ForcePlanar` (set through Zemax, read
back, status checked). Prediction (on-axis Huygens Strehl): **0.9589**, against 0.961 under Auto. The difference is small; it
tested whether Auto is spherical here.

**Test run 2026-12-24 19:18 (no failed step, no warning; `system.json` reads the integral back as Planar).** Zemax's on-axis Huygens
Strehl ratio is **0.959**: the **0.9589** predicted for the planar integral (0.961 under Auto), so Auto is spherical here
([evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288)). RayCrafter's 0.9543 is 0.0047 from it. The sign test of #84 agrees: against the planar grid RayCrafter as it is differs by
0.0214 and with the reference sphere reversed by 0.0450 (against the Auto grid: 0.0587 and 0.0024). Not scored: against the Auto reference the
Strehl row stays set aside as a reversed sphere (#84), as before the test.

## Out of focus: the Huygens PSF three ways ([raycrafter #558](https://github.com/raycrafter-optical-design/raycrafter/issues/558))

Added and run on 2026-12-25 (the result is at the end). The step `huygens_defocus` is added to the run above and changes nothing in it:
`uv run make_zemax_reference.py immersion_object_under_coverslip --only huygens_defocus`.

The exit pupil lies 1.4 mm from the image. RayCrafter summed the PSF from that pupil's sphere, which is wrong out of
focus; it now sums from the last lens. Zemax gives its Huygens PSF on the axis at 550 nm (pupil 256 x 256, image
128 x 128, 0.5 µm a pixel) with the image at the exported 97.7145 mm and 1, -1 and 2 mm from there:

- `auto`: the file as exported, the Huygens integral on Auto (spherical here, as the test above showed).
- `planar`: the same with the integral forced to planar, which uses no sphere.
- `stop_on_lens`: Auto, with the stop moved to the front of the AC254-050-A (surface 3) and the object-space NA kept, so
  that the exit pupil is near the lens and Zemax's own sphere is a good one.

Predicted before any run, the largest value of the PSF's grid (a perfect lens has 1), and in brackets its value on the
axis where that is lower:

| Image moved by | `stop_on_lens` | `planar` | `auto` | RayCrafter, pin bf6feb80 |
|---|---|---|---|---|
| 0 mm | 0.960 | 0.960 | 0.964 | 0.9595 |
| +1 mm | 0.257 | 0.243 | 0.011 | 0.2599 |
| -1 mm | 0.082 (0.066) | 0.083 (0.068) | 0.214 | 0.0827 (0.0671) |
| +2 mm | 0.041 | 0.045 | 0.004 (0.002) | 0.0402 |

The first three columns are the review's of 2026-12-25 on the issue, worked out again by a trace and a diffraction sum
of our own. They agree to 0.001. `auto` depends on how Zemax spreads the light over so near a sphere: with
every ray counted the same it would be 0.954, 0.028, 0.197 and 0.009, and Zemax's 0.961 in focus lies between the two.

**Pass:** `uv run python -m evaluation_tools.from_raycrafter.huygens_defocus_check` (any machine) says PASS for
`stop_on_lens` and `planar` at all four distances: within 0.005 of the prediction, and `stop_on_lens` within 0.01 of
RayCrafter. Then #558's fix is confirmed. `auto` decides nothing: it shows what Zemax's own sphere gives there.

**Result (Zemax run of 2026-12-25):** seven of the eight deciding lines pass, one fails.

| Image moved by | `stop_on_lens` | `planar` | `auto` | RayCrafter, pin bf6feb80 |
|---|---|---|---|---|
| 0 mm | 0.9592 | 0.9592 | 0.9611 | 0.9595 |
| +1 mm | 0.2524 | 0.2524 (Fail: 0.243 predicted) | 0.1035 | 0.2599 |
| -1 mm | 0.0833 | 0.0833 | 0.0527 | 0.0827 |
| +2 mm | 0.0440 | 0.0440 | 0.0087 | 0.0402 |

Zemax gives the same number for `stop_on_lens` and `planar`, so at +1 mm our prediction of `planar` was 0.0094 off, over
the limit of 0.005, which stays as it was. RayCrafter is within 0.0075 of Zemax at all four distances (limit 0.01).
`auto` is far from both out of focus, and from our prediction of it.

**`stop_on_lens` and `planar` are not two independent confirmations.** Their peaks agree to 1e-11 at 0, +1 and +2 mm, and
their whole grids to 2e-5 at all four distances, where our own sums over a sphere and over a plane differ by 0.014 at
+1 mm. So Zemax's Auto almost certainly summed over a plane with the stop on the lens too, and no Zemax sum over a sphere
far from the image has been seen here. The run is four values from one method. They still tell RayCrafter's old sum from
the new one: at +1 mm it gave 0.011 before #558 and gives 0.2599 now, against Zemax's 0.2524.
