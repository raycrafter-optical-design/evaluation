# Zemax analyses: light sent back by a tilted mirror

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it); this design is picked up
by `--pending`. Nothing is set by hand in OpticStudio, and the script needed no new step. Run on 2026-12-25 (the result is at the end).

## The design

A Thorlabs AC254-100-A and, 140.5 mm behind it, an AC254-050-A turned round (a 2:1 telescope); 30 mm on, a round 12.7 mm
fold mirror at 45 degrees; 75 mm on, a flat 25.4 mm mirror tilted by 2 degrees towards 30 degrees
(`tilt_deg`, `turn_deg`; `Bench.send_light_back`). The light goes back through all of them, then through
an AC254-150-A 40 mm behind the first lens, to the image at the fields' best focus (144.38 mm behind the last lens). The beam is 4 mm wide, at 587.6 nm,
0 and 0.5 degrees in y. On a real bench the third lens would stand in the incoming light; that does not matter here.
Everything but the tilt and the image distance is as in `send_light_back_telescope`.

Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.return_pass_designs`; `export_zmx` writes the `.zmx`.

## What is tested ([raycrafter #588](https://github.com/raycrafter-optical-design/raycrafter/issues/588))

RayCrafter turns the light by twice the mirror's tilt and leaves the axis and the lenses where they are. In the file the
mirror stands between two coordinate breaks:

| Surface | | Tilt about x | Tilt about y | Order |
|---|---|---|---|---|
| 10 | break | -1.000304710232 | 1.73196284128 | 0 |
| 11 | mirror | | | |
| 12 | break, then 75 mm to the fold mirror | 1.000304710232 | -1.73196284128 | 1 |

No Zemax run in this repository had a break with the order flag 1 before this one. It must turn about y first and then about x, which
undoes surface 10 exactly.

## Expected (RayCrafter, pin bf6feb80; written before any run)

At the image, x and y in Zemax's own axes there:

| Field | Chief ray x, y (mm) | RMS spot radius (µm) | Light through | RMS wavefront (waves) | Strehl | MTF at 10 / 20 / 30 cycles/mm, tangential | sagittal |
|---|---|---|---|---|---|---|---|
| 0 degrees | -4.414320, -2.548609 | 9.124 | 84.0 % (4134 of 4921 rays) | 0.0565 | 0.881 | 0.653 / 0.349 / 0.150 | 0.666 / 0.377 / 0.183 |
| 0.5 degrees | -4.443998, -1.279973 | 7.853 | 100 % | 0.0537 | 0.893 | 0.697 / 0.422 / 0.212 | 0.713 / 0.449 / 0.242 |

Summed evenly over Zemax's 40 rings of rays the spot radii are 9.201 and 7.949 µm (Zemax's own number uses Gaussian
quadrature, as RayCrafter's does). The light lost is cut by the fold mirror (surface 14) the second time it is met.

Footprints (all fields; x and y in Zemax's axes at the surface):

| Surface | Chief ray, 0 degrees (mm) | Chief ray, 0.5 degrees (mm) | Ray x, min to max (mm) | Ray y, min to max (mm) |
|---|---|---|---|---|
| 16, AC254-050-A on the way back | 6.4090, 3.7002 | 6.3952, 1.3237 | 5.3761 to 7.4164 | 0.3182 to 4.6620 |
| 22, AC254-150-A front | -5.2614, -3.0377 | -5.1725, -0.4295 | -7.3395 to -3.0713 | -5.0004 to 1.6055 |

What a mistake would look like:

| If | then |
|---|---|
| Zemax undoes the tilt exactly | the axes behind surface 12 are those behind surface 9, to rounding |
| the order flag were ignored | those axes are turned by 0.030 degrees, the way back stands up to 0.20 mm off, and the chief rays land at -4.413310, -2.550356 and -4.443651, -1.281730 mm: 2 µm off, and 1052 rays of 1261 get through, not 1054 (20 rings) |
| the tilt had the wrong sign | the chief ray of 0 degrees lands at +4.414, +2.549 mm |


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

`return_pass_check` says PASS on every line. Behind the tilted mirror every surface stands as without the tilt, to
5.7e-14 mm and 4.4e-16 in its axes, so the order flag 1 undoes the tilt as meant. The chief rays land at
(-4.414320, -2.548609) and (-4.443998, -1.279973) mm, as predicted.

Every row of the comparison is Match but the f-number (shown on the page as a different definition, not counted; by RayCrafter's own definition it matches, since raycrafter 20accdff finds the edge of a cut beam finely): RayCrafter's (40.79) is of the light that gets through, Zemax's
(37.49) of the 4 mm beam as set. The focal lengths agree.
