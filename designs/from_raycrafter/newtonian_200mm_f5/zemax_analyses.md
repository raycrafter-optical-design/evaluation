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
elliptical aperture. The four spider vanes are at 45 degrees, off Zemax's arm directions, so RayCrafter
writes Zemax's spider (`SPID`) between two coordinate breaks that turn it about z by +45 and -45
degrees ([raycrafter #418](https://github.com/raycrafter-optical-design/raycrafter/issues/418); before it
the vanes were left out, [#393](https://github.com/raycrafter-optical-design/raycrafter/issues/393)). The
old export and its Zemax output are in the git history, commit ce244c057 (`superseded/86b74d3d_bfada45b/`). `newtonian_200mm_f5_spider_45deg` probes the same
vanes arm by arm. Zemax's standard set is
run, with its Diffraction Encircled Energy (`encircled_energy`), 12 rings (469 rays).

## Expected

RayCrafter (pinned dev 6469e91; same numbers at 86b74d3 and be073ab): EFL 1000 mm, F/5; chief ray at 0, 4.36335 and 8.72687 mm at 0, 0.25
and 0.5 deg.

**What the rows compare.** Rays are stopped at every field, so the RMS spot is scored by the row
"RMS spot radius, fields with rays stopped, against Zemax's own rays" (`stopped_spot_row`): Zemax's
own 469 rays of 12 rings that get through, area-weighted (`area_weighted_rms`), against RayCrafter's
rays launched at the same pupil points (`rms_spot_at_pupil_points`), summed over the points both let
through. With the pinned RayCrafter at the 12-ring points: 0.000, 8.976 and 18.266 um at 0, 0.25
and 0.5 deg (rays through 438, 434, 447). Zemax, now with the vanes, should let through the same rays as RayCrafter (438, 434, 447) and give
0.000, 8.976 and 18.266 um.
Zemax's RMS operand ignores apertures, so the plain "RMS spot radius" row is not scored.

**Rays stopped** (Match expected): RayCrafter stops 31, 35 and 22 of the 469 rays; with the vanes in the
file Zemax should stop the same ones (before #418 it stopped the shadow's only: 19, 25 and 22).

For reference, not scored: light stopped 6.40 % by area (5.40 % the shadow, eps squared, about 1 %
the vanes; #369). RayCrafter's own `rms_radius` reads 8.884 um at 0.25 deg (be073ab), within
0.03 % of the 8.886 um that dense hexapolar sampling of its own rays converges to (#369's 8.88);
before [raycrafter #410](https://github.com/raycrafter-optical-design/raycrafter/issues/410) laid
its measuring rays round the shadow it read 8.812 um.

**Pass:** no `as_exported:` warning; EFL 1000 mm; the stopped-rays RMS spot row within its
tolerance; the rays that get through in both programs within 1e-4 mm. The rays-stopped row matches
(the same rays stopped at every field).

## Settings asked for in the investigate round ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265))

Zemax's Huygens MTF is asked for on a 512 x 512 pupil and a 512 x 512 image of 1.25 um pixels (a 640 um window, 6.6 times the largest spot's diameter; Nyquist 400 cycles/mm, above the design's `mtf_max_per_mm`). (`mtf_max_per_mm` 390; [evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265).) The FFT MTF stays as it was, so the two can be compared: Zemax's frequency axis is short by 0.435 % on axis.

Prediction (evaluation #265): each field's Huygens MTF is within about 0.003 of RayCrafter's MTF at 385 rays across the pupil (the Newtonian's axis with its vanes included; at 129 rays the coma fields can be up to about 0.005 further off). If a Huygens MTF is more than 0.005 from RayCrafter on axis, the causes found do not account for that design: reopen it.

**Run 2026-12-24 17:56 (no failed step).** Zemax's Huygens MTF is 0.0047 from RayCrafter on axis (the vanes included), 0.0035 at 0.25 degrees and
0.0066 at 0.5 degrees (tangential; sagittal 0.0047, 0.0036 and 0.0050); its FFT MTF: 0.0083, 0.0043 and 0.0049. Predicted: within about 0.003, up to about 0.005 further
at the coma fields at 129 rays. The axis is within the 0.005 the investigation allowed; the row stays Partial at 0.0066 ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265)). The Huygens
cutoff, 362.15 cycles/mm, is 0.10 % above RayCrafter's; the FFT MTF's, 359.92, is 0.5 % below.

**Since (2026-12-25).** Against the MTF worked out from Zemax's own rays, Zemax's Huygens MTF is up to 0.0068, 0.0043 and 0.0076 off at
0, 0.25 and 0.5 degrees, and RayCrafter within 0.003. The gap is Zemax's ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265), its independent review).
