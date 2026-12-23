# Zemax analyses: two folds in water

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it); this design is picked up
by `--pending`. Nothing is set by hand in OpticStudio, and the script needed no new step.

## The design

A Thorlabs AC254-100-A achromat under a 10 mm collimated beam of 550 nm light at 0 and 2 degrees. Water fills the space
from its back face to the image. Two round 25.4 mm mirrors stand in it: at z = 130 mm, 45 degrees incidence, turning
the light up, and at z = 160 mm, 30 degrees incidence, turning it towards +x and down. The image is at z = 280.4 mm
along the light.
Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.liquid_and_curved_image_designs`;
`export_zmx` writes the `.zmx`.

## What is tested ([raycrafter #201](https://github.com/raycrafter-optical-design/raycrafter/issues/201))

The export of fold mirrors that stand in a medium: the water has to be on both sides of each mirror and through its
coordinate breaks. If it were lost behind a mirror, the light would focus elsewhere and the off-axis height would change.

## Expected (RayCrafter, pin 5f36829)

| Field | Chief ray height at the image | RMS spot radius (20 rings) |
|---|---|---|
| 0 degrees | 0.000000 mm | 2.4499 µm |
| 2 degrees | 4.684473 mm | 5.7155 µm |

In space the light meets the mirrors at (0, 0, 130) and (0, 30, 130) mm and the image at (104.2695, -30.2, 130) mm
(z = 0 is 100 mm in front of the lens; x, y and z as in Zemax's global coordinates but for the origin).

## Pass

The file opens without an error, both mirrors sit where RayCrafter puts them, the chief ray's height is within 1 µm
and the RMS spot radius within 1 % for each field. Behind the folds the height may be along another axis or have the
other sign.
