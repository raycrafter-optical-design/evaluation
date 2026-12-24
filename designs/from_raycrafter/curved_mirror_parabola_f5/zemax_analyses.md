# Zemax analyses: Concave parabolic mirror, F/5

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

A concave parabolic mirror (R = 2000 mm, conic -1, 200 mm across) that is also the stop, under collimated 200 mm beams at 550 nm, 0, 0.25 and 0.5 degrees; image at the paraxial focus, f = 1000 mm.

## What is tested ([raycrafter #373](https://github.com/raycrafter-optical-design/raycrafter/issues/373), [#380](https://github.com/raycrafter-optical-design/raycrafter/issues/380))

A single on-axis curved mirror, which RayCrafter traces unfolded (as a straight path, the mirror acting like a lens), against Zemax's real reflection of its exported .zmx (a MIRROR surface with its radius and conic, no coordinate breaks, image space reversed).

The `.zmx` has the mirror as a `MIRROR` surface (STANDARD, radius -2000 mm, conic -1),
which is also the stop, and the image 1000 mm back towards the light (thickness -1000 mm). There are
no coordinate breaks: in Zemax the z of the image space points against the light, as after the one
mirror of the `fold_*` designs. Zemax's standard set is run: rays at the image, RMS spot radius,
wavefront (OPD), ray fans, field curvature and distortion, MTF (FFT and Huygens), Huygens PSF, RMS
spot against focus, and the chessboard image.

## Expected

RayCrafter, at the paraxial focus (z = 1100 mm, 1000 mm from the mirror): EFL 1000 mm, F/5, RMS spot
radius 0.000, 8.921 and 18.140 um at 0, 0.25 and 0.5 deg. Here a paraboloid has no spherical aberration on the axis, so the on-axis spot is a point (diffraction-limited); off the axis it shows coma.
**Pass:** Zemax reads the file as exported (no `as_exported:` warning), its EFL is 1000 mm and its
RMS spot radii (about the centroid, as RayCrafter's) agree with these to well under 1 % off the
axis, and are under 0.01 um on it (the Airy radius is 3.4 um).

## Seidel table ([raycrafter #381](https://github.com/raycrafter-optical-design/raycrafter/issues/381))

Nothing new is asked of Zemax: every run writes its Seidel Coefficients window
(`as_exported/seidel.txt`, the `seidel` scan), and the comparison (`seidel_comparison.py`, asked
for by `"compare_seidel"` in `design.json`) reads S1 to S5 of each surface from its waves table,
which gives them to about 1e-9 mm (the mm table: 5e-7).

RayCrafter's `Bench.seidel` (be073ab), mirror and sums (mm), at 550 nm: S1 0 (the paraboloid's
conic cancels the sphere's spherical aberration), S2 -0.0043634, S3 0.0007616, S4 -0.0007616,
S5 0. Zemax's `seidel.txt` of the earlier run agrees within 6e-10 mm, with the same signs.

**Pass:** "Seidel coefficients S1 to S5, surface by surface" and "Seidel sums S1 to S5" within
1e-6 mm (Match), with no sign slip; Zemax's S1 under 1e-6 mm.

## Settings asked for in the investigate round ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265))

The FFT MTF is asked for on a 512 x 512 pupil (was 256 x 256; `zernike_pupil` keeps the Zernike fit at 256) ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265)).
One-mirror designs have no trusted Huygens MTF (#84), so this tests whether Zemax's FFT MTF on axis, 0.9956 of the closed
form (cutoff 362.73 cycles/mm), depends on its pupil sampling.

Prediction: if the S_512 FFT MTF still has the axis at 0.9956 of the closed form, the factor is not from sampling; if it
moves to 1.000, it is.

**Run 2026-12-24 17:38 (no failed step).** The FFT MTF on a 512 x 512 pupil: fitting a diffraction-limited circular-pupil MTF to the axis curve gives a cutoff of 362.02 cycles/mm,
0.9980 of the closed form's 362.73 (at 256 x 256: 361.13, 0.9956). So the frequency-axis factor is not unchanged at 0.9956 and did not move to 1.000: it fell from 0.44 % short to 0.20 % short when the
pupil was doubled, as a sampling error that halves with the sampling would (a 1024 x 1024 run would settle it), so it is consistent with Zemax's FFT sampling ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265); predicted either unchanged, "not sampling", or 1.000, "sampling"). The largest change
of the axis curve is 0.0016. RayCrafter's MTF rows are now Match (0.0014 on axis, 0.0050 and 0.0044 at 0.25 and 0.5 degrees from Zemax's FFT MTF; they were Partial at 0.0053).
