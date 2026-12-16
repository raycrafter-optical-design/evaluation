# Zemax analyses: Off-centre obstruction behind a fold mirror

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

A Thorlabs AC254-200-A at z = 100 mm under a 20 mm beam at 550 nm, on the axis and at 0.5
degrees in both x and y (the diagonal beam). A fold mirror at z = 200 mm (45
degrees, elliptical, 25.4 mm across) turns the light up. At z = 230 mm is a round obstruction 3 mm
across with no vanes, its centre 1.0 mm off the axis in x and 1.5 mm in y (RayCrafter's axes
behind the mirror, those of the new direction). Image at the best focus on the axis (smallest RMS
spot, z = 300.400 mm). Built with RayCrafter's `Bench` (`insert_mirror(200, turn_deg=90)`,
`insert_obstruction(230, diameter_mm=3, centre_x_mm=1, centre_y_mm=1.5, vane_count=0)`).

## What is tested ([raycrafter #374](https://github.com/raycrafter-optical-design/raycrafter/issues/374))

The review of #374 asked for a decentred obstruction after a fold, to check in which axes Zemax
takes the aperture decentre. The `.zmx` writes the obstruction behind the fold's breaks as a flat
surface with `OBSC 0 1.5` and `OBDC 1.0 1.5`, and the diagonal beam as a field with both `XFLN` and
`YFLN`. The hexapolar grid and a beam on the axis or in y alone are symmetric in x, so an
x-reversed decentre would stop as many rays there; the diagonal beam breaks that symmetry. (A
beam in y as well is left out: Zemax's analyses of a field are filed by its y angle.)

What a decentre taken in other axes would change, worked out in RayCrafter by building the bench
with the decentre reversed (rays stopped of 331, RMS spot radius in um):

| Decentre (x, y) mm | 0 deg | 0.5 deg diagonal |
|---|---|---|
| (1.0, 1.5), as exported | 53, 0.6449 | 57, 7.1552 |
| (-1.0, 1.5), x reversed | 53, 0.6449 | 53, 7.4399 |
| (1.0, -1.5), y reversed | 53, 0.6449 | 42, 7.4254 |

So either shows at the diagonal beam: x reversed stops 4 rays fewer, y reversed 15 fewer, and
each makes the RMS spot 4 % larger. On the axis the counts and the RMS spot are the same, but other
pupil points are stopped. Either also moves the spot's centroid
(x by 0.10 um on the axis and 0.70 um at the diagonal beam for x reversed), which no row scores.
On the page the "Rays stopped" row (the points one program stops and the other does not), the
rays paired one by one and the RMS spot rows show a wrong frame.

## Expected

RayCrafter, 10 hexapolar rings (331 rays): EFL 200.22 mm, F/10.01.

| Field | Rays stopped | Chief ray x, y (mm) | RMS spot radius (um) | RMS wavefront (waves) |
|---|---|---|---|---|
| 0 deg | 53 | 0, 0 | 0.6449 | 0.0120 |
| 0.5 deg diagonal | 57 | 1.74656, 1.74656 | 7.1552 | 0.1097 |

MTF (tangential / sagittal) at 0 deg: 0.737 / 0.722 at 25 cycles/mm, 0.531 / 0.505 at 50, 0.221 /
0.282 at 100; the cut makes the two differ.

**Pass:** no `as_exported:` warning; Zemax stops the same 53 and 57 rays at the same pupil
points, the rays one by one agree within 1e-4 mm, and the RMS spot radii within 1 %. 53 at the
diagonal beam means x is reversed; 42 means y is. Then raycrafter #374's export is corrected.
