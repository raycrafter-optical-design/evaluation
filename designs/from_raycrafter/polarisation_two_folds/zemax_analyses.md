# Zemax analyses: two fold mirrors out of one plane, in polarised light

What Zemax is asked for and why ([raycrafter #623](https://github.com/raycrafter-optical-design/raycrafter/issues/623)). The
settings are in `zemax_analyses.json`. A person runs `evaluation_tools/from_zemax/run_zemax_session.py` (`RUN_ZEMAX.md`
beside it). Nothing is set by hand. The step `polarisation` (`zemax_polarisation.py`) did the tracing.

## The design

A Thorlabs AC254-100-A focusing a 5 mm beam of 633 nm light, and in its focusing beam a mirror that turns the light to +y and, 30 mm on, one that turns it to +x.
Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.polarisation_designs`; `export_zmx` writes the `.zmx`.

The mirrors are traced as exported (without a coating, which Zemax takes as aluminium: shown, not judged) and with Zemax's
simple ideal coating `I.0000001`, which reflects all but a ten-millionth. What phase that coating gives s and p is not in
Zemax's help; light at 30 degrees shows it, and light at 0 and 90 degrees does not depend on it.

## Expected (RayCrafter, pin f5b170a9; written before any run)

Angles are from x towards y, along the central ray. In RayCrafter's axes, which are mirrored at each fold, the light keeps its angle: in space, light along x stays along x behind the first mirror and goes along -z or +z behind the second. All of it is left.

## Pass

`uv run python -m evaluation_tools.from_raycrafter.polarisation_check` says PASS on every row it judges: light left within 0.1
percentage points, angle within 0.1 degrees, ratio of the ellipse's axes within 0.001, the same hand.

## Result (Zemax run of 2026-12-30)

PASS on every row judged. With the ideal coating every angle is RayCrafter's behind both mirrors, light at 30 degrees included: that coating adds no phase between s and p. Without a coating, Zemax's aluminium makes light at 30 degrees slightly elliptical behind the first mirror (1 : 0.085, 29.27 degrees); the second mirror, at right angles to it, undoes that.
