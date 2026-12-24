# Zemax analyses: A cage cube with the source plane on its entry face, the beams in water

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

A Thorlabs DFM1/M cage cube with no insert, its entry face at z = 10 mm, and the source plane on
that face. Collimated beams 5 mm across at 550 nm, at 0 and 2 degrees, start in water: the angles
are angles in the water, and the water ends at the cube's entry face. A Thorlabs AC254-100-A
behind the cube, the image 95 mm behind the lens (z = 172.3 mm). Rebuilt by
`uv run python -m evaluation_tools.from_raycrafter.source_plane_designs`.

## What is tested ([raycrafter #552](https://github.com/raycrafter-optical-design/raycrafter/issues/552))

A source plane on a face where the medium the beams start in ends. Save ZMX writes the object in
water (a model glass) and a stop surface in water at the source plane, with no gap in front of
the cube. RayCrafter's import read that file back with the beams in air (the 2 degree chief ray
at 3.46 mm, not 4.62 mm); it now puts the source plane 1e-6 mm in front of the face, in the
water. Two questions: does Zemax image the chief ray where the bench does, and does RayCrafter's
import of the exported file (the fixed operation, re-run by `zmx_round_trip.py`) stop and place
the same rays as Zemax?

## Run

On the Zemax PC, in `evaluation\evaluation_tools\from_zemax`:
`uv run make_zemax_reference.py cube_source_on_entry_face_in_water`. Then, on any machine:
`uv run python -m evaluation_tools.from_raycrafter.compare_zemax cube_source_on_entry_face_in_water`.

## Expected (RayCrafter, pin 7d02fc04)

Chief ray at the image: 0 and 4.616149 mm at 0 and 2 degrees. Every ray gets through: 127 of 127
on the bench, 331 of 331 at Zemax's 10-ring grid. The import of the exported file gives the same
chief rays (4.616149376 mm) and the same rays to 7e-10 mm. Optiland 0.7.1's trace of the export
gives 4.616125 mm (its index for the water's model glass is a little off, as in
`immersion_collimated_from_water`).

**Pass:** no `as_exported:` warning; the three `Round trip:` rows match (chief ray and ray
positions within 1e-6 mm of Zemax's, no ray stopped by one program and not the other), and the
bench's own chief-ray row matches. **Fail:** a chief ray near 3.46 mm (the beams in air) would mean
Zemax reads the file as the old import did, and the export would need changing.

## Result (Zemax run of 2026-12-24)

**Pass.** Zemax images the 2 degree chief ray at 4.616149 mm, where the bench does, so the beams start in water. RayCrafter's import of the export gives the same, to 1.4e-8 mm (water is written as a model glass), and every ray of Zemax's 331 gets through in Zemax, on the bench and in the import. The MTF and Strehl ratio rows are Partial, cause not located (evaluation #275).

## Huygens MTF ([evaluation #260](https://github.com/raycrafter-optical-design/evaluation/issues/260), [raycrafter #567](https://github.com/raycrafter-optical-design/raycrafter/issues/567))

Zemax's Huygens MTF is the reference for RayCrafter's (it follows the reference sphere, raycrafter
#558). It is asked for on a 512 x 512 pupil and a 2 mm image window (512 x 4 um): light
outside the window raises the curve by about 0.4 / (cutoff x window), here under 0.0025. The wavefront map, FFT and Huygens PSF pupils are finer than in the first run too (evaluation #275).

RayCrafter (pin 7d02fc04), tangential then sagittal at three frequencies (cycles/mm), and its cutoff:

| field | | | | cutoff |
|---|---|---|---|---|
| 0 | 9.1: 0.283, 0.283 | 22.7: 0.069, 0.069 | 45.4: 0.018, 0.018 | 91.6 |
| 2 | 9.1: 0.429, 0.348 | 22.8: 0.069, 0.079 | 45.7: 0.020, 0.003 | 92 |

**Pass:** RayCrafter within 0.01 of Zemax's Huygens MTF at every frequency of every field, and the
cutoff within 1 %.

**Result, Zemax's run of 2026-12-24: passed** (OpticStudio's own output, no failed step, no warning).

| field | largest MTF difference | cutoff, Zemax and RayCrafter |
|---|---|---|
| 0 | 0.0030 | 91.47, 91.53 (0.06 %) |
| 2 | 0.0031 | 91.83, 91.88 (0.05 %) |
