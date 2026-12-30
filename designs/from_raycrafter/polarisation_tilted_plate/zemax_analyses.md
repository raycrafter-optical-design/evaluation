# Zemax analyses: an uncoated plate turned 45 degrees, in polarised light

What Zemax is asked for and why ([raycrafter #623](https://github.com/raycrafter-optical-design/raycrafter/issues/623)). The
settings are in `zemax_analyses.json`. A person runs `evaluation_tools/from_zemax/run_zemax_session.py` (`RUN_ZEMAX.md`
beside it). Nothing is set by hand. The step `polarisation` (`zemax_polarisation.py`) is new and not yet run in Zemax.

## The design

A Thorlabs AC254-100-A focusing a 5 mm beam of 633 nm light, and in its focusing beam a 2 mm uncoated N-BK7 plate turned 45 degrees about x.
Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.polarisation_designs`; `export_zmx` writes the `.zmx`.

## Expected (RayCrafter, pin f5b170a9; written before any run)

Angles are from x towards y, along the central ray. RayCrafter leaves light at 45 degrees as it is. By Fresnel's formulas it turns towards p, to about 48 degrees. **This difference is known and is not a fail**; Zemax is judged against the formulas.

## Pass

`uv run python -m evaluation_tools.from_raycrafter.polarisation_check` says PASS on every row it judges: light left within 0.1
percentage points, angle within 0.1 degrees, ratio of the ellipse's axes within 0.001, the same hand.
