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

**Exported with RayCrafter branch `zmx-gaps-416-418`** (commit in `zmx_export.json`); the pin is now the
dev commit that merges raycrafter #416/#418 (6469e91), and `export_zmx --check` finds the file unchanged.

## Settings asked for in the investigate round ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265))

Zemax's Huygens MTF is asked for on a 512 x 512 pupil and a 512 x 512 image of 1.25 um pixels (a 640 um window, 6.6 times the largest spot's diameter; Nyquist 400 cycles/mm, above the design's `mtf_max_per_mm`). (`mtf_max_per_mm` 390; [evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265).) The FFT MTF stays as it was, so the two can be compared: Zemax's frequency axis is short by 0.435 % on axis and it leaves out the 45 degree vanes.

Prediction (evaluation #265): each field's Huygens MTF is within about 0.003 of RayCrafter's MTF at 385 rays across the pupil (the Newtonian's axis with its vanes included; at 129 rays the coma fields can be up to about 0.005 further off). If a Huygens MTF is more than 0.005 from RayCrafter on axis, the causes found do not account for that design: reopen it.

**Run 2026-12-24 17:58 (no failed step).** Zemax's Huygens MTF is 0.0047 from RayCrafter on axis (the vanes included), 0.0035 at 0.25 degrees and
0.0066 at 0.5 degrees (tangential; sagittal 0.0047, 0.0036 and 0.0050); its FFT MTF: 0.0083, 0.0043 and 0.0049. Predicted: within about 0.003, up to about 0.005 further
at the coma fields at 129 rays. The axis is within the 0.005 the investigation allowed; the row stays Partial at 0.0066 ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265)). The Huygens
cutoff, 362.15 cycles/mm, is 0.10 % above RayCrafter's; the FFT MTF's, 359.92, is 0.5 % below.

**Since (2026-12-25).** Against the MTF worked out from Zemax's own rays, Zemax's Huygens MTF is up to 0.0068, 0.0043 and 0.0076 off at
0, 0.25 and 0.5 degrees, and RayCrafter within 0.003. The gap is Zemax's ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265), its independent review).
