# Zemax analyses: Newtonian telescope, 200 mm F/5, at prime focus

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

RayCrafter's Newtonian instrument (`add_instrument("newtonian", primary_diameter_mm=200,
focal_ratio=5, offset="off")`), every other input at its default: 1.25 inch barrel, fully lit
field 12.7 mm, stock diagonal (minor axis 46.48 mm, 23.2 % obstruction), four spider vanes 1 mm
wide. Unfolded, the shadow of the diagonal and the vanes are at z = 100 mm, the paraboloid primary
(R 2000 mm, conic -1, 200 mm across, the stop) at z = 950 mm, the diagonal (45 degrees) 850 mm in
front of it and the focus 150 mm beyond (z = 1950 mm). Collimated 200 mm beams at 550 nm, 0, 0.25
and 0.5 degrees; image at prime focus. The diagonal's offset is off, as the ZMX export refuses an
offset diagonal. Built with RayCrafter's `Bench`.

## What is tested ([raycrafter #369](https://github.com/raycrafter-optical-design/raycrafter/issues/369), [#377](https://github.com/raycrafter-optical-design/raycrafter/issues/377))

A live instrument exported: the shadow as a flat surface with `OBSC 0 23.241`, the primary as a
`MIRROR` surface (the stop, Float By Stop Size), the diagonal between coordinate breaks with its
elliptical aperture. The spider vanes are **not** written to the file: they are at 45 degrees, and
RayCrafter writes Zemax's spider (`SPID`) only where the first vane is at a multiple of 360/n
degrees from +x, as Zemax's spider turns only with coordinate breaks
([raycrafter #393](https://github.com/raycrafter-optical-design/raycrafter/issues/393); the export
says so). So Zemax lets through the light they stop. `newtonian_200mm_f5_spider_0deg` has the vanes
at 0 degrees, where they are written. Zemax's standard set is
run, with its Diffraction Encircled Energy (`encircled_energy`), 12 rings (469 rays).

## Expected

RayCrafter (pinned dev 86b74d3; unchanged at be073ab): EFL 1000 mm, F/5; chief ray at 0, 4.36335 and 8.72687 mm at 0, 0.25
and 0.5 deg.

**What the rows compare.** Rays are stopped at every field, so the RMS spot is scored by the row
"RMS spot radius, fields with rays stopped, against Zemax's own rays" (`stopped_spot_row`): Zemax's
own 469 rays of 12 rings that get through, area-weighted (`area_weighted_rms`), against RayCrafter's
rays launched at the same pupil points (`rms_spot_at_pupil_points`), summed over the points both let
through. With the pinned RayCrafter at the 12-ring points: 0.000, 8.976 and 18.266 um at 0, 0.25
and 0.5 deg (rays through 438, 434, 447). Zemax, which has no vanes, should let through what
RayCrafter does with the vanes removed (450, 444, 447 rays) and give 0.000, 8.969 and 18.266 um.
Zemax's RMS operand ignores apertures, so the plain "RMS spot radius" row is not scored.

**Rays stopped** (Fail expected): RayCrafter stops 31, 35 and 22 of the 469 rays, Zemax the
shadow's only (19, 25 and 22 by RayCrafter without vanes): the vanes are not in the exported file
([raycrafter #393](https://github.com/raycrafter-optical-design/raycrafter/issues/393)). The design
keeps its four 1 mm vanes at 45 degrees so that this row fails, as the export does leave them out.

For reference, not scored: light stopped 6.40 % by area (5.40 % the shadow, eps squared, about 1 %
the vanes; #369). RayCrafter's own `rms_radius` reads 8.884 um at 0.25 deg (be073ab), within
0.03 % of the 8.886 um that dense hexapolar sampling of its own rays converges to (#369's 8.88);
before [raycrafter #410](https://github.com/raycrafter-optical-design/raycrafter/issues/410) laid
its measuring rays round the shadow it read 8.812 um.

**Pass:** no `as_exported:` warning; EFL 1000 mm; the stopped-rays RMS spot row within its
tolerance; the rays that get through in both programs within 1e-4 mm. The rays-stopped row fails
while the export leaves out vanes at 45 degrees.
