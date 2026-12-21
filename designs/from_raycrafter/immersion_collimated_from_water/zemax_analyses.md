# Zemax analyses: Collimated beams that start in water

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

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
is in the source medium. Optiland reads the file that way too: its chief rays are within 4e-4 mm of
RayCrafter's, the difference coming from its index for the model glass (7e-6 lower at 550 nm; Zemax's
matched RayCrafter's to 4e-9 in `immersion_ideal_lens_into_water`).
Load ZMX now reads such a file back with the water at the source (#489). Before, it put any object at
infinity in air, which bends the same angles differently.

## Expected

RayCrafter's chief ray at the image: 0, 24.554922 and 49.196385 mm at 0, 2 and 4 degrees.

**Pass:** no `as_exported:` warning; each chief ray within 1e-4 mm of RayCrafter's. **Fail:** chief
rays near 18.391190 and 36.808860 mm. Zemax would then be taking the field angles as angles in air,
refracted into the water (1.498 and 2.996 degrees there), and RayCrafter's export and import would both
need changing. (The same angles with the whole gap in air, the bench RayCrafter's import made of this
file before #489, give 16.073931 and 32.130272 mm; Zemax cannot give those, since the file puts the
water on surface 1 as well.)

## Result (Zemax run of 2026-12-21)

A pass for #489: no warning, and the chief rays at the image are 24.5549218 and 49.1963847 mm,
RayCrafter's to 2e-7 mm. Every row matches but the Strehl ratio, which is unsure: Zemax's Huygens
PSF and its wavefront map disagree by more than RayCrafter's value differs from either.
