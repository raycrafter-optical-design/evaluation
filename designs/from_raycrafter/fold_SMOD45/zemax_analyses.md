# Zemax analyses: SMOD4.5 folded, exported by RayCrafter

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

SMOD4.5 imported into RayCrafter with its fold mirror and exported again: five angles at 850 nm. The ideal objective is widened to 50 mm.

## What is tested ([raycrafter #159](https://github.com/raycrafter-optical-design/raycrafter/issues/159))

A folded Zemax file read and written again by RayCrafter. The design as authored is on the SMOD4.5 page.
