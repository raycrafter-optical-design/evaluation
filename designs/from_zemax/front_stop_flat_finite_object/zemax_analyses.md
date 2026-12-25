# Zemax analyses: a flat front stop, a finite object, real aiming

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not run yet. This is a probe, not a lens: no page is built for it (no
`design.json`), and nothing is scored.

## The design

A plano-convex singlet whose flat front is the stop, `ENPD 10`, the object 40 mm away:
10 mm of N-BK7, the back R = -30 mm, both faces clear to 16 mm, 550 nm, real ray aiming
(`RAIM 0 2`), object points 0, 2 and 4 mm high. The file is written by
`python -m evaluation_tools.from_zemax.front_stop_fill --write`, not by RayCrafter. The image is not at a focus: nothing is judged there.

## What is tested ([raycrafter #572](https://github.com/raycrafter-optical-design/raycrafter/issues/572))

RayCrafter's import leaves a flat front stop unfilled and tells the user that real aiming "makes no difference here",
as the stop and the plane of its vertex are one. No run has shown that Zemax agrees for a finite object.

## What is read

`surfaces.csv`, **surface 1** (the stop): `y_min_mm` and `y_max_mm`, how far the pupil's rim rays reach on it at each
field, in two systems: `own_fields/` (the file, real aiming) and `finite_object/object_40mm_aiming_off/` (the same,
its object distance set to the value it has, aiming off; the step reads Zemax's status and traces five rays after the
change). `fields.csv` has Zemax's entrance pupil diameter.

## Expected

Rim rays on the stop, lowest / highest y (mm). Worked out from the lens alone; Optiland 0.7.1's real aiming and RayCrafter
dev 172688ac (this file, aiming on and off) give the same to 1e-6 mm for the answers they stand for.

| Zemax's aiming | 0 mm | 2 mm | 4 mm |
|---|---|---|---|
| real, and off | -5.0000 / +5.0000 | -5.0000 / +5.0000 | -5.0000 / +5.0000 |

**Decide** with `uv run python -m evaluation_tools.from_zemax.front_stop_fill` (no Zemax): every field within 1e-3 mm of one
answer. **A valid run** has no failed step, `status` empty or "Okay" in both `system.json`, 469 rays on surface 1 at each
field, and `SAME` with aiming off. Otherwise the aiming-on numbers say nothing.

**Pass:** `SAME` with aiming on and off: nothing to change, and the note stands. **none** with aiming on and `SAME` with it
off: Zemax's aiming does change a flat front, the note is wrong, and raycrafter #572 is reopened with these numbers.
