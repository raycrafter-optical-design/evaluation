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
is astigmatic and the rays at the image test both. RayCrafter gives field curvature and distortion
for cylinders as Zemax works them out, each section on its own
([raycrafter #401](https://github.com/raycrafter-optical-design/raycrafter/issues/401)); it gives
no Seidel sums for them (those rows are "not compared", with its reason). The RMS wavefront
against field is compared (raycrafter #400).

## Expected

RayCrafter's two sections (from the back of the second lens, z = 40 mm): y, EFL 50.000 mm, BFL
33.4072 mm (focus z = 73.407 mm); x, EFL 50.000 mm, BFL 46.7036 mm (focus z = 86.704 mm), 13.296 mm
further. At the image (the y focus) RMS spot radius 654.705 um (on axis) and 654.611 um (1 deg);
chief ray at 0 and 0.87252 mm.

**Pass:** no `as_exported:` warning; Zemax's EFL 50.000 mm (y-z plane); the rays at the image
within 1e-4 mm of RayCrafter's, in x and y; the RMS spot radii within 1 %.

## One lens out of place (`perturbed`, [raycrafter #402](https://github.com/raycrafter-optical-design/raycrafter/issues/402))

RayCrafter's tolerance analysis builds trial designs with errors: a lens moved across the axis,
tilted about the middle of its thickness, and (for a cylinder) turned about its own axis. The
files in `perturbed/` are this design's export with coordinate breaks put round one lens, written
by `evaluation_tools/from_raycrafter/perturbed_designs.py` from Zemax's documented conventions, not
by RayCrafter. Zemax traces each file's rays to the image and gives each field's RMS wavefront
(`RWCE`); then, with the first field alone, Quick Focus on the RMS wavefront (from the centroid),
and Zemax's RMS wavefront of that field through focus, 0.05 mm apart over 0.6 mm each way of
Quick Focus's answer. Zemax's best focus by the wavefront is where that is least (a parabola
through the lowest three), as RayCrafter's autofocus on the wavefront (one field). Run on a design
already run: `--only perturbed`.

The first run (2026-12-20, Quick Focus only) matched every ray and RMS wavefront, but Quick Focus
put the focus 0.35 mm further than RayCrafter on every file (+9.158 mm against +8.806 on the
design as it is), where RayCrafter's RMS wavefront is 0.016 waves above its least: Quick Focus is
a quick estimate, not a search. Second run (2026-12-20, with the scan): every check passes. Every
ray within 2e-11 mm, every RMS wavefront within 0.02 %, and each best focus (where Zemax's RMS
wavefront through focus is least) within 0.003 mm of RayCrafter's autofocus; Quick Focus stays
0.35-0.38 mm further on every file.

Expected (RayCrafter, the build with the same errors; the image at z = 73.4072 mm):

| File | Errors | RMS wavefront 0 deg (waves) | 1 deg | Best focus by the wavefront, moved (mm) |
|---|---|---|---|---|
| `cylinder_crossed_pair.zmx` | none | 32.840 | 32.863 | +8.8059 |
| `perturbed/lens1_decentre_y.zmx` | decentre y 0.2 mm | 32.840 | 32.847 | +8.8037 |
| `perturbed/lens2_decentre_x.zmx` | decentre x 0.2 mm | 32.837 | 32.860 | +8.8049 |
| `perturbed/lens1_tilt_x.zmx` | tilt about x 1 deg | 32.854 | 32.908 | +8.7966 |
| `perturbed/lens2_tilt_y.zmx` | tilt about y 1 deg | 32.810 | 32.833 | +8.7968 |
| `perturbed/lens1_turn.zmx` | turn 3 deg | 33.501 | 33.524 | +8.5839 |
| `perturbed/lens2_turn.zmx` | turn 3 deg | 33.491 | 33.514 | +8.5787 |
| `perturbed/lens2_all.zmx` | decentre x 0.2, y -0.1 mm, tilt about x 1 deg, turn -3 deg | 33.481 | 33.516 | +8.5769 |

Before Zemax, the files were read by Optiland (the second lens rewritten so that Optiland 0.6.3
reads it rightly) and traced as RayCrafter's builds to 5e-8 mm
(`tests/test_unit/test_perturbed_designs.py`).

**Pass** (`step_checks.py`): every ray at the image within 1e-5 mm of RayCrafter's, in x and y,
and the same rays stopped; each RMS wavefront within 0.1 %; each best focus within 0.005 mm.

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
