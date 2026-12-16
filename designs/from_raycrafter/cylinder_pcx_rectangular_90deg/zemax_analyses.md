# Zemax analyses: Plano-convex cylindrical lens, 30 x 12 mm, turned by 90 degrees

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

`cylinder_pcx`'s lens (R = 25.840 mm, 5 mm thick, curved side first at z = 20 mm) with
`rectangle_mm` [30, 12] (along its own x, the cylinder's axis, and across it) and turned by 90
degrees: its power is in x, and it is 12 mm wide in x and 30 mm tall in y. A collimated 20 mm beam
at 587.56 nm, 0 and 1 degree (in y), so the rectangle cuts the beam at x = +-6 mm; image at z =
71.7036 mm, the x section's line focus.

## What is tested ([raycrafter #416](https://github.com/raycrafter-optical-design/raycrafter/issues/416), [#403](https://github.com/raycrafter-optical-design/raycrafter/issues/403))

The export (#403) writes both faces with `SQAP 6 15` (half-widths in x and y, swapped from the
lens's own 15 x 6 by the turn) and the curved face as a `TOROIDAL` with its radius of rotation
25.84 mm (power in x). RayCrafter now reads that `SQAP` back as the lens's rectangle (#416), so this
file round-trips; Zemax must clip the same rays. The rows that matter: the share of the pupil's
rays that get through the apertures, and the rays at the image one by one.

## Expected

RayCrafter: x section EFL 50.000 mm, BFL 46.7036 mm; the y section has no power, so Zemax's EFL
(its y-z paraxial trace) is infinite. Chief ray at 0 and 1.22185 mm (y). Share of a uniformly
filled pupil inside |x| < 6 mm: 0.7152 (closed form, the circle of radius 10 cut by the strip).

**Pass:** no `as_exported:` warning; the same rays stopped as RayCrafter at every field (none
beyond |x| = 6 mm at the lens); the rays at the image within 1e-4 mm of RayCrafter's.

## Not asked

As `cylinder_pcx`: the FFT MTF and the Wavefront Map are skipped (`sampling.skip`), and RayCrafter
gives no MTF, wavefront, PSF, field curvature or distortion for cylinders yet (raycrafter #400).

**Exported with RayCrafter branch `zmx-gaps-416-418` (commit in `zmx_export.json`), not the
pinned dev:** the pin must move to the dev commit that merges raycrafter #416/#418 before
`export_zmx --check` passes for this design.
