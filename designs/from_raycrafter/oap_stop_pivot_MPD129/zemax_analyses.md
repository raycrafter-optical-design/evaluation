# Zemax analyses: Off-axis parabola as the stop, beams pivoting in Zemax's pupil (MPD129-G01 imported)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-17 (OpticStudio 24.1.3, `run.json`) and compared on the design's page.

## The design

Thorlabs' own file for MPD129-G01 (`designs/from_zemax/thorlabs_oap_MPD129-G01`), imported into
RayCrafter: a 90 degree off-axis parabola, RFL 50.8 mm (parent focal length 25.4 mm), 25.4 mm
across, that is the stop, under a collimated 22.86 mm beam at 550 nm with ray aiming off. As in
Zemax, the beam pivots in the file's paraxial entrance pupil: the mirror surface's own plane, the
parent's vertex plane, 25.4 mm beyond the mirror along the light (`pivot_z_mm` 176.2, the mirror at
150.8). A beam at 1 degree, pivoting there too, was added. Image at the focus. Rebuilt by
`uv run python -m evaluation_tools.from_raycrafter.oap_stop_designs`.

## What is tested ([raycrafter #406](https://github.com/raycrafter-optical-design/raycrafter/issues/406))

Save ZMX keeps where the beams pivot. The stop is written on the mirror surface itself (`STOP` in
its block), behind a coordinate break that decentres to the parent's vertex (`PARM 2 -50.8`, no
tilt), with the mirror's aperture decentred back to P (`CLAP 12.7`, `OBDC 0 50.8`). Thorlabs' file
does the same with the surface's own decentre (`SCBD`). Zemax's paraxial trace ignores the
decentre, so it puts the entrance pupil in the surface's plane, and with ray aiming off aims each
beam's centre through the axis there. Before #406 the export put a flat stop at P, where Zemax's
beams would pivot (145.960 um at 1 degree, against 144.804 um). `oap_built_90deg` is the same part
built in RayCrafter, whose beams pivot at P and are still written that way.

This also settles whether Zemax treats a decentre by a coordinate break in front of the stop as it
treats the surface's own decentre (`SCBD`, Thorlabs' file). Optiland 0.6.3 does not: it puts its
pupil at the decentred stop, so its own reader cannot trace this file.

## Expected

The Thorlabs file's numbers in Zemax (`designs/from_zemax/thorlabs_oap_MPD129-G01`):
RMS spot radius 144.804 um at 1 degree (about the centroid, 12 rings, `spot.txt`) and 0 on the
axis; the chief ray at the image at 0 and 0.879308 mm (`fields.csv`, `chief_y_mm`). RayCrafter
gives 144.8041 um and 0.879308 mm. Zemax's entrance pupil position is 0 mm from surface 1 (the
break, in the vertex plane), its diameter 22.86 mm. No ray is stopped.

**Pass:** no `as_exported:` warning; at 1 degree the chief ray within 1e-5 mm of 0.879308 mm and
the RMS spot radius within 0.01 % of 144.804 um; every ray at the image within 1e-4 mm of
RayCrafter's. **Fail:** a chief ray at 0.886717 mm and a spot of 145.96 um at 1 degree (Zemax
pivots the beams at P: it does not ignore the break's decentre). **Expected to fail**, as for
Thorlabs' file and `oap_built_90deg`: the focal length row (Zemax gives the parent's, 25.4 mm),
the on-axis MTF ([raycrafter #409](https://github.com/raycrafter-optical-design/raycrafter/issues/409)),
and at 1 degree the MTF and Strehl ratio, which RayCrafter does not give.

## Geometric MTF ([raycrafter #551](https://github.com/raycrafter-optical-design/raycrafter/issues/551); evaluation #225, WP8)

At 1 degree the aberrations are too large for a diffraction MTF, so RayCrafter (since raycrafter
#551) gives its geometric MTF there: from where the rays land, times the diffraction limit. It is
compared only with Zemax's Geometric MTF, asked for here (`sampling.geometric_mtf`: a 128 x 128
pupil of rays, "Multiply by diffraction limit" on, to the design's `mtf_max_per_mm`).

**Pass:** RayCrafter's geometric MTF within 0.03 of Zemax's at every one of its frequencies up to
Zemax's last, both azimuths, at those fields.

### Zemax's settings for the re-run ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256))

Zemax's first Geometric MTF (Rob's run eb40f33ac, 2026-12-23: 128 x 128 rays, to the design's
`mtf_max_per_mm`, 830 cycles/mm, which Zemax sampled every 10 cycles/mm, 83 frequencies) differed
from RayCrafter's by more than 0.03 (0.73 at 1 degree, as scored), the worst at Zemax's first or
second frequency. The geometric MTF of a spot many waves wide falls to near 0 far below the
diffraction cutoff, so Zemax had few samples where the curve falls. RayCrafter's curve does not move
with its own ray grid (#256), so Zemax is asked again, with finer settings, before the row is scored
(`sampling.geometric_mtf`):

- `max_per_mm` 50 cycles/mm: about 8 / (RMS spot radius) at the worst field, 1 degree, where Zemax's
  own RMS spot radius (centroid) is 144.8 µm (8 / 0.1448 mm = 55.2 cycles/mm). By then the curve has
  fallen to near 0. RayCrafter's own geometric MTF goes to at most 8 / (its RMS spot radius) too.
- `sample_size` `S_1024x1024`: 1024 x 1024 rays across the pupil, 64 times as many as before.
- `multiply_by_diffraction_limit` on, as before and as RayCrafter's is.

No ZOS-API setting for the frequency step is known here (the script sets none): Zemax chooses it. In
every Geometric MTF it has made here (12 designs), the step is the smallest 1, 2 or 5 times a power
of ten that is at least a hundredth of the maximum frequency. So 50 cycles/mm should give a step of
0.5 cycles/mm and 100 frequencies (before: 10 and 83). It did.

**Expected:** if Zemax's coarse sampling caused the Fails, its new curve comes within 0.03 of
RayCrafter's at every field, as the pass rule above asks. If it is still more than 0.03 away, the
cause is not the sampling, and #256 stays open. The axis, near the diffraction limit, is now checked
only up to 50 cycles/mm, not to its cutoff; it passed to the cutoff before (0.0107, a geometric spot
of nearly 0 µm RMS), and RayCrafter's curve there runs to the cutoff, so it is compared at Zemax's frequencies, up to 50 cycles/mm. The settings changed, so `--pending` runs the whole
design again; nothing else was changed, so the other analyses should repeat. The result is below.

## Result: Zemax's re-run of 2026-12-23 (b4adadd7b), RayCrafter dev 54b0ced7

**The pass fails at 1 degree, at one frequency.** At Zemax's frequencies (every 0.5 cycles/mm to 50; RayCrafter's curve ends at 24.9), RayCrafter's geometric MTF is within 0.0048 of Zemax's on the axis. At 1 degree it is within 0.0137 tangentially, and sagittally within 0.026 except at 3 cycles/mm, the MTF's first null: RayCrafter 0.013, Zemax 0.078 (0.0650). The neighbouring frequencies agree to about 0.01, and the next null, at 5.5 cycles/mm, is also shallower in Zemax (0.030 against 0.004). The row Fails. Scored at Zemax's own frequencies (its `geometric_mtf.txt`), as far as RayCrafter's curve goes, as the pass rule says; before, the row used Zemax's plot series between them. Cause, found since: Zemax's Geometric MTF fills that null; the transfer of Zemax's own rays is 0.005 there, as RayCrafter's is ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256), a Zemax cause since 2026-12-25). Until [evaluation #253](https://github.com/raycrafter-optical-design/evaluation/issues/253) the row read RayCrafter's curve by straight lines between its own points, 0.013 at the null, 0.0075 above its exact transfer. Worked out at Zemax's frequencies since, RayCrafter gives 0.005 there, as Zemax's own rays do, and the row is 0.0725 (was 0.0650): all of it Zemax's. Zemax's first run (eb40f33ac: every 10 cycles/mm to 830, 128 x 128 rays) was 0.197 away at its own frequencies (scored 0.7305); the finer run closed all of that gap but this null, so the coarse sampling explained the rest.
