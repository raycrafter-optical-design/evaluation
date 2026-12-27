# Zemax analyses: An aperture in front of the source plane clipping tilted beams

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run 2026-12-24 (the settings of the investigate round, at the end).

## The design

A 3 mm aperture at z = 12 mm, the source plane 8 mm behind it (z = 20 mm) and a Thorlabs
AC254-100-A at z = 40 mm, under collimated beams 4 mm across of 550 nm light at 0, 4 and 8
degrees, all in air; the image at RayCrafter's best focus (z = 141.370 mm). The aperture narrows
every beam, and cuts the 8 degree one on its side too (that beam is 1.12 mm off the axis at the
aperture, so its chief ray still gets through). Rebuilt by
`uv run python -m evaluation_tools.from_raycrafter.source_plane_designs`.

## What is tested ([raycrafter #552](https://github.com/raycrafter-optical-design/raycrafter/issues/552))

An aperture in front of the source plane (from #561's review). The bench clips the rays carried
back to it; Zemax clips them coming from the object. RayCrafter's import used to leave such an
aperture out, so every ray got through; it now keeps it in front of the source plane. Does Zemax
stop the same rays as the bench, and does RayCrafter's import of the export (re-run by
`zmx_round_trip.py`) stop the same rays as Zemax and land them in the same places?

## Run

On the Zemax PC, in `evaluation\evaluation_tools\from_zemax`:
`uv run make_zemax_reference.py aperture_in_front_of_source_tilted_beams`. Then, on any machine:
`uv run python -m evaluation_tools.from_raycrafter.compare_zemax
aperture_in_front_of_source_tilted_beams`.

## Expected (RayCrafter, pin 7d02fc04)

| Field | Chief ray at the image | Rays through, 10-ring grid (331) | Rays through, bench (127) |
|---|---|---|---|
| 0 deg | 0 mm | 169 | 61 |
| 4 deg | 6.857907 mm | 168 | 61 |
| 8 deg | 13.705229 mm | 138 | 50 |

The import of the export gives the same chief rays and stops the same 331-point rays; Optiland
0.7.1's trace of the export does too, to 1e-9 mm.

**Pass:** no `as_exported:` warning; the three `Round trip:` rows match (chief ray and ray
positions within 1e-6 mm of Zemax's, no ray stopped by one program and not the other), and so do
the bench's own chief-ray and stopped-rays rows. **Fail:** every ray through (331 per field) would
mean Zemax ignores a surface in front of the stop surface, and the export would need changing.

## Result (Zemax run of 2026-12-24)

**Pass.** Zemax lets 169, 168 and 138 of its 331 rays through at 0, 4 and 8 degrees. The bench and RayCrafter's import of the export stop the same rays, and the others land within 2e-14 mm of Zemax's. The f-number differs by definition (shown on the page as a different definition, not counted): RayCrafter's is that of the 3 mm the aperture lets through, f/33.35, Zemax's that of its 4 mm entrance pupil, f/25.01. The MTF and Strehl ratio rows are Partial, cause not located (evaluation #275).

## Huygens MTF ([evaluation #260](https://github.com/raycrafter-optical-design/evaluation/issues/260), [raycrafter #567](https://github.com/raycrafter-optical-design/raycrafter/issues/567))

Zemax's Huygens MTF is the reference for RayCrafter's (it follows the reference sphere, raycrafter
#558). It is asked for on a 512 x 512 pupil and a 4.1 mm image window (512 x 8 um): light
outside the window raises the curve by about 0.4 / (cutoff x window), here under 0.0025. The wavefront map, FFT and Huygens PSF pupils are finer than in the first run too (evaluation #275).

RayCrafter (pin 7d02fc04), tangential then sagittal at three frequencies (cycles/mm), and its cutoff:

| field | | | | cutoff |
|---|---|---|---|---|
| 0 | 5.1: 0.782, 0.782 | 12.7: 0.397, 0.397 | 25.4: 0.124, 0.124 | 55.4 |
| 4 | 5.4: 0.831, 0.800 | 13.5: 0.548, 0.458 | 26.9: 0.264, 0.184 | 55.3 |
| 8 | 5.1: 0.837, 0.871 | 12.7: 0.590, 0.671 | 25.5: 0.272, 0.390 | 55.2 |

**Pass:** RayCrafter within 0.01 of Zemax's Huygens MTF at every frequency of every field, and the
cutoff within 1 %.

**Result, Zemax's run of 2026-12-24: passed** (OpticStudio's own output, no failed step, no warning).

| field | largest MTF difference | cutoff, Zemax and RayCrafter |
|---|---|---|
| 0 | 0.0024 | 55.56, 55.36 (0.36 %) |
| 4 | 0.0027 | 55.56, 55.20 (0.64 %) |
| 8 | 0.0035 | 55.56, 55.18 (0.67 %) |

## Settings asked for in the investigate round ([evaluation #275](https://github.com/raycrafter-optical-design/evaluation/issues/275))

The Huygens PSF is asked for on a 1024 x 1024 pupil (was 256 x 256) ([evaluation #275](https://github.com/raycrafter-optical-design/evaluation/issues/275), item 2); the Huygens MTF keeps its own grid.

Prediction: Zemax's on-axis Huygens Strehl (0.468 now; converged 0.4541, its Wavefront Map 0.4537) moves towards 0.454; if it
does, the rim sampling of the Huygens PSF is confirmed. The Huygens-or-Wavefront-Map scoring decision does not depend on it.

**Run 2026-12-24 17:24 (no failed step).** Zemax's on-axis Huygens Strehl ratio is 0.468 at 1024 x 1024 (0.468 at 256 x 256, 0.470 at 64 x 64). Predicted: towards 0.454 if the rim sampling of the Huygens PSF were the cause.
It did not move, so that is not confirmed; the converged value from Zemax's own OPD, 0.4541, and its Wavefront Map, 0.4537, still differ from its Huygens PSF by 0.014 ([evaluation #275](https://github.com/raycrafter-optical-design/evaluation/issues/275), item 2; open). RayCrafter's row is unchanged, Partial at 0.0167.
