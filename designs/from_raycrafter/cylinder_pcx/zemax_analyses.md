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

## Not asked

The FFT MTF and the Wavefront Map are skipped (`sampling.skip`): the line focus gives the wavefront
more waves than Zemax's grid holds ("Sampling too low" on the first run, 2026-12-16), and
the sagittal MTF is aliased there. RayCrafter now gives both for cylinders
([raycrafter #400](https://github.com/raycrafter-optical-design/raycrafter/issues/400)), but they
stay skipped: asking Zemax for them again needs a new run. Skipping them does not make the run pending.
