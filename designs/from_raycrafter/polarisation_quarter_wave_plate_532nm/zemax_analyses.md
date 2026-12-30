# Zemax analyses: a 633 nm quarter-wave plate in light of 532 nm

What Zemax is asked for and why ([raycrafter #623](https://github.com/raycrafter-optical-design/raycrafter/issues/623)). The
settings are in `zemax_analyses.json`. A person runs `evaluation_tools/from_zemax/run_zemax_session.py` (`RUN_ZEMAX.md`
beside it). Nothing is set by hand. The step `polarisation` (`zemax_polarisation.py`) did the tracing.

## The design

A Thorlabs AC254-100-A focusing a 5 mm beam of 532 nm light, and in its focusing beam a quarter-wave plate for 633 nm, its fast axis at 45 degrees, in light of 532 nm.
Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.polarisation_designs`; `export_zmx` writes the `.zmx`.

The export writes the part as its plate of glass. The step puts Zemax's Jones Matrix surface in front of it, with the matrix
worked out from the part's axis and retardance (or extinction ratio), not taken from RayCrafter. So this checks RayCrafter's
axes, arithmetic and shares, not whether a real plate behaves so.

## Expected (RayCrafter, pin f5b170a9; written before any run)

Angles are from x towards y, along the central ray. The plate delays by 0.2975 waves here, so light at 0 or 90 degrees becomes elliptical, axes 1 : 0.74. All of it is left.

## Pass

`uv run python -m evaluation_tools.from_raycrafter.polarisation_check` says PASS on every row it judges: light left within 0.1
percentage points, angle within 0.1 degrees, ratio of the ellipse's axes within 0.001, the same hand.

## Result (Zemax run of 2026-12-30)

PASS on every row judged. Every number is RayCrafter's to the last digit printed (axes 1 : 0.7388).
