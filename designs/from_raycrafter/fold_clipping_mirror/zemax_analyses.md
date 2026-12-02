# Zemax analyses: A mirror that clips the beam

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Two Thorlabs AC254-100-A with a 4 mm beam at 555 nm, 0 and 2 degrees, and an elliptical mirror too small for the 2 degree beam.

## What is tested ([raycrafter #159](https://github.com/raycrafter-optical-design/raycrafter/issues/159))

RayCrafter's ZMX export of a folded design (coordinate breaks, mirror and outline): Zemax must trace it to the same rays. Here the mirror blocks part of one beam: the same rays must get through.
