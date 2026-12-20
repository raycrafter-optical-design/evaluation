# Zemax analyses: Plano-convex cylindrical lens, f = 50 mm

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

A plano-convex N-BK7 cylindrical lens, made with `Bench.make_singlet_part(50, 25.4, shape="plano",
centre_thickness_mm=5, cylinder=True, width_mm=25.4)` at 587.56 nm: R = 25.840 mm, 5 mm thick,
25.4 x 25.4 mm, curved side first at z = 20 mm, turn 0 (power in y). A collimated 10 mm beam at
587.56 nm, 0 and 1 degree (in y); image at the y section's paraxial focus, z = 71.7036 mm. Built
with RayCrafter's `Bench`.

## What is tested ([raycrafter #365](https://github.com/raycrafter-optical-design/raycrafter/issues/365))

The curved face is exported as a `TOROIDAL` surface (curvature in y, radius of rotation 0: no
power in x) with a rectangular aperture. Zemax's standard set is run, except the two skipped
below. RayCrafter gives no field curvature, distortion or Seidel sums for a cylindrical lens yet
([raycrafter #401](https://github.com/raycrafter-optical-design/raycrafter/issues/401)): those rows
are "not compared", with its reason, and do not count as fails. Its PSF and Strehl are declined at
a line focus (too aberrated). What is compared: the focal length, the chief ray, the rays one by one
(x and y), the RMS spot (a line, 10 mm long) and its curve against focus, and the RMS wavefront
against field (raycrafter #400: 64.0146 waves on axis, matching Zemax's to 1.2e-4 waves over the field).

## Expected

RayCrafter, y section: EFL 50.000 mm, BFL 46.7036 mm; the x section has no power. RMS spot radius
2500.05 um (on axis) and 2500.06 um (1 deg), the line focus's length; chief ray at 0 and 0.87252 mm.

**Pass:** no `as_exported:` warning; Zemax's EFL 50.000 mm (its paraxial trace is in the y-z plane);
the rays at the image within 1e-4 mm of RayCrafter's; the RMS spot radii within 1 %.

## The light sheet (`light_sheet`, [raycrafter #439](https://github.com/raycrafter-optical-design/raycrafter/issues/439))

At a line focus RayCrafter gives the light sheet's profile across it, along the light, from rays
each a plane wave (Debye's integral in one dimension). Zemax's Physical Optics Propagation carries
the wave itself, so it shares nothing with that. The files in `light_sheet/` are this design's
export with the image plane moved along the light (its last thickness changed), written by
`evaluation_tools/from_raycrafter/light_sheet_designs.py`. On each, POP of field 1, a uniform
(Top Hat) beam as wide as the entrance pupil, from the entrance pupil to the image, on a 2048
grid 100 mm wide at the start, so that at the line focus a pixel is about 0.27 um, with x and y
computed apart ("Separate X/Y"), each with its own pilot beam. Run on a design already run:
`--only light_sheet`. A first run (2026-12-20) without Separate X/Y kept the lens's 24 um pixels
at the line focus, too coarse for a 3.4 um sheet; it was not kept.

Second run (2026-12-20, Separate X/Y, 2048, and 4096 on two planes): POP has 18 to 119 pixels
across the FWHM. At five planes it settles and agrees with RayCrafter: profiles within 0.011 of the
peak, FWHM and 1/e^2 widths within their bands, the waist 3.46 um at -0.16 mm in both. At -0.08 and
+0.10 mm, away from the waist, POP has not settled: its 2048 and 4096 profiles differ by 0.035 and
0.033, more than the 0.02 allowed, so those two profile rows are "Zemax unsure" (each within 0.03
of RayCrafter's). To decide them, the profile was worked out a third way, sharing nothing with
either program: each ray traced by hand to the lens's flat back face and the wave there carried on
by the exact 2D Rayleigh-Sommerfeld integral (converged to 2e-5). It showed that RayCrafter's sum
then (each ray a plane wave, Debye's integral) was out by up to 0.034 away from the waist, missing
the diffraction at the beam's edges: RayCrafter now uses the exact integral from the last element
(raycrafter #439), within 0.001 of that calculation at all seven planes. POP's two samplings are
0.026 and 0.061 from it at -0.08 mm, 0.029 and 0.061 at +0.10 mm.

Expected (RayCrafter, field 0, across y through the middle of the beam; the waist is 0.156 mm
before the image plane, 3.46 um FWHM, and the FWHM is within sqrt(2) of that from -0.207 to
-0.079 mm):

| Image moved (mm) | FWHM (um) | 1/e^2 width (um) |
|---|---|---|
| -0.30 | 17.094 | 25.486 |
| -0.20 | 3.490 | 14.179 |
| -0.16 | 3.463 | 13.631 |
| -0.12 | 3.732 | 5.996 |
| -0.08 | 4.869 | 7.483 |
| +0.00 | 5.491 | 19.501 |
| +0.10 | 11.591 | 77.539 |

The widths are between the outermost crossings of their level, so they jump where a side lobe
crosses it (the 1/e^2 width from -0.16 to -0.12 mm): the profile itself is what is compared first.

**Pass** (`step_checks.py`): at every plane, POP's profile across the sheet (each to its peak)
within 0.02 of RayCrafter's everywhere in +-60 um; each width within RayCrafter's widths at its
level +-0.02, widened by 1 %; and at least 6 POP pixels across the FWHM. If POP's grid comes out
coarser (it did not go to the far field across the sheet), the last fails first and the run says
so: the array width is then to be changed, not the tolerances.

## Not asked

The FFT MTF and the Wavefront Map are skipped (`sampling.skip`): the line focus gives the wavefront
more waves than Zemax's grid holds ("Sampling too low" on the first run, 2026-12-16), and
the sagittal MTF is aliased there. RayCrafter now gives both for cylinders
([raycrafter #400](https://github.com/raycrafter-optical-design/raycrafter/issues/400)), but they
stay skipped: asking Zemax for them again needs a new run. Skipping them does not make the run pending.
