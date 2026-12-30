# Zemax analyses: a polariser at 30 degrees

What Zemax is asked for and why ([raycrafter #623](https://github.com/raycrafter-optical-design/raycrafter/issues/623)). The
settings are in `zemax_analyses.json`. A person runs `evaluation_tools/from_zemax/run_zemax_session.py` (`RUN_ZEMAX.md`
beside it). Nothing is set by hand. The step `polarisation` (`zemax_polarisation.py`) did the tracing.

## The design

A Thorlabs AC254-100-A focusing a 5 mm beam of 633 nm light, and in its focusing beam a linear polariser that passes light at 30 degrees from x.
Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.polarisation_designs`; `export_zmx` writes the `.zmx`.

The export writes the part as its plate of glass. The step puts Zemax's Jones Matrix surface in front of it, with the matrix
worked out from the part's axis and retardance (or extinction ratio), not taken from RayCrafter. So this checks RayCrafter's
axes, arithmetic and shares, not whether a real plate behaves so.

## Expected (RayCrafter, pin f5b170a9; written before any run)

Angles are from x towards y, along the central ray. 75 % of light at 0 degrees and 25 % of light at 90 degrees is left, linear at 30 degrees.

## Pass

`uv run python -m evaluation_tools.from_raycrafter.polarisation_check` says PASS on every row it judges: light left within 0.1
percentage points, angle within 0.1 degrees, ratio of the ellipse's axes within 0.001, the same hand.

## Result (Zemax run of 2026-12-30)

PASS on every row judged. 75.000 % and 25.000 % are left. The angles are 29.990 and 30.031 degrees: Zemax adds the polariser's leak (1 part in 10 million) in step, RayCrafter out of step.
