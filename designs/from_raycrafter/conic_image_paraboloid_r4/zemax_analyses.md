# Zemax analyses: a paraboloid with an r^4 term as the image surface

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it); this design is picked up
by `--pending`. Nothing is set by hand in OpticStudio, and the script needed no new step.

## The design

A Thorlabs AC254-100-A achromat in air under a 10 mm collimated beam of 587.6 nm light at 0, 5 and 10 degrees. The image
surface's vertex is 97 mm behind the lens. It has R = -40 mm, a conic constant of -1 and an r^4 term of -2e-6 per mm^3
(r^2 term 0): sag = -r^2 / 80 - 2e-6 r^4.
Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.liquid_and_curved_image_designs`;
`export_zmx` writes the `.zmx`.

## What is tested ([raycrafter #195](https://github.com/raycrafter-optical-design/raycrafter/issues/195))

The export of a conic and aspheric image surface, written as an `EVENASPH`. RayCrafter's comparison of the prescription
reads the image's radius only, so the conic and the r^4 term are shown by where the chief rays land.

## Expected (RayCrafter, pin 5f36829)

| Field | Chief ray height, y | Sag there, z | RMS spot radius (20 rings) |
|---|---|---|---|
| 0 degrees | 0.000000 mm | 0.000000 mm | 4.7081 µm |
| 5 degrees | 8.656909 mm | -0.948008 mm | 13.3425 µm |
| 10 degrees | 16.946449 mm | -3.754724 mm | 50.1003 µm |

At 10 degrees a term that did not reach the file shows as y = 16.973174 mm (no r^4 term), 16.918085 mm (no conic) or
17.599664 mm (a flat image).

## Pass

The file opens without an error, the chief ray's height is within 1e-5 mm, and the RMS spot radius is within 0.5 %, for
each field.
