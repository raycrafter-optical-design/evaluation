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
