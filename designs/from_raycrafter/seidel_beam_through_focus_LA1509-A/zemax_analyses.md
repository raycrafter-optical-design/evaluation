# Zemax analyses: Seidel terms of a beam through a focus on its way to a singlet

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-25 (10:42): see "Result of the run".

## The design

A Thorlabs LA1509-A (f = 100 mm plano-convex, its convex face to the light) at z = 410 mm, 400 mm behind the source plane, under an 8 mm beam converging at 5 dioptres, at 587.6 nm with 486.1 and 656.3 nm on the axis and a second field at 1 degree at 587.6 nm; the image at the d line's paraxial focus (z = 477.744 mm). The beam comes to a focus 200 mm on and reaches the lens 8 mm wide, diverging at 5 dioptres. Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.vergent_beam_seidel_designs`;
the `.zmx` is RayCrafter's Save ZMX of it (pin 23c2d9b0; dev 9bd968f8 writes the same file): the
stop at the source plane, an 8 mm entrance pupil (`ENPD 8`), the object 200 mm behind the stop, where the beam focuses (`DISZ -200.0` on
surface 0), so that the beam converges on it and opens again before the lens.

The field is 1 degree, not the 10 degrees of the issue's review: at 10 degrees the beam misses the
25.4 mm lens (the chief ray is 70.5 mm off the axis there), and Zemax's other analyses would trace no ray. S1 does not depend on the
field; S2 goes with it, S3 and S4 with its square and S5 with its cube, so the review's numbers at
10 degrees give these (to 4 digits, the review's own).

## What is tested ([raycrafter #539](https://github.com/raycrafter-optical-design/raycrafter/issues/539))

RayCrafter's Seidel coefficients of a beam with vergence launched in front of the first lens. Until
#539 (merged into dev at 9bd968f8) they took the beam as launched, not as it reaches the lens; the
pin of this repository (23c2d9b0) is older than that fix. After the focus the marginal ray reaches the lens below the axis; the entrance pupil is where the chief ray crosses (the source plane), so S2, S5 and CT change sign there, as Zemax's marginal ray starts at +EPD/2 at its stop. The review found W131 from traced fans of the same sign as this S2.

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
| dev 9bd968f8 (the fix), sum | 1.11494e-3 | -1.76592e-3 | 2.81658e-3 | 3.22452e-5 | -4.59358e-3 | -2.49762e-3 | 4.35519e-3 |
| dev, LA1509-A front | 1.09671e-3 | -1.71828e-3 | 2.69215e-3 | 3.22452e-5 | -4.26848e-3 | -2.07495e-3 | 3.25096e-3 |
| dev, LA1509-A back (flat) | 1.82315e-5 | -4.76306e-5 | 1.24437e-4 | 0 | -3.25097e-4 | -4.22663e-4 | 1.10423e-3 |
| the review, at 10 degrees, brought to 1 degree | 1.1149e-3 | -1.7659e-3 | 2.8166e-3 | 3.224e-5 | -4.5936e-3 | | |
| pin 23c2d9b0 (before the fix), sum | 5.55786e-4 | 2.10431e-4 | 1.04156e-4 | 3.22452e-5 | 9.67540e-5 | -2.45725e-3 | -1.44291e-3 |

**Pass:** every sum (S1 to S5, CL, CT) of Zemax's within 1 % (or 1e-6 mm) of the **dev** row, which
the review of #539 also found by hand (Welford's sums, to 1e-14). The comparison takes RayCrafter's
numbers from the pin: until the pin is at dev 9bd968f8 or later its rows give the old numbers and
fail, by a factor 2 in S1 and the signs of S2, S5 and CT. **The old row:** Zemax agrees with RayCrafter before the fix: the fix is wrong,
and #539 is reopened. **Neither:** read the numbers; S1, S3 and S4 matching the dev row with S2, S5 and CT of the other sign would mean the sign rule after a focus is wrong (Zemax's pupil taken on the other side), not the beam at the lens.

## Result of the run (2026-12-25, 10:42, OpticStudio 24.1.3)

No step failed and `run.json` has no warning. **The dev row: pass.** Zemax's sums (mm):

| S1 | S2 | S3 | S4 | S5 | CL | CT |
|---|---|---|---|---|---|---|
| 1.11494e-3 | -1.76592e-3 | 2.81658e-3 | 3.22451e-5 | -4.59358e-3 | -2.498e-3 | 4.355e-3 |

RayCrafter dev 172688ac, run as a probe and not committed, is within 0.0001 % of S1 to S5 and 0.015 % of
CL and CT, which Zemax prints to 1e-6 mm. The pin (23c2d9b0) is older than the fix and fails, by a factor
2 in S1 and the signs of S2, S5 and CT, as predicted. The surface-by-surface row fails with it; with
RayCrafter's dev branch both rows match (checked at 1c3c9c22, not committed).
