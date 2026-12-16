# Zemax analyses: Ideal F/5 lens behind a fold mirror and a spider of three vanes at 10 degrees

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

`spider_bar_off_centre_ideal_f5` with a round 40 mm fold mirror at z = 60 mm (45 degrees, turning
the light up), and the bar replaced by a round disc 4 mm across, centred at x = 1, y = -0.5 mm, with
three 1 mm vanes from its centre at 10, 130 and 250 degrees, at z = 95 mm. A collimated 20 mm beam
at 550 nm, 0 and 0.5 degrees; the ideal f = 100 mm lens at z = 100 mm; image at z = 200 mm.

## What is tested ([raycrafter #418](https://github.com/raycrafter-optical-design/raycrafter/issues/418))

Behind one mirror Zemax's local z points against the light; RayCrafter takes Zemax's local x and y
there as its own path x and y, so a turn about z has the same sense before and after a mirror.
The file: surface 5 the disc (`OBSC 0 2`, `OBDC 1 -0.5`), surface 6 a break about z by +10 degrees,
surface 7 the spider (`SPID 1 3 0`, its `OBDC` 0.89798, -0.66605: the decentre in the turned
axes), surface 8 the break back, then the paraxial lens. The vanes at 10, 130, 250 degrees are
mapped onto none of themselves by a flip of x (170, 50, 290) or of y (350, 230, 110), nor by a turn
of the wrong sign, so any such mistake moves every arm off its probes. Optiland's reading of the
breaks already puts the spider's local +x along RayCrafter's first vane (raycrafter test
`test_optiland_puts_a_turned_spiders_first_arm_where_the_bench_has_it`); this is Zemax's word.

The `spider` step: the on-axis light through (600-step grid), and probes 6 mm out from the disc's
centre along each arm, 0.4 mm (blocked) and 0.6 mm (passed) either side, and 3 between the arms
(70, 190, 310 degrees: passed). The probes are aimed in the pupil, which after the mirror lands on
the same x and y (as `obstruction_decentred_after_fold` showed for a decentre), and read at
**surface 5**, the disc's surface at the spider's place in unturned axes.

## Expected

RayCrafter (branch `zmx-gaps-416-418`): EFL 100 mm, F/5; chief ray at 0 and 0.87269 mm; RMS spot 0.

- Light through on the axis, `Bench.psf(0).fraction_through`: 0.883745.
- Probes, at (x, y) mm on the spider's plane: blocked at (6.8394, 0.9358), (6.9783, 0.1480),
  (-3.1631, 3.8392), (-2.5503, 4.3534), (-0.6762, -6.2750), (-1.4280, -6.0013); passed at the six
  0.6 mm probes and the three between the arms.

**Pass:** no `as_exported:` warning; EFL 100 mm; light through within 0.1 % (Match); no probe
differing (any difference in the arm probes means the arms are turned or flipped); the same rays
stopped as RayCrafter at every field.

**Exported with RayCrafter branch `zmx-gaps-416-418` (commit in `zmx_export.json`), not the
pinned dev:** the pin must move to the dev commit that merges raycrafter #416/#418 before
`export_zmx --check` passes for this design.
