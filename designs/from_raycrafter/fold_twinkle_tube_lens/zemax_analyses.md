# Zemax analyses: TWINKLE tube lens, exported by RayCrafter

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

The TWINKLE tube lens imported into RayCrafter with its fold mirror and curved image and exported again: 0, 0.5 and 1 degree at 920 nm.

## What is tested ([raycrafter #159](https://github.com/raycrafter-optical-design/raycrafter/issues/159))

A fold out of the side plane and a curved image, read and written again by RayCrafter. The mirror clips the beam off axis.
