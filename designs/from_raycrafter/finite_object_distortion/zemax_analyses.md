# Zemax analyses: Distortion of a finite object

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Two Thorlabs achromats imaging a finite object 95 mm away (object-space NA 0.05, 555 nm), object heights 0 to 5 mm.

## What is tested ([raycrafter #69](https://github.com/raycrafter-optical-design/raycrafter/issues/69))

The distortion of a finite object, where RayCrafter and Optiland's default (f-tan) disagree by almost a factor of two. Chief-ray heights, the distortion curve and the grid.
