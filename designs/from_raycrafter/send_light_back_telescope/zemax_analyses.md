# Zemax analyses: light sent back through a telescope and a fold

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it); this design is picked up
by `--pending`. Nothing is set by hand in OpticStudio, and the script needed no new step. Run on 2026-12-25 (the result is at the end).

## The design

A Thorlabs AC254-100-A and, 140.5 mm behind it, an AC254-050-A turned round (a 2:1 telescope); 30 mm on, a round 12.7 mm
fold mirror at 45 degrees; 75 mm on, a flat 25.4 mm mirror square to the light (`Bench.send_light_back`). The light goes back through all of them, then through
an AC254-150-A 40 mm behind the first lens, to the image at the fields' best focus (146.202 mm behind the last lens). The beam is 4 mm wide, at 587.6 nm,
0 and 0.5 degrees in y. On a real bench the third lens would stand in the incoming light; that does not matter here.

Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.return_pass_designs`; `export_zmx` writes the `.zmx`.

## What is tested ([raycrafter #588](https://github.com/raycrafter-optical-design/raycrafter/issues/588))

The lenses met on the way back are surfaces of their own in the file, turned round and with the signs Zemax wants behind
three mirrors. Zemax must find each face where it was on the way out and trace RayCrafter's rays. This is also the
reference for `send_light_back_tilted`: the same surfaces without the two breaks round the return mirror.

## Expected (RayCrafter, pin bf6feb80; written before any run)

At the image, x and y in Zemax's own axes there:

| Field | Chief ray x, y (mm) | RMS spot radius (µm) | Light through | RMS wavefront (waves) | Strehl | MTF at 10 / 20 / 30 cycles/mm, tangential | sagittal |
|---|---|---|---|---|---|---|---|
| 0 degrees | 0.000000, 0.000000 | 3.554 | 100 % | 0.0169 | 0.989 | 0.716 / 0.450 / 0.221 | 0.716 / 0.450 / 0.221 |
| 0.5 degrees | 0.000000, 1.307929 | 1.633 | 100 % | 0.0105 | 0.996 | 0.723 / 0.460 / 0.228 | 0.721 / 0.457 / 0.225 |

Summed evenly over Zemax's 40 rings of rays the spot radii are 3.588 and 1.654 µm (Zemax's own number uses Gaussian quadrature, as RayCrafter's does).

Footprints (all fields; x and y in Zemax's axes at the surface):

| Surface | Chief ray, 0 degrees (mm) | Chief ray, 0.5 degrees (mm) | Ray x, min to max (mm) | Ray y, min to max (mm) |
|---|---|---|---|---|
| 14, AC254-050-A on the way back | 0, 0 | 0, -2.3558 | -1.0086 to 1.0086 | -3.3623 to 1.0086 |
| 20, AC254-150-A front | 0, 0 | 0, 2.4575 | -2.0064 to 2.0064 | -2.0060 to 4.4750 |


## Pass

- `uv run python -m evaluation_tools.from_raycrafter.return_pass_check` (any machine, after both designs have run) says
  PASS on every line: each surface's place within 1e-8 mm and its axes within 1e-9 (Zemax's global matrices in
  `surfaces.csv`), each chief ray within 1e-6 mm in x and in y.
- `compare_zemax`: every ray at the image within its limits, the same rays stopped ("Round trip" rows), and spot,
  wavefront, Strehl ratio, MTF and footprints Match.

The number of mirrors is odd (three), so Zemax's Huygens PSF sums over the sphere of the opposite sign (evaluation #84),
and no Huygens MTF is asked for. The FFT MTF, the FFT PSF and the wavefront map do not depend on that.

A trace of our own through the exported file, by Zemax's documented rules, gives the same chief rays to 1e-12 mm
and stops the same number of rays. That is not a Zemax result: a rule of Zemax's that we read wrongly would be wrong in both.

## Result (Zemax run of 2026-12-25)

`return_pass_check` says PASS on every line, and every row of the comparison is Match.

## Tolerancing, stage B: whole builds

([raycrafter #257](https://github.com/raycrafter-optical-design/raycrafter/issues/257), stage B; `--only tolerancing_builds`.) Each file in `tolerancing_builds/` is this design's export with the errors that `tolerancing_builds/errors.json` lists for it, written by `evaluation_tools/from_raycrafter/build_files.py` from the geometry of the file, not by RayCrafter: each part is one rigid body in space, met on every pass where it stands. Zemax does with each what it does in stage A: status, Quick Focus, the chief ray of RayCrafter's 13 field points, and their RMS wavefront (RWCE) with the image moved 0.2 mm at a time over 2 mm either way.

**Predictions** (RayCrafter's; all in `tolerancing_builds/raycrafter_predictions.json`), at the refocused plane, the refocus along the light:

| File | Refocus (mm) | RMS on axis (waves) | Largest RMS (waves) | Chief ray on axis, x and y (mm) |
|---|---|---|---|---|
| `send_light_back_telescope.zmx` | +0.12050 | 0.01165 | 0.01165 | +0.00000, +0.00000 |
| `lens1_decentre_x.zmx` | -0.29260 | 0.02358 | 0.02860 | +1.49982, -0.00000 |
| `lens1_tilt_y.zmx` | +0.06766 | 0.01277 | 0.01277 | +0.00907, -0.00000 |
| `lens1_wedge_x.zmx` | +0.02162 | 0.01540 | 0.01540 | +0.00000, +0.68467 |
| `lens1_centre_thickness.zmx` | -0.48202 | 0.01155 | 0.01155 | +0.00000, +0.00000 |
| `lens2_decentre_y.zmx` | -0.12345 | 0.01974 | 0.02166 | -0.00000, -0.90102 |
| `lens2_tilt_x.zmx` | +0.09338 | 0.01230 | 0.01230 | +0.00000, +0.02549 |
| `lens2_wedge_y.zmx` | +0.04397 | 0.01469 | 0.01470 | +0.35250, -0.00000 |
| `lens2_gap.zmx` | +0.11897 | 0.01172 | 0.01172 | +0.00000, +0.00000 |
| `lens2_focal_length.zmx` | +2.40176 | 0.01167 | 0.01168 | +0.00000, +0.00000 |
| `mirror_tilt_x.zmx` | -0.03997 | 0.01741 | 0.01742 | -0.00000, -0.52595 |
| `mirror_tilt_y.zmx` | -0.03997 | 0.01741 | 0.01742 | +0.52595, -0.00000 |
| `lens3_decentre_x.zmx` | +0.11934 | 0.01170 | 0.01170 | +0.30037, +0.00000 |
| `lens3_tilt_x.zmx` | +0.09154 | 0.01251 | 0.01251 | +0.00000, -0.00093 |
| `lens3_wedge_y.zmx` | +0.09348 | 0.01269 | 0.01270 | -0.34353, +0.00000 |
| `all_together.zmx` | +1.99393 | 0.02306 | 0.02659 | +0.56187, -0.34888 |
| `all_together_2.zmx` | -1.52794 | 0.02325 | 0.02842 | -1.38855, -0.22766 |

**Pass** (`pages/tolerancing_builds_section.py`, the site's own tolerances): RMS wavefront of every field within `RMS_WAVEFRONT` (1e-3 waves); refocus within `BEST_FOCUS` (a hundredth of the depth of focus); chief rays within `RAY_POSITION` (a hundredth of the Airy radius). RayCrafter adds the source's tilt to each field's x and y angles and Zemax turns the source as one body, so where the source is tilted 9e-6 mm is predicted, still a match (the fields are only 0.5 deg); with that allowed for, they must agree as the others do.

**Checked before the run:** a ray trace of these files in plain numpy (`tests/test_unit/plain_zmx_trace.py`, neither RayCrafter nor Optiland), put in place of Zemax's output, matches on every row but the Partial predicted above.

**Other outcomes:** the design's own file off: a fault of the request, not of a build. One kind of error off in its chief ray: a sign or a pivot, in `build_files` or in RayCrafter's `perturbation` (`return_pass_errors` for a lens met twice). Single errors right and whole builds off: the order in which RayCrafter applies them.

**Since the run (RayCrafter 8cec5499, 2026-12-26):** RayCrafter turns a tilted source as one body, as Zemax does; with the source misplaced the chief rays are Zemax's to 6.8e-14 mm. The predictions above are left as they were written.
