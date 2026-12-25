# Zemax analyses: a curved front stop, an image-space F/# and a finite object, real aiming

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-25 (the result is at the end). This is a probe, not a lens: no page is built for it (no
`design.json`), and nothing is scored.

## The design

A singlet whose curved front (R = 30 mm) is the stop, `FNUM 2 0` (image-space F/#), the object 100 mm away:
10 mm of N-BK7, the back R = -30 mm, both faces clear to 16 mm, 550 nm, real ray aiming
(`RAIM 0 2`), object points 0, 5 and 10 mm high. The file is written by
`python -m evaluation_tools.from_zemax.front_stop_fill --write`, not by RayCrafter. The image is not at a focus: nothing is judged there.

## What is tested ([raycrafter #572](https://github.com/raycrafter-optical-design/raycrafter/issues/572))

RayCrafter's import fills this stop to the real marginal ray's height, for the entrance pupil the F/# gives at infinite
conjugates (focal length 30.674 mm / 2 = 15.337 mm across). It was copied from an entrance pupil's run: no Zemax run has
an F/# with a finite object. Two things may differ: what the aiming fills, and which pupil Zemax makes of the F/#.

## What is read

`surfaces.csv`, **surface 1** (the stop): `y_min_mm` and `y_max_mm`, how far the pupil's rim rays reach on it at each
field, in two systems: `own_fields/` (the file, real aiming) and `finite_object/object_100mm_aiming_off/` (the same,
its object distance set to the value it has, aiming off; the step reads Zemax's status and traces five rays after the
change). `fields.csv` has Zemax's entrance pupil diameter.

## Expected

Rim rays on the stop, lowest / highest y (mm). Worked out from the lens alone; Optiland 0.7.1's real aiming and RayCrafter
dev 172688ac (this file, aiming on and off) give the same to 1e-6 mm for the answers they stand for.

| If Zemax's real aiming | 0 mm | 5 mm | 10 mm |
|---|---|---|---|
| `REAL`: fills the real marginal height (RayCrafter dev) | -7.7465 / +7.7465 | -7.7465 / +7.7465 | -7.7465 / +7.7465 |
| `PARAXIAL`: fills the paraxial height | -7.6685 / +7.6685 | -7.6685 / +7.6685 | -7.6685 / +7.6685 |
| `UNFILLED`: as aiming off | -7.7465 / +7.7465 | -7.7992 / +7.6953 | -7.8534 / +7.6454 |
| `WORKING`: the F/# taken at the finite conjugate | -10.7406 / +10.7406 | -10.7406 / +10.7406 | -10.7406 / +10.7406 |

Prediction: `REAL`, and an entrance pupil diameter of 15.3370 mm (21.06 mm if `WORKING`).

**Decide** with `uv run python -m evaluation_tools.from_zemax.front_stop_fill` (no Zemax): every field within 1e-3 mm of one
answer. **A valid run** has no failed step, `status` empty or "Okay" in both `system.json`, 469 rays on surface 1 at each
field, and `UNFILLED` with aiming off. Otherwise the aiming-on numbers say nothing.

**REAL (pass):** RayCrafter dev is right; nothing to change. **UNFILLED** or **PARAXIAL:** the import's rule must not be used
for an F/# (raycrafter #572). **WORKING:** RayCrafter and Optiland give a file with an F/# and a finite object too
narrow a pupil: a new issue, for both; aiming off then reads `none`, as its answer here has the infinite-conjugate pupil.

## Result, Zemax's run of 2026-12-25: `REAL`

A valid run (no failed step, status "Okay" (empty), 469 rays at each field, aiming off as expected). With real aiming the rim rays land at
-7.746530 / +7.746530 mm at all three fields, within 1e-6 mm of `REAL`; with aiming off, on the `UNFILLED` row. The
entrance pupil is 15.3370 mm: Zemax takes the F/# at infinite conjugates. RayCrafter dev fills this stop the same way; nothing to
change.
