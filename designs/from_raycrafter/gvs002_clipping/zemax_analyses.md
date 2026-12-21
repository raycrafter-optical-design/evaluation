# Zemax analyses: a catalogue galvo pair whose plates cut the beam at the scan's corners

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Built by `python -m evaluation_tools.from_raycrafter.scanner_catalogue_designs` with RayCrafter's
`Bench`, as a user builds it with the Scanner tool: a Thorlabs GVS002 close-coupled pair, its
first (fast) mirror's face at z = 40 mm and its second at z = 49.828 mm (9.84 mm apart along the
light), the plates measured from Thorlabs' STEP files (raycrafter #451): octagons of 8 x 10 mm and
14.5 x 8.5 mm. A collimated 5 mm beam at 550 nm (the pair's rated beam) from z = 0. Each mirror
scans -20, 0 and +20 degrees (optical; the part allows 25), the 9 pairs of angles written as
`MNUM 9 5` (configuration 5 at rest). An ideal f = 50 mm lens 50 mm behind the second mirror,
the image at its focus (z = 149.828 mm).

## What is tested ([raycrafter #451](https://github.com/raycrafter-optical-design/raycrafter/issues/451), [#483](https://github.com/raycrafter-optical-design/raycrafter/issues/483))

The clipping by a catalogue scanner's real plates at the scan's ends. At rest nothing is cut; at
the corners of the scan over a third of the beam. Zemax takes a polygon aperture only from a
`.uda` file, which Save ZMX does not write, so each plate is written as the rectangle centred on
the mirror that holds it (`SQAP 5 4.6` and `SQAP 7.7 4.25`). For this beam and scan RayCrafter's
trace cuts exactly the same rays with those rectangles as with the polygons, in every
configuration (`scanner_catalogue_designs.py` checks it each time it is run): the cut edges are
ones the polygon and the rectangle share. So Zemax's count of rays stopped checks RayCrafter's
clipping by the polygons. (A wider beam, or the full 25 degrees, reaches the cut corners, where
the two differ.)

## Expected

RayCrafter, 10 hexapolar rings (331 rays). The chief ray at the image (mm) and the rays that get
through, per configuration (scanner angles, fast then slow, degrees optical):

| Config | Scanners | Chief x, y | Rays through of 331 |
|---|---|---|---|
| 1 | -20, -20 | -19.366452, +18.198512 | 213 |
| 2 | -20, 0 | -18.198512, 0 | 331 |
| 3 | -20, +20 | -19.366452, -18.198512 | 209 |
| 4 | 0, -20 | 0, +18.198512 | 331 |
| 5 | 0, 0 | 0, 0 | 331 |
| 6 | 0, +20 | 0, -18.198512 | 325 |
| 7 | +20, -20 | +19.366452, +18.198512 | 214 |
| 8 | +20, 0 | +18.198512, 0 | 331 |
| 9 | +20, +20 | +19.366452, -18.198512 | 209 |

(The signs are RayCrafter's axes; the comparison maps them as for `xy_galvos_close_coupled`.)

**Pass:** no `as_exported:` warning and none that the file has other than 9 configurations; in
every configuration the chief ray within 1e-4 mm of RayCrafter's, the same rays stopped (one by
one, `scan_configurations.py`), and the rays through as in the table.
