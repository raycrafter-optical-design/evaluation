# Zemax analyses: Collimated beams that start in water

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

Thorlabs' ACT508-200-A, with the source plane 40 mm in front of it and water filling that gap, under
collimated beams 10 mm across at 550 nm, at 0, 2 and 4 degrees. The angles are angles in the water.
The image, in air, is at RayCrafter's best focus (z = 575.817 mm; the water in front of the lens
weakens its first face). Rebuilt by
`uv run python -m evaluation_tools.from_raycrafter.source_medium_designs`.

## What is tested ([raycrafter #489](https://github.com/raycrafter-optical-design/raycrafter/issues/489))

The export writes the water as a model glass on the object surface (surface 0, at infinity) and on
the stop surface at the source plane, with the field angles as they are. That is right only if
Zemax's field angles are angles in object space, in the object's medium, as a RayCrafter beam's angle
is in the source medium. Optiland reads the file that way and gives RayCrafter's chief rays to 2e-5 mm.
Load ZMX now reads such a file back with the water at the source (#489). Before, it put any object at
infinity in air, which bends the same angles differently.

## Expected

RayCrafter's chief ray at the image: 0, 24.554922 and 49.196385 mm at 0, 2 and 4 degrees.

**Pass:** no `as_exported:` warning; each chief ray within 1e-4 mm of RayCrafter's. **Fail:** chief
rays near 16.073931 and 32.130272 mm, which is what the same angles give in air: Zemax would then be
taking the field angles in air, and RayCrafter's export and import would both need changing.
