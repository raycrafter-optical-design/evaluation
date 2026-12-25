# Zemax analyses: an ideal lens as the stop, then a singlet

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it); this design is picked up
by `--pending`. Nothing is set by hand in OpticStudio, and the script needed no new step: every run already
saves the Seidel Coefficients window's text (`as_exported/seidel.txt`, the `seidel` scan), and
`from_zemax/zemax_seidel.py` reads it (S1 to S5 from its waves table, CL and CT from its mm table; the new
reading of CL and CT is written against the text of the earlier runs, not yet against one with a Paraxial surface).

## The design

An ideal (paraxial) lens of f = -200 mm is the stop, under an 8 mm collimated beam of 587.6 nm light, fields 0 and 3
degrees; a Thorlabs LA1509-A (convex face to the beam) sits 40 mm behind it, and the image plane is at the paraxial
focus (z = 221.688 mm). The export writes a `PARAXIAL` surface 1 with the stop on it. Rebuilt by
`uv run python -m evaluation_tools.from_raycrafter.seidel_ideal_designs`.

## What is tested ([raycrafter #232](https://github.com/raycrafter-optical-design/raycrafter/issues/232), part 3)

The stop shift through a Paraxial surface: the chief ray reaches the singlet off axis through the ideal lens, so coma, astigmatism and distortion appear from 0, and Zemax must carry the stop through its Paraxial surface the same way.

Compared by `from_raycrafter/seidel_ideal_comparison.py` (`"compare_seidel_ideal"` in `design.json`; rows in
`pages/seidel_ideal_section.py`): per surface and summed S1 to S5, CL and CT, Zemax's rows paired in order with
RayCrafter's (one Zemax surface for each RayCrafter row, then the image).

## Expected (RayCrafter, branch `seidel-ideal-232` of raycrafter, not yet on dev; mm)

| Surface | S1 | S2 | S3 | S4 | S5 |
|---|---|---|---|---|---|
| Paraxial f = -200 mm (Zemax STO) | 0 | 0 | 0 | 0 | 0 |
| LA1509-A front (Zemax 2) | 1.982477e-3 | 1.630756e-3 | 1.341436e-3 | 2.906787e-4 | 1.342553e-3 |
| LA1509-A back (Zemax 3) | 5.97449e-5 | -6.657116e-5 | 7.417737e-5 | 0 | -8.265265e-5 |
| Sum | 2.042222e-3 | 1.564185e-3 | 1.415613e-3 | 2.906787e-4 | 1.259901e-3 |

CL and CT are 0 (one wavelength). The stop is 40 mm in front of the singlet, which is what makes its S2, S3 and S5
different from those of the same singlet as the stop.

## Pass

Each term of each real surface, and of the sums, within 1 % or 1e-6 mm, whichever is larger
(`tolerances.SEIDEL_IDEAL`). **A term that agrees only with RayCrafter's sign turned over is a sign slip, named,
not a pass.** The Paraxial surface's row is reported, not scored: OpticStudio's help lists "paraxial" among the
surfaces its Seidel analysis does not describe adequately, and earlier runs print "Surface N is an unsupported type"
and zeros for it. A nonzero row would not be a failure of RayCrafter's trace, but it is named on the page and
changes the sums as printed; the sums are compared with the Paraxial rows left out as well as in.

## Settings asked for in the investigate round ([evaluation #266](https://github.com/raycrafter-optical-design/evaluation/issues/266))

Zemax's Huygens MTF is asked for ([evaluation #266](https://github.com/raycrafter-optical-design/evaluation/issues/266)), on a 512 x 512 pupil and a 512 x 512 image of 2.0 um pixels (a 1.02 mm
window, 3 times the 3 degree spot's diameter; Nyquist 250 cycles/mm), and the Huygens PSF on a 256 x 256 pupil (was 128).
`mtf_max_per_mm` is 100 (0 left Zemax its own default, 99; the cutoff is 96).

Prediction: **MTF** RayCrafter within 0.005 of Zemax's Huygens MTF at 0 and 3 degrees; if not, RayCrafter's pupil on the
reference sphere (raycrafter #558) is in question for this design. **Strehl** ([evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288)'s note): 0.4969 under Auto (0.5040 if
Zemax's integral were spherical), against 0.507 now and 0.4902 to 0.4924 converged from Zemax's own OPD. If it stays near
0.507 the gap is in Zemax's Huygens method; if it moves towards 0.49 it was the sampling.

**Run 2026-12-24 18:01 (no failed step).** **MTF:** Zemax's Huygens MTF is 0.0076 from RayCrafter on axis and 0.0185 (tangential; 0.015 sagittal) at 3 degrees, against 0.0022 and 0.0162
from its FFT MTF. Predicted: within 0.005 at both. It failed, and the Huygens MTF is further from RayCrafter than the FFT MTF is at 3 degrees: the linear pupil mapping does not explain it, and
RayCrafter's pupil on the reference sphere (raycrafter #558) is in question for this design ([evaluation #266](https://github.com/raycrafter-optical-design/evaluation/issues/266), open). **Strehl:** the Huygens PSF on a 256 x 256 pupil gives 0.497 (was 0.507 at 128 x 128), the 0.4969 predicted for the
planar (Auto) integral, not the 0.5040 of the spherical one ([evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288)); RayCrafter's 0.4948 is now a Match (it was Partial, 0.0122 from 0.507).

**Since (2026-12-25).** Against the MTF worked out from Zemax's own rays, Zemax's Huygens MTF is up to 0.0062 off on axis and 0.0096 at
3 degrees, its FFT MTF 0.0015 and 0.0072, and RayCrafter within 0.0005 once it weighs the pupil by the reference sphere
([raycrafter #580](https://github.com/raycrafter-optical-design/raycrafter/issues/580)). What was left is Zemax's ([evaluation #266](https://github.com/raycrafter-optical-design/evaluation/issues/266), its independent review).
