# Zemax analyses: an aperture behind a lens as the stop, the fields filling 0.6 of it

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-25 (10:34): see "Result of the run".

## The design

A Thorlabs AC254-100-A at z = 40 mm, then a 10 mm aperture in air 13.5 mm behind it (z = 60 mm, surface 5 of the file) as the stop, the fields filling 0.6 of it (3 mm), collimated beams of 550 nm at 0 and 2 degrees from a source plane 20 mm in front of the lens, the image at the best focus (z = 143.451 mm). Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.partly_filled_stop_designs`;
the `.zmx` is RayCrafter's Save ZMX of it (pin 23c2d9b0; dev 9bd968f8 writes the same file).

## What is tested ([raycrafter #564](https://github.com/raycrafter-optical-design/raycrafter/issues/564))

Save ZMX writes a stop the fields fill only in part as a floating stop ("Float By Stop Size", real
ray aiming) whose fixed semi-diameter (`DIAM`) is the part they fill, 3 mm, under the aperture's clear aperture (`CLAP 5`). Zemax fills the
semi-diameter of a floating stop on a lens's front (evaluation #244); it has not been run on an aperture behind a lens.
Does Zemax's entrance pupil, and do its rays on the stop, match the bench's?

## What is read

`Zemax_reference_output/as_exported/`, nothing set or read by hand: `surfaces.csv`, **surface
5** (the stop), `max_radius_mm` (how far the 469 rays of each field reach on it) and
`vignetted`; `fields.csv`, `entrance_pupil_diameter_mm` (Zemax's EPDI, paraxial: the aperture's image through the lens, 1.196140 times its diameter (Optiland's paraxial EPD of the file over 2 x DIAM));
`system.json`'s aperture value (with "Float By Stop Size" Zemax reports the stop's semi-diameter:
`as_exported.aperture_value`, 3.000 mm, else `run.json` warns); Zemax's footprint at surface 5, against `Bench.footprint_diagram` of the aperture. The rest of the
standard set (spot, fans, wavefront, Seidel) is the usual comparison; the MTF and Huygens PSF are
skipped, as they decide nothing here.

## Expected (RayCrafter, pin 23c2d9b0; dev 9bd968f8 gives the same to 1e-6 mm)

| If Zemax fills | Rays reach on the stop | EPDI | Rays stopped |
|---|---|---|---|
| DIAM (the bench's 3.000 mm) | 3.000 mm | 7.177 mm | 0 |
| CLAP (the 5 mm rim) | 5.000 mm | 11.961 mm | 0 (or the outer ring, 72, on the rim) |

The bench launches the beams 7.173 and 7.176 mm wide (real rays filling 3 mm; the paraxial pupil is 7.177 mm), its rays reach 3.000 mm on the stop at both fields, the chief rays land at 0 and 3.487236 mm, and every ray gets through.

**Pass** (the run decides): `uv run python -m evaluation_tools.from_zemax.floating_stop_fill`
prints `VERDICT: DIAM` for `partly_filled_stop_aperture_behind` (at each field the radius on the stop and the EPDI within
0.01 mm of the DIAM row), `run.json` has no `as_exported:` warning, and `compare_zemax` finds the
rays where the bench has them (chief ray within 1e-6 mm of 3.487236 mm at 2 degrees) and the footprint rows at the stop match; RayCrafter's import of the export is compared too
(`Round trip:` rows). **DIAM:** Save ZMX's partly filled stop is right for an aperture behind a lens; #564 is settled for
it. **CLAP:** Zemax fills the aperture's clear aperture here: Save ZMX gives it another pupil than the
bench's (a bug on #564: the export must write this case another way). **none:** read the numbers.

## Result of the run (2026-12-25, 10:34, OpticStudio 24.1.3)

No step failed and `run.json` has no warning. **DIAM: pass.** At both fields the 469 rays
reach 3.000000 mm on the stop, the EPDI is 7.176837 mm and none is stopped. The chief ray lands at
3.487236460 mm at 2 degrees in both programs (2e-11 mm apart). The footprint rows at the stop and
the `Round trip:` rows match. The f-number differs by definition (0.053 %, shown on the page as a different definition, not counted): Zemax's is over the
paraxial pupil, RayCrafter's over the 7.173 mm its real rays need.
