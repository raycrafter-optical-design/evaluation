# Zemax analyses: Collimating off-axis parabola, 90 degrees, RFL 50.8 mm

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-16 (OpticStudio 24.1.3, `run.json`) and compared on the design's page.

## The design

The mirror of `oap_built_90deg` (RFL 50.8 mm, 25.4 mm across, the part of Thorlabs' MPD129-G01)
turned round to collimate (`Bench.add_mirror(z_mm=150, off_axis_deg=90, reflected_focal_length_mm=50.8,
diameter_mm=25.4, collimates=True, turn_deg=0)`), with a point source on the parent's focus:
a finite object at height 0, NA 0.2, 550 nm, source plane 50.8 mm in front of the mirror
(z = 99.2 mm; the gap unlocked first). The light leaves collimated along +x; the image plane is
160 mm along the path behind the mirror (z = 310 mm). The file has Afocal Image Space ticked, as
the light leaves collimated. Built with RayCrafter's `Bench`.

## What is tested ([evaluation #202](https://github.com/raycrafter-optical-design/evaluation/issues/202), [raycrafter #407](https://github.com/raycrafter-optical-design/raycrafter/issues/407))

The order in which Zemax turns a coordinate break's three tilts. For `turn_deg = 0` the export's
first break (to the parent's vertex) is tilted **-90 about x and -90 about y** (`PARM 3 -90`,
`PARM 4 -90`, order 0), and its last (onto the path) 90 about z. RayCrafter assumes Zemax's
documented order for order 0: about x, then the new y, then the new z (Rx.Ry.Rz). Optiland 0.6.3
reads the same file as Rz.Ry.Rx and gives NaN at the image. No design here had a break tilted
about two axes before (`oap_built_90deg` and the Thorlabs files tilt one). The companion design
that settles the order on its own, one break and a dummy surface, is
`designs/from_zemax/coordbrk_tilt_order`.

## Expected

If Zemax turns the break in the documented order, an independent trace of the written file
(a sequential tracer of the `.zmx` text, order 0 as documented) gives, for the chief ray and for
rays out to NA 0.2: every ray leaves along **+x**, (L, M, N) = (1, 0, 0) in the global axes (the
axes of surface 1, the stop at the mirror's centre P), spread under 1e-15, and the chief ray meets
the image surface at (160, 0, 0) mm. In Rz.Ry.Rx the same trace gives a beam that is not
collimated and leaves along +z, and misses the image plane.

RayCrafter: divergence 2.0e-10 urad (`Bench.collimation`; the diffraction limit is 29.4 urad), a
beam 22.83 mm across on leaving, chief ray at the image (0, 0).

**Pass:** no `as_exported:` warning; Zemax's RMS spot radius in afocal units (`fields.csv`,
`rms_spot_centroid_afocal_units`, in mrad) under 1e-3 mrad, that is under 1 urad; and the chief
ray's direction (`as_exported/surfaces.csv`, the image row: its local `chief_L`, `chief_M`,
`chief_N` turned by its `global_r11` ... `global_r33`) within 0.001 degrees of +x:
`uv run python -m evaluation_tools.from_zemax.coordbrk_tilt_order --oap` prints it. Rays one by
one within 1e-4 mm and 1e-4 in slope of RayCrafter's (`compare_zemax`). **Fail:** a divergence of
more than a few urad, or a direction that is not +x: Zemax turns the break in another order, and
RayCrafter's export of every off-axis parabola tilted about two axes is wrong in Zemax.

## Result (Zemax run of 2026-12-16)

Pass. The chief ray goes from P, the global origin, to (160, 0, 0) mm on the image: along +x.
Zemax's batch ray trace gives the direction cosines behind an odd number of mirrors as the
negative of the light's direction in the surface's axes (whose z then points against the light),
so the check first read 180 degrees; `coordbrk_tilt_order.exit_direction` now negates them
there. Afocal RMS 4.7e-8 urad; rays one by one within 1e-10 mm. The focal-length row fails, as for
`oap_built_90deg`: Zemax gives the parent's focal length.
