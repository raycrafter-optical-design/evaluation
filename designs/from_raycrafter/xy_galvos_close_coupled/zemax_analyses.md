# Zemax analyses: Two galvos, x and y, close together

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

The 4 mm beam at 550 nm and the 4f relay of `galvo_mid_path_4f` (two Thorlabs AC254-100-A at
z = 100 and 300.754 mm, the second turned round). Then two galvo mirrors at 45 degrees: the first
at z = 404.381 mm (10 mm across) turns the light up and scans in y, the second 12 mm behind it
(12 mm across) turns it sideways and scans in x, each by -8, 0 and +8 degrees (optical, pivots on
the faces). An AC254-050-A, turned round, 40 mm behind the second; image at the best focus
(smallest RMS spot) of the beam at rest (z = 517.738 mm). Built with RayCrafter's `Bench`; the layout of raycrafter #387.

## What is tested ([raycrafter #375](https://github.com/raycrafter-optical-design/raycrafter/issues/375), [#387](https://github.com/raycrafter-optical-design/raycrafter/issues/387))

Two scanners turning about different axes. RayCrafter's scan pattern "lines and outline" of a
3 x 3 grid is all 9 pairs of angles, written as `MNUM 9 5` with `PRAM` rows for both scanners'
breaks (configuration 5 is the rest, as saved). `as_exported` runs Zemax's standard set at rest;
`as_exported_configurations` runs each of the 9 configurations, compared with RayCrafter's field
at the same pair of angles (`from_raycrafter/scan_configurations.py`).

## Expected

RayCrafter, 10 hexapolar rings (331 rays, none stopped), EFL -50.137 mm. The corners show the
pincushion of a close-coupled pair: (6.8670, 6.8640) mm, against 6.9654 and 6.8775 mm on the axes.

| Configuration | Scan, first and second (deg) | Chief ray x, y (mm) | RMS spot radius (um) |
|---|---|---|---|
| 1 | -8, -8 | -6.8670, -6.8640 | 109.356 |
| 2 | -8, 0 | 0, -6.8775 | 87.445 |
| 3 | -8, +8 | +6.8670, -6.8640 | 109.356 |
| 4 | 0, -8 | -6.9654, 0 | 40.102 |
| 5 | 0, 0 | 0, 0 | 1.519 |
| 6 | 0, +8 | +6.9654, 0 | 40.102 |
| 7 | +8, -8 | -6.8670, +6.8640 | 109.356 |
| 8 | +8, 0 | 0, +6.8775 | 87.445 |
| 9 | +8, +8 | +6.8670, +6.8640 | 109.356 |

Optiland's reader traces each configuration with real reflections to within 6.2e-5 mm of
RayCrafter (with Optiland's own glass catalogue, raycrafter #387).

**Pass:** no `as_exported:` warning and none that the file has other than 9 configurations; in
every configuration the chief ray (x and y) within 1e-4 mm of RayCrafter's, the rays one by one
likewise, and the RMS spot radii within 1 %. A sign or axis swapped between the two scanners
shows as corners in the wrong quadrant.
