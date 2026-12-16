# Zemax analyses: Galvo behind a 4f relay

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

A 4 mm beam at 550 nm, its source plane at z = 2.873 mm (a front focal length before the first
lens), through a 4f relay of two Thorlabs AC254-100-A (z = 100 and 300.754 mm, the second turned
round), which images the beam onto a galvo mirror at z = 404.381 mm (45 degrees, 15 mm across,
turning the light up). The galvo scans by -10, -5, 0, +5 and +10 degrees (optical, pivot on the
face). An AC254-050-A, turned round, 40 mm behind it focuses each position; image at the best
focus (smallest RMS spot) of the beam at rest (z = 505.738 mm). Built with RayCrafter's `Bench` (`insert_mirror`,
`set_mirror_scan(index, max_angle_deg=10, angle_count=5, pivot_depth_mm=0)`), the layout of
raycrafter #387.

## What is tested ([raycrafter #375](https://github.com/raycrafter-optical-design/raycrafter/issues/375), [#387](https://github.com/raycrafter-optical-design/raycrafter/issues/387))

The `.zmx` writes the galvo as the fold's break, a scanner break (comment "RayCrafter scanner 1"),
the mirror, a return break and the fold's break again, and `MNUM 5 3` with `PRAM` rows that set the
scanner break's tilt (-5 to +5 degrees, half the optical angle) and the return break's (+5 to -5)
in configurations 1 to 5. The file is saved in configuration 3, at rest.

- `as_exported`: Zemax's standard set at the file's one field, in the saved configuration (rest).
  RayCrafter is compared with its scanning mirror stopped.
- `as_exported_configurations` (`also_each_configuration`): every configuration in turn, its
  numbers and rays at the image and the analysis windows of its beam
  (`from_zemax/zemax_configurations.py`). Configuration n is compared with RayCrafter's field at
  its n-th scan position (`from_raycrafter/scan_configurations.py`).

## Expected

RayCrafter, 10 hexapolar rings (331 rays, none stopped), EFL -50.138 mm, F/12.53:

| Configuration | Scan (deg) | Chief ray x, y (mm) | RMS spot radius (um) |
|---|---|---|---|
| 1 | -10 | 0, -8.6893 | 57.984 |
| 2 | -5 | 0, -4.3655 | 17.445 |
| 3 | 0 | 0, 0 | 1.519 |
| 4 | +5 | 0, +4.3655 | 17.445 |
| 5 | +10 | 0, +8.6893 | 57.984 |

Optiland's reader traces each configuration of this file with real reflections to within 5.3e-5 mm
of RayCrafter (with Optiland's own glass catalogue; 7e-14 mm with RayCrafter's indices, raycrafter
#387).

**Pass:** no `as_exported:` warning and none that the file has other than 5 configurations; in
every configuration the chief ray (x and y) within 1e-4 mm of RayCrafter's, the rays one by one
likewise, and the RMS spot radii within 1 %. The sign of y in Zemax's image frame follows the fold
designs' (positions compared as they are, slopes with Zemax's z reversed).
