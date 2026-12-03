# What OpticStudio saved

A Thorlabs LB1676 singlet (5 mm pupil, both semi-diameters set to 12.7 mm), written for
OpticStudio 2024 R1.03 and saved again by it, unchanged, on 2026-12-01. Evidence for issues 14 to 16
of `../optiland_issues_found.md`.

| Files | Written | Zemax saved |
|---|---|---|
| `optiland_semi_*` | by Optiland 0.6.3: `DIAM` without the fixed flag | semi-diameters 2.5 and 2.47 mm, automatic |
| `fixed_diam_*` | with `DIAM 12.7 1 0 0 1 ""` | 12.7 mm, fixed |

`filled_stop_*`: a system with a 6 mm floating stop, its `DIAM` written as 3 (issue 16):
Zemax traces it as a 6 mm stop.

For issue 15: in the same session a UTF-8 file with no byte order mark, whose name began `Ø25.4`,
was saved again with a name beginning `Ã`.
