# Zemax analyses: Seidel terms of a converging beam launched 100 mm in front of a singlet

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-25 (10:42): see "Result of the run".

## The design

A Thorlabs LA1509-A (f = 100 mm plano-convex, its convex face to the light) at z = 110 mm, 100 mm behind the source plane, under an 8 mm beam converging at 2 dioptres, at 587.6 nm with 486.1 and 656.3 nm on the axis and a second field at 1 degree at 587.6 nm; the image at the d line's paraxial focus (z = 194.328 mm). The beam reaches the lens 6.4 mm wide, converging at 2.5 dioptres. Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.vergent_beam_seidel_designs`;
the `.zmx` is RayCrafter's Save ZMX of it (pin 23c2d9b0; dev 9bd968f8 writes the same file): the
stop at the source plane, an 8 mm entrance pupil (`ENPD 8`), the object 500 mm behind the stop, where the beam would focus (`DISZ -500.0` on
surface 0), so that the beam converges on it.

The field is 1 degree, not the 10 degrees of the issue's review: at 10 degrees the beam misses the
25.4 mm lens (the chief ray is 17.6 mm off the axis there), and Zemax's other analyses would trace no ray. S1 does not depend on the
field; S2 goes with it, S3 and S4 with its square and S5 with its cube, so the review's numbers at
10 degrees give these (to 4 digits, the review's own).

## What is tested ([raycrafter #539](https://github.com/raycrafter-optical-design/raycrafter/issues/539))

RayCrafter's Seidel coefficients of a beam with vergence launched in front of the first lens. Until
#539 (merged into dev at 9bd968f8) they took the beam as launched, not as it reaches the lens; the
pin of this repository (23c2d9b0) is older than that fix. The issue's own bench: S1 was 4.96e-4 mm, as with the source plane at the lens; taken at the lens it is 2.02e-4 mm.

## What is read

`Zemax_reference_output/as_exported/seidel.txt` (the `seidel` scan every run writes), read by
`from_raycrafter/seidel_ideal_comparison.py` (`"compare_seidel_ideal"` in `design.json`): S1 to S5 from
the waves table, CL and CT from the mm table, each term of each surface and each sum within 1 % or 1e-6
mm of RayCrafter's. Zemax's table also has a row for the flat stop at the source plane, zero in every
term, which is left out of the pairing as RayCrafter lists no row for it ([evaluation
#320](https://github.com/raycrafter-optical-design/evaluation/issues/320)). Zemax's colour terms are
between its shortest and longest wavelengths, F and C, as RayCrafter's. The rest of the standard set
(spot, fans, wavefront) is the usual comparison; the MTF and Huygens PSF are skipped, as they decide
nothing here.

## Expected (mm, 587.6 nm; CL and CT from 486.1 to 656.3 nm)

| | S1 | S2 | S3 | S4 | S5 | CL | CT |
|---|---|---|---|---|---|---|---|
| dev 9bd968f8 (the fix), sum | 2.01656e-4 | 8.40343e-5 | 7.95609e-5 | 3.22452e-5 | 1.06059e-4 | -1.58151e-3 | -8.73671e-4 |
| dev, LA1509-A front | 8.84165e-5 | 8.38718e-5 | 7.95606e-5 | 3.22452e-5 | 1.06059e-4 | -9.20011e-4 | -8.72721e-4 |
| dev, LA1509-A back (flat) | 1.13240e-4 | 1.62508e-7 | 2.33e-10 | 0 | 3.3e-13 | -6.61502e-4 | -9.49306e-7 |
| the review, at 10 degrees, brought to 1 degree | 2.0166e-4 | 8.403e-5 | 7.956e-5 | 3.224e-5 | 1.0606e-4 | | |
| pin 23c2d9b0 (before the fix), sum | 4.95732e-4 | 1.54268e-4 | 9.46082e-5 | 3.22452e-5 | 7.79184e-5 | -2.47358e-3 | -9.10075e-4 |

**Pass:** every sum (S1 to S5, CL, CT) of Zemax's within 1 % (or 1e-6 mm) of the **dev** row, which
the review of #539 also found by hand (Welford's sums, to 1e-14). The comparison takes RayCrafter's
numbers from the pin: until the pin is at dev 9bd968f8 or later its rows give the old numbers and
fail, by a factor 2.5 in S1. **The old row:** Zemax agrees with RayCrafter before the fix: the fix is wrong,
and #539 is reopened. **Neither:** read the numbers; a sum near the dev row with only CL or CT off would point at the colour terms alone.

## Result of the run (2026-12-25, 10:42, OpticStudio 24.1.3)

No step failed and `run.json` has no warning. **The dev row: pass.** Zemax's sums (mm):

| S1 | S2 | S3 | S4 | S5 | CL | CT |
|---|---|---|---|---|---|---|
| 2.01655e-4 | 8.40339e-5 | 7.95610e-5 | 3.22451e-5 | 1.06058e-4 | -1.582e-3 | -8.74e-4 |

RayCrafter dev 172688ac, run as a probe and not committed, is within 0.0006 % of S1 to S5 and 0.038 % of
CL and CT, which Zemax prints to 1e-6 mm. The pin (23c2d9b0) is older than the fix and fails, by a factor
2.5 in S1, as predicted. The surface-by-surface row fails with it; with RayCrafter's dev branch both rows
match (checked at 1c3c9c22, not committed).
