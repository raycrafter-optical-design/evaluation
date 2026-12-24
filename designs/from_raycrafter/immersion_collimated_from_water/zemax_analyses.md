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

## Huygens MTF ([evaluation #260](https://github.com/raycrafter-optical-design/evaluation/issues/260), [raycrafter #567](https://github.com/raycrafter-optical-design/raycrafter/issues/567))

Zemax's Huygens MTF is the reference for RayCrafter's (it follows the reference sphere, raycrafter
#558). It is asked for on a 512 x 512 pupil and a 5.1 mm image window (512 x 10 um): light
outside the window raises the curve by about 0.4 / (cutoff x window), here under 0.0025.

RayCrafter (pin 7d02fc04), tangential then sagittal at three frequencies (cycles/mm), and its cutoff:

| field | | | | cutoff |
|---|---|---|---|---|
| 0 | 3.4: 0.773, 0.773 | 8.5: 0.266, 0.266 | 17: 0.008, 0.008 | 34.5 |
| 2 | 3.4: 0.862, 0.814 | 8.5: 0.504, 0.366 | 17.1: 0.152, 0.059 | 34.5 |
| 4 | 3.4: 0.903, 0.905 | 8.6: 0.641, 0.646 | 17.2: 0.264, 0.268 | 34.4 |

**Pass:** RayCrafter within 0.01 of Zemax's Huygens MTF at every frequency of every field, and the
cutoff within 1 %.

**Result, Zemax's run of 2026-12-24: passed** (OpticStudio's own output, no failed step, no warning).

| field | largest MTF difference | cutoff, Zemax and RayCrafter |
|---|---|---|
| 0 | 0.0016 | 34.36, 34.41 (0.13 %) |
| 2 | 0.0015 | 34.34, 34.37 (0.10 %) |
| 4 | 0.0008 | 34.25, 34.29 (0.13 %) |

## Settings asked for in the investigate round ([evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288))

The Huygens PSF is asked for on a 256 x 256 pupil (was 128 x 128); the Huygens MTF has its own grid and is unchanged
([evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288)). It needs no new step.

Prediction (on-axis Huygens Strehl, now 0.2616 at S_128): **0.2563 if Zemax's Huygens integral is planar, 0.2451 if
spherical**. RayCrafter's sphere Strehl stands either way (it agrees with the value converged from Zemax's own OPD).

**Run 2026-12-24 17:54 (no failed step).** Zemax's on-axis Huygens Strehl ratio on a 256 x 256 pupil is **0.256** (0.262 at 128 x 128): the **0.2563** predicted if Zemax's integral is planar, not the 0.2451 if spherical ([evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288)).
RayCrafter's 0.2412 is 0.0148 below it, and the row is Partial (it read unsure at 0.0208: Zemax's own Strehl numbers no longer differ by more than S on axis; at 4 degrees they still do).
**This run, with Zemax's Auto integral, is the reference** (`Zemax_reference_output/`): it was set aside for the test below and restored on 2026-12-24 by the operator's decision.

## Test run: Zemax's Huygens integral forced to spherical ([evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288))

A diagnostic test, not the reference: it is kept as #288 evidence in `superseded/2026-12-24_huygens_integral_test/Zemax_reference_output/`, and the settings are back to
the Auto run above (no `huygens_integral`, Huygens pupil 256 x 256). The test had `sampling.huygens_integral` set to
`ForceSpherical` (set through Zemax on every load, read back, and Zemax's own status checked: `make_zemax_reference.py`,
`zemax_variants.set_huygens_integral`), with the Huygens PSF's pupil at 128 x 128, so that the only change from the Auto
run at 128 x 128 (0.2616, in `superseded/2026-12-24_settings_changed/`) was the integral.

Prediction (on-axis Huygens Strehl): **0.2504** if Zemax's Auto is its planar integral here. If it stays near 0.262,
the planar finding of #288 is wrong. (For later: spherical at 1024 x 1024 should give 0.2408.) RayCrafter's sphere
Strehl stands either way: it matches the value converged from Zemax's own OPD.

**Test run 2026-12-24 19:17 (no failed step, no warning; `system.json` reads the integral back as Spherical).** Zemax's on-axis Huygens
Strehl ratio on the 128 x 128 pupil is **0.250**: the **0.2504** predicted for the spherical integral, and not the 0.262 of Auto
(0.256 at 256 x 256), which is therefore the planar integral here ([evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288)). RayCrafter's 0.2412 is 0.0088 below it
(0.0148 below the Auto 0.256 of the reference): the rest is Zemax's pupil grid (rim, [evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288) and evaluation #287), which RayCrafter does not have.
Not scored: the page compares RayCrafter with the Auto run (Strehl ratio Partial, 0.0148).
