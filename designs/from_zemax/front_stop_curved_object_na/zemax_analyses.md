# Zemax analyses: a curved front stop, an object-space NA of 0.3, real aiming

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-25 (the result is at the end). This is a probe, not a lens: no page is built for it (no
`design.json`), and nothing is scored.

## The design

A singlet whose curved front (R = 30 mm) is the stop, `OBNA 0.3`, the object 40 mm away:
10 mm of N-BK7, the back R = -30 mm, both faces clear to 16 mm, 550 nm, real ray aiming
(`RAIM 0 2`), object points 0, 2 and 4 mm high. The file is written by
`python -m evaluation_tools.from_zemax.front_stop_fill --write`, not by RayCrafter. The image is not at a focus: nothing is judged there.

## What is tested ([raycrafter #572](https://github.com/raycrafter-optical-design/raycrafter/issues/572))

With real aiming Zemax fills a curved front stop to the real on-axis marginal ray's height when the aperture is an
entrance pupil diameter (`US02158507-1`, object at 300 mm). An object-space NA is the sine of that ray, so which height
Zemax fills was left open: before this run RayCrafter's import left such a stop unfilled, as Zemax does with aiming off. At that run's NA
of 0.0034 the heights differ by 6e-6 mm; here by 1 mm.

## What is read

`surfaces.csv`, **surface 1** (the stop): `y_min_mm` and `y_max_mm`, how far the pupil's rim rays reach on it at each
field, in two systems: `own_fields/` (the file, real aiming) and `finite_object/object_40mm_aiming_off/` (the same,
its object distance set to the value it has, aiming off; the step reads Zemax's status and traces five rays after the
change). `fields.csv` has Zemax's entrance pupil diameter.

## Expected

Rim rays on the stop, lowest / highest y (mm). Worked out from the lens alone; Optiland 0.7.1's real aiming and RayCrafter
dev 172688ac (this file, aiming on and off) give the same to 1e-6 mm for the answers they stand for.

| If Zemax's real aiming | 0 mm | 2 mm | 4 mm |
|---|---|---|---|
| `REAL`: fills the real marginal height | -13.6054 / +13.6054 | -13.6054 / +13.6054 | -13.6054 / +13.6054 |
| `PARAXIAL`: fills the paraxial height | -12.5794 / +12.5794 | -12.5794 / +12.5794 | -12.5794 / +12.5794 |
| `UNFILLED`: as aiming off (RayCrafter before this run) | -13.6054 / +13.6054 | -13.8061 / +13.4172 | -14.0210 / +13.2400 |

Prediction: `REAL`. Zemax's entrance pupil diameter: 25.1588 mm (2 x 40 mm x tan(asin 0.3)).

**Decide** with `uv run python -m evaluation_tools.from_zemax.front_stop_fill` (no Zemax): every field within 1e-3 mm of one
answer. **A valid run** has no failed step, `status` empty or "Okay" in both `system.json`, 469 rays on surface 1 at each
field, and `UNFILLED` with aiming off. Otherwise the aiming-on numbers say nothing.

**REAL:** RayCrafter's import should fill an object NA too, as it does an entrance pupil. **UNFILLED:** the import is
right as it is; the note on the file should say so. **PARAXIAL:** the import should fill to the paraxial height for an NA.
**none:** read the numbers and the entrance pupil (24.0 mm would be the sine taken as the slope); the case stays open.

## Result, Zemax's run of 2026-12-25: `REAL`

A valid run (no failed step, status "Okay" (empty), 469 rays at each field, aiming off as expected). With real aiming the rim rays land at
-13.605438 / +13.605438 mm at all three fields, within 1e-6 mm of `REAL`; with aiming off, on the `UNFILLED` row. The
entrance pupil is 25.1588 mm, as predicted. So Zemax fills the real marginal ray's height for an object NA too.
RayCrafter's import has done the same since (raycrafter #572): its rim rays land at +-13.605436 mm at every field.
