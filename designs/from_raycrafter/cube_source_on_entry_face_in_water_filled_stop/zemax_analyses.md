# Zemax analyses: A cage cube with the source plane on its entry face, the beams in water, filling a stop behind the lens

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run 2026-12-24 (the settings of the investigate round, at the end).

## The design

`cube_source_on_entry_face_in_water` with an 8 mm aperture 10 mm behind the AC254-100-A
(z = 87.3 mm) as the stop, which the fields fill: a Thorlabs DFM1/M cage cube with the source
plane on its entry face, beams of 550 nm at 0 and 2 degrees in water, the image 95 mm behind the
lens. The export sets the aperture as Float By Stop Size with real ray aiming. Rebuilt by
`uv run python -m evaluation_tools.from_raycrafter.source_plane_designs`.

## What is tested ([raycrafter #552](https://github.com/raycrafter-optical-design/raycrafter/issues/552))

A source plane on a face where the medium ends, with the stop behind the lens. The exported file
used to mark no source plane where there was no gap in front of the first element, so the import
put the beams at the lens, in air, without the cube's openings (1.28 mm off). Does Zemax image
the chief ray where the bench does, and does RayCrafter's import of the export (re-run by
`zmx_round_trip.py`) stop and place the same rays as Zemax?

## Run

On the Zemax PC, in `evaluation\evaluation_tools\from_zemax`:
`uv run make_zemax_reference.py cube_source_on_entry_face_in_water_filled_stop`. Then, on any
machine: `uv run python -m evaluation_tools.from_raycrafter.compare_zemax
cube_source_on_entry_face_in_water_filled_stop`.

## Expected (RayCrafter, pin 7d02fc04)

Chief ray at the image: 0 and 4.553122 mm at 0 and 2 degrees. Every ray of the filled stop gets
through (331 of 331 at Zemax's 10-ring grid); the import of the export gives the same chief ray
to 1e-15 mm. Optiland 0.7.1's trace of the export gives 4.553098 mm and stops the 60 rays of the
grid's outer ring at 2 degrees: they lie on the stop's rim, where rounding decides. The
`Round trip: rays stopped` row counts no ray on the rim and says how many there were in its note.

**Pass:** no `as_exported:` warning; the three `Round trip:` rows match (chief ray and ray
positions within 1e-6 mm of Zemax's, no ray inside the rim stopped by one program and not the
other), and the bench's own chief-ray row matches. **Fail:** a chief ray 1.28 mm off, or rays
inside the rim stopped by the cube's openings in one program only.

## Result (Zemax run of 2026-12-24)

**Pass.** Zemax images the 2 degree chief ray at 4.553122 mm, where the bench does, and RayCrafter's import of the export gives the same, to 2.2e-8 mm, with every ray through. The MTF rows Fail, and their cutoffs are Partial, cause not located (evaluation #275). The f-number (0.089 %) differs by definition: shown on the page as a different definition, not counted.

## Huygens MTF ([evaluation #260](https://github.com/raycrafter-optical-design/evaluation/issues/260), [raycrafter #567](https://github.com/raycrafter-optical-design/raycrafter/issues/567))

Zemax's Huygens MTF is the reference for RayCrafter's (it follows the reference sphere, raycrafter
#558). It is asked for on a 512 x 512 pupil and a 1.3 mm image window (512 x 2.5 um): light
outside the window raises the curve by about 0.4 / (cutoff x window), here under 0.0025. The wavefront map, FFT and Huygens PSF pupils are finer than in the first run too (evaluation #275).

RayCrafter (pin 7d02fc04), tangential then sagittal at three frequencies (cycles/mm), and its cutoff:

| field | | | | cutoff |
|---|---|---|---|---|
| 0 | 16.7: 0.043, 0.043 | 41.7: 0.005, 0.005 | 83.4: 0.001, 0.001 | 170.9 |
| 2 | 16.7: 0.032, 0.055 | 41.7: 0.014, 0.012 | 83.5: 0.007, 0.004 | 170.7 |

**Pass:** RayCrafter within 0.01 of Zemax's Huygens MTF at every frequency of every field, and the
cutoff within 1 %.

**Result, Zemax's run of 2026-12-24: passed** (OpticStudio's own output, no failed step, no warning).

| field | largest MTF difference | cutoff, Zemax and RayCrafter |
|---|---|---|
| 0 | 0.0057 | 170.65, 170.75 (0.06 %) |
| 2 | 0.0092 | 170.34, 170.50 (0.10 %) |

## Settings asked for in the investigate round ([evaluation #275](https://github.com/raycrafter-optical-design/evaluation/issues/275))

The Huygens MTF is asked for on a 1024 x 1024 pupil and a 1024 x 1024 image of 1.25 um pixels (was 512 x 512 of 2.5: the same
1.28 mm window) ([evaluation #275](https://github.com/raycrafter-optical-design/evaluation/issues/275), item 1; the 2 degree sagittal MTF is the row).

Prediction: if Zemax's Huygens MTF at 6.8 cycles/mm sagittal moves from 0.0505 towards 0.043 (the exact-pupil value from
Zemax's own Zernike fit), the cause is Zemax's sampling; if it stays, look elsewhere.

**Run 2026-12-24 17:38 (no failed step).** At 1024 x 1024 (pupil and image) Zemax's Huygens MTF at 2 degrees, sagittal, 6.62 cycles/mm falls from 0.0697 to 0.0677 and its value at 6.8 cycles/mm by about 0.0016
(0.0531 to 0.0516 between its samples), not towards the 0.043 predicted for the exact pupil: so Zemax's sampling is at most a small part of the difference, and "look elsewhere" applies ([evaluation #275](https://github.com/raycrafter-optical-design/evaluation/issues/275), item 1). The worst difference
of RayCrafter's MTF from Zemax's Huygens MTF falls from 0.0092 to 0.0078, still Partial.
