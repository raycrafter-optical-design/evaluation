# Zemax analyses: a collimating off-axis parabola as the stop, the fields filling 0.6 of its disc

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-25 (10:34): see "Result of the run".

## The design

`oap_stop_filled_collimating` (a collimating 90 degree off-axis parabola, RFL 50.8 mm, 25.4 mm across, the part of Thorlabs' MPD129-G01 turned round) with the fields filling 0.6 of its stop disc: the flat `STOP` surface at P (surface 1 of the file), 14.8167 mm in radius, is filled to 8.89 mm by points on the parent's focus and 0.5 mm off it, 550 nm; the light leaves collimated (Afocal Image Space), 100 mm to the image plane. Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.partly_filled_stop_designs`;
the `.zmx` is RayCrafter's Save ZMX of it (pin 23c2d9b0; dev 9bd968f8 writes the same file).

## What is tested ([raycrafter #564](https://github.com/raycrafter-optical-design/raycrafter/issues/564))

Save ZMX writes a stop the fields fill only in part as a floating stop ("Float By Stop Size", real
ray aiming) whose fixed semi-diameter (`DIAM`) is the part they fill, 8.89 mm (the disc has no clear aperture of its own: the mirror's decentred rim, `CLAP 12.7` with `OBDC`, trims the light; `zmx_fold_export`). Zemax fills the
semi-diameter of a floating stop on a lens's front (evaluation #244); it has not been run on an off-axis parabola's stop disc filled only in part.
Does Zemax's entrance pupil, and do its rays on the stop, match the bench's?

## What is read

`Zemax_reference_output/as_exported/`, nothing set or read by hand: `surfaces.csv`, **surface
1** (the stop), `max_radius_mm` (how far the 469 rays of each field reach on it) and
`vignetted`; `fields.csv`, `entrance_pupil_diameter_mm` (Zemax's EPDI, paraxial: nothing is in front of the disc, so it is its own entrance pupil; at fill 1 Zemax gave 29.633 mm, twice the disc);
`system.json`'s aperture value (with "Float By Stop Size" Zemax reports the stop's semi-diameter:
`as_exported.aperture_value`, 8.890 mm, else `run.json` warns). The rest of the
standard set (spot, fans, wavefront, Seidel) is the usual comparison; the MTF and Huygens PSF are
skipped, as they decide nothing here.

## Expected (RayCrafter, pin 23c2d9b0; dev 9bd968f8 gives the same to 1e-6 mm)

| If Zemax fills | Rays reach on the stop | EPDI | Rays stopped |
|---|---|---|---|
| DIAM (the bench's 8.890 mm) | 8.890 mm | 17.780 mm | 0 at the disc; none on the mirror's rim either (surfaces 3 to 5) |
| the whole disc (the fraction lost) | 14.817 mm | 29.633 mm | 0 at the disc, 134 of 469 on the mirror's rim (as in `oap_stop_filled_collimating`'s run) |

The bench launches the points at NA 0.17238 and 0.17236 (the disc's 8.89 mm seen from 50.8 mm), its rays reach at most 9.662 mm from the mirror face's centre (inside its 12.7 mm rim), and every ray gets through.

**Pass** (the run decides): `uv run python -m evaluation_tools.from_zemax.floating_stop_fill`
prints `VERDICT: DIAM` for `partly_filled_stop_oap_disc` (at each field the radius on the stop and the EPDI within
0.01 mm of the DIAM row), `run.json` has no `as_exported:` warning, and `compare_zemax` finds the
rays where the bench has them (every ray through in both, landing in the same places); RayCrafter's import of the export is compared too
(`Round trip:` rows). **DIAM:** Save ZMX's partly filled stop is right for an off-axis parabola's disc; #564 is settled for
it. **The whole disc:** Zemax fills the whole disc here: Save ZMX gives it another pupil than the
bench's (a bug on #564: the export must write this case another way). **none:** read the numbers.

## Result of the run (2026-12-25, 10:34, OpticStudio 24.1.3)

No step failed and `run.json` has no warning. **DIAM: pass.** At both fields the 469 rays
reach 8.890000 mm on the disc, the EPDI is 17.780000 mm and none is stopped, at the disc or on the
mirror's rim. The rays land where the bench's do, to 1.1e-6 mm, and the `Round trip:` rows match.
One row failed at first, "RMS wavefront against field" (0.110 waves at 0.5 mm), by a fault of this
repository's comparison: Zemax's scan goes to +0.5 mm, RayCrafter's was read at -0.5 mm, and the two
sides of an off-axis parabola differ. Read on Zemax's side it matches, to 1e-6 waves ([evaluation #319](https://github.com/raycrafter-optical-design/evaluation/issues/319)).
