# Zemax analyses: Cousa, 4 and 5 degrees (`Cousa_wide_field`)

A second Zemax run of the Pacific Optica Cousa black box, to give the reference set fields
beyond the 3 deg of the vendor's file. It is not a new lens: `zemax_analyses.json` names
`../Cousa/vendor/` (the same loose files, same SHA-256, same SEAWATER-to-water replacement) and
repeats `Cousa/zemax_analyses.json` exactly except for the paths and the fields.

**Why a separate design.** `Cousa/Zemax_reference_output/` is ground truth and is not touched.
Adding fields to `Cousa`'s settings would make `--pending` re-run everything
and replace its run, so the old and new numbers could not be compared on the same files. This
folder has no `design.json`, so it has no page and no scoreboard row: it is a reference set
that the Cousa page and 2p_tissue_phantom read, not a design to be judged.

**Fields:** 0, 3, 4, 5 and -5 deg (`Cousa` has 0, 1.732, 2.449, 3 and -3). `own_fields.set_fields`
puts them into the loaded file: without it `fields_y` is only checked against the file's own
fields, and the first run (2026-12-13) was done at the file's 0 to 3 deg, with a warning.

- 3 deg is the overlap check. The same settings must give Zemax's numbers at 3 deg as `Cousa`
  has them: `python -m evaluation_tools.blackbox.reference_overlap Cousa Cousa_wide_field +3_deg`
  must end `OVERLAP PASS`. If not, the run is not comparable and 4 and 5 deg are not used.
- 4 and 5 deg are beyond the file's fields and the vendor's nominal scan (+-3 deg); the vendor
  calls +-5 deg usable (`datasheet.json` of 2p_tissue_phantom: "+-3 nominal, +-5 usable"). They
  are therefore beyond the nominal range and at the edge of the usable one: say "usable range",
  not "rated", wherever they are shown.
- -5 deg mirrors `Cousa`'s -3 deg (a sign check at the largest field).
- 0 deg gives `fields.csv`'s on-axis sanity numbers (EFL, pupil, F/#) as in `Cousa`.

Zemax normalises fields to the largest one, so the field scans ("RMS against field", field
curvature and distortion) run to 5 deg here, and the footprints at surfaces 1 and 3 hold rim rays
for 5 deg. Only the per-field files are compared for the overlap.

**The surrogate is not probed again.** It was sampled to 7 deg (`sample_blackbox.py`,
`SAMPLED_FIELD_DEG`), so 4 and 5 deg are inside its fitted domain; what was missing is Zemax's own
answer there to check it against.

## The water was refitted (evaluation #272)

`replaced_glass` is now the refit of raycrafter #569, as in `Cousa` (its nd, Vd and dPgF changed),
so this design is pending again and its run of 2026-12-13 (the old glass) is replaced
when it is re-run. Do not read the overlap check of `Cousa` against an old run of either design:
run both, then `python -m evaluation_tools.blackbox.reference_overlap Cousa Cousa_wide_field +3_deg`.

Result (2026-12-24): both designs were re-run with the refitted water. The run of 2026-12-13 is in
the git history, commit ce244c057 (`superseded/2026-12-13_settings_changed/`), and `reference_overlap Cousa Cousa_wide_field +3_deg`
says OVERLAP PASS (12 files, limit 1e-06 of the largest value).
