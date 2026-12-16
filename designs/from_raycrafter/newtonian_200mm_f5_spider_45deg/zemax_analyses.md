# Zemax analyses: Newtonian telescope, 200 mm F/5, spider vanes at 45 degrees

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

`newtonian_200mm_f5_spider_0deg` with `vane_angle_deg` set back to 45 (the Newtonian instrument's
own vanes): a paraboloid primary (R 2000 mm, conic -1, 200 mm across, the stop), the diagonal's
shadow (46.482 mm across) and four 1 mm vanes at 45, 135, 225 and 315 degrees, at z = 100 mm, in
front of every mirror. Collimated 200 mm beams at 550 nm, 0, 0.25 and 0.5 degrees; prime focus.

## What is tested ([raycrafter #418](https://github.com/raycrafter-optical-design/raycrafter/issues/418))

Zemax's spider has its first arm along local +x. RayCrafter now writes vanes at any angle: surface
1 is the shadow (`OBSC 0 23.241`), surface 2 a coordinate break turning about z by +45 degrees
(`PARM 5 45`), surface 3 the spider (`SPID 1 4 0`), surface 4 a break turning back (`PARM 5 -45`)
with the 850 mm to the primary. Before #418 these vanes were left out of the file (as in
`newtonian_200mm_f5` at the old pin). With four vanes, a turn of the wrong sign lands on the same
vanes, so this design checks that Zemax reads the pair of breaks as meant (no import error, nothing
moved); the sign is checked by `spider_3vanes_10deg_after_fold_ideal_f5`.

The `spider` step: the on-axis light through over a 600-step pupil grid, and probes 60 mm out along
each arm, 0.4 mm (blocked) and 0.6 mm (passed) either side, and 4 between the arms (at 0, 90, 180,
270 degrees: passed). The probes are read at **surface 1**, the shadow's surface at the spider's
place, whose axes are not turned (surface 3's are turned by 45 degrees).

## Expected

RayCrafter (branch `zmx-gaps-416-418`): EFL 1000 mm, F/5; chief ray at 0, 4.36335 and 8.72687 mm.

- Light through on the axis, `Bench.psf(0).fraction_through`: 0.936184; the closed form is
  0.936212, as for the 0-degree design (Zemax gave 0.936201 there).
- Probes: the 8 at +-0.4 mm blocked, the 8 at +-0.6 mm and the 4 between the arms passed.

**Pass:** no `as_exported:` warning; EFL 1000 mm; light through within 0.1 % (Match); no probe
differing; the same rays stopped as RayCrafter at every field.

**Exported with RayCrafter branch `zmx-gaps-416-418` (commit in `zmx_export.json`), not the
pinned dev:** the pin must move to the dev commit that merges raycrafter #416/#418 before
`export_zmx --check` passes for this design.
