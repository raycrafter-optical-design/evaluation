# Zemax analyses: Off-centre obstruction behind a fold mirror

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

A Thorlabs AC254-200-A at z = 100 mm under a 20 mm beam at 550 nm, 0 and 0.5 degrees; a fold
mirror at z = 200 mm (45 degrees, elliptical, 25.4 mm across) turning the light up; at z = 230 mm a
round obstruction 3 mm across with no vanes, its centre 1.0 mm off the axis in x and 1.5 mm in y
(RayCrafter's axes behind the mirror, those of the new direction); image at the paraxial focus
(z = 300.343 mm). Built with RayCrafter's `Bench` (`insert_mirror(200, turn_deg=90)`,
`insert_obstruction(230, diameter_mm=3, centre_x_mm=1, centre_y_mm=1.5, vane_count=0)`).

## What is tested ([raycrafter #374](https://github.com/raycrafter-optical-design/raycrafter/issues/374))

The review of #374 asked for a decentred obstruction after a fold, to check in which axes Zemax
takes the aperture decentre. The `.zmx` writes the obstruction behind the fold's breaks as a flat
surface with `OBSC 0 1.5` and `OBDC 1.0 1.5`. If Zemax's axes there differ from RayCrafter's (x or
y reversed by the mirror), it stops other rays: the rays paired one by one and the "Rays stopped"
row show it, and so does the centroid, which the cut moves. Zemax's standard set is run.

## Expected

RayCrafter, 10 hexapolar rings (331 rays): EFL 200.22 mm, F/10.01.

| Field | Rays stopped | Chief ray y (mm) | RMS spot radius (um) | RMS wavefront (waves) |
|---|---|---|---|---|
| 0 deg | 53 | 0 | 2.1387 | 0.0475 |
| 0.5 deg | 54 | 1.74654 | 4.1772 | 0.0614 |

MTF (tangential / sagittal) at 0 deg: 0.721 / 0.703 at 25 cycles/mm, 0.492 / 0.462 at 50, 0.194 /
0.249 at 100; the cut makes the two differ.

**Pass:** no `as_exported:` warning; Zemax stops the same 53 and 54 rays, the rays one by one agree
within 1e-4 mm, and the RMS spot radii within 1 %. Other rays stopped mean the decentre is taken in
other axes: then which (x, y or both reversed) is read off the stopped points, and raycrafter #374's
export is corrected.
