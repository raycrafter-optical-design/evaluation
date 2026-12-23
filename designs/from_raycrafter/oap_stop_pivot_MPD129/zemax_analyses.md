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

## Result: Zemax run of 2026-12-23 (eb40f33ac), RayCrafter dev 54b0ced7

**The pass fails at 1 degree.** Zemax's curve has only two points (10 and 20 cycles/mm) before it fades. At 10 cycles/mm, RayCrafter gives 0.016 and Zemax 0.212 (sagittal), where Zemax's FFT MTF gives 0.026. Scored against Zemax's plotted curve: 0.7305. On the axis they agree within 0.0107. The row Fails. Cause not located ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)): Zemax computes its Geometric MTF at only 80 to 100 round steps up to `mtf_max_per_mm`, and where it differs, Zemax's own FFT MTF is mostly nearer RayCrafter's. RayCrafter's curve does not change with a finer pupil grid (129 to 513 rays across).
