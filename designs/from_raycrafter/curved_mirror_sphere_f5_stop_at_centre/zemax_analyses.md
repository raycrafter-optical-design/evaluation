# Zemax analyses: Concave spherical mirror, F/5, stop at its centre of curvature

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

`curved_mirror_sphere_f5` with the stop moved to the mirror's centre of curvature: an aperture
200 mm across at z = 100 mm (the stop) and the concave spherical mirror (R = 2000 mm, conic 0,
240 mm across, so that no beam is cut at 0.5 deg) 2000 mm behind it at z = 2100 mm. Collimated
beams at 550 nm, 0, 0.25 and 0.5 degrees, filling the stop; image at the paraxial focus, 1000 mm
back towards the light. Built with RayCrafter's `Bench` (`add_aperture`, `add_mirror`,
`set_stop(0)`, `set_fields_fill_stop(True)`).

## What is tested ([raycrafter #381](https://github.com/raycrafter-optical-design/raycrafter/issues/381))

RayCrafter's Seidel coefficients of a curved mirror (`Bench.seidel`) against Zemax's Seidel
Coefficients, surface by surface, as the standard run writes them (`as_exported/seidel.txt`, the
`seidel` scan; read finely from its waves table by `zemax_seidel.py`). With the stop at the centre of curvature every chief ray meets the
mirror along its normal, so the mirror adds no coma, astigmatism or distortion: S2 = S3 = S5 = 0.
S1 and S4 do not depend on where the stop is, so they are those of `curved_mirror_sphere_f5`.

The `.zmx` (Float By Stop Size) has the stop as a dummy surface 100 mm in radius, 2000 mm in
front of the `MIRROR` surface (STANDARD, radius -2000 mm, semi-diameter 120 mm), and the image
1000 mm back towards the light. Zemax's standard set is run too.

## Expected

RayCrafter (pinned dev be073ab): EFL 1000 mm, F/5; chief ray at 0, 4.36335 and 8.72687 mm at 0,
0.25 and 0.5 deg. Seidel, mirror and sums (mm), at 550 nm:

| S1 | S2 | S3 | S4 | S5 |
|---|---|---|---|---|
| 0.0250000 | 0 | 0 | -0.0007616 | 0 |

RMS spot radius (RayCrafter's own): 62.78, 62.15 and 60.24 um at 0, 0.25 and 0.5 deg. No ray is
stopped (469 of 469 through at each field).

**Pass:** no `as_exported:` warning; EFL 1000 mm; the rows "Seidel coefficients S1 to S5, surface
by surface" and "Seidel sums S1 to S5" within 1e-6 mm (Match), with no sign slip; Zemax's S2, S3
and S5 under 1e-6 mm.
