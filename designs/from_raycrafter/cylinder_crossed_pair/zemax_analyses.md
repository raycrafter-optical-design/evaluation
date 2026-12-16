# Zemax analyses: Crossed pair of plano-convex cylindrical lenses

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Two of the cylinders of `cylinder_pcx` (N-BK7, R = 25.840 mm, 5 mm thick, 25.4 x 25.4 mm, f = 50
mm at 587.56 nm), curved side first, at z = 20 and 35 mm (10 mm apart): the first turned 0 (power
in y), the second 90 degrees (power in x). A collimated 10 mm beam at 587.56 nm, 0 and 1 degree
(in y); image at the y section's paraxial focus, z = 73.4072 mm. Built with RayCrafter's `Bench`.

## What is tested ([raycrafter #365](https://github.com/raycrafter-optical-design/raycrafter/issues/365))

A cylinder turned by 90 degrees: the export writes it as a `TOROIDAL` surface with no curvature
in y and its radius of rotation 25.840 mm (power in x). The two sections focus apart, so the image
is astigmatic and the rays at the image test both. As for `cylinder_pcx`, RayCrafter gives no
field curvature, distortion or Seidel sums for cylinders yet
([raycrafter #401](https://github.com/raycrafter-optical-design/raycrafter/issues/401)): those rows
are "not compared", with its reason. The RMS wavefront against field is compared (raycrafter #400).

## Expected

RayCrafter's two sections (from the back of the second lens, z = 40 mm): y, EFL 50.000 mm, BFL
33.4072 mm (focus z = 73.407 mm); x, EFL 50.000 mm, BFL 46.7036 mm (focus z = 86.704 mm), 13.296 mm
further. At the image (the y focus) RMS spot radius 654.705 um (on axis) and 654.611 um (1 deg);
chief ray at 0 and 0.87252 mm.

**Pass:** no `as_exported:` warning; Zemax's EFL 50.000 mm (y-z plane); the rays at the image
within 1e-4 mm of RayCrafter's, in x and y; the RMS spot radii within 1 %.

## Not asked

The FFT MTF and the Wavefront Map are skipped (`sampling.skip`): the line foci give the wavefront
more waves than Zemax's grid holds ("Sampling too low" on the first run, 2026-12-16), and
the sagittal MTF is aliased there. RayCrafter now gives both for cylinders
([raycrafter #400](https://github.com/raycrafter-optical-design/raycrafter/issues/400)), but they
stay skipped: asking Zemax for them again needs a new run. Skipping them does not make the run pending.

## Result (Zemax run of 2026-12-16)

Every row matches. Zemax holds the second lens's radius as the toroid's radius of rotation and its
y section flat, as written. From Zemax's own rays at the image, extrapolated to the axis: the y
section focuses 33.4072 mm and the x section 46.7036 mm behind the second lens, as RayCrafter's.
