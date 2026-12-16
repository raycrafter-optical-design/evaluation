# Zemax analyses: Concave spherical mirror, F/5

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

A concave spherical mirror (R = 2000 mm, 200 mm across) that is also the stop, under collimated 200 mm beams at 550 nm, 0, 0.25 and 0.5 degrees; image at the paraxial focus, f = 1000 mm.

## What is tested ([raycrafter #373](https://github.com/raycrafter-optical-design/raycrafter/issues/373), [#380](https://github.com/raycrafter-optical-design/raycrafter/issues/380))

A single on-axis curved mirror, which RayCrafter traces unfolded (as a straight path, the mirror acting like a lens), against Zemax's real reflection of its exported .zmx (a MIRROR surface with its radius and conic, no coordinate breaks, image space reversed).

The `.zmx` has the mirror as a `MIRROR` surface (STANDARD, radius -2000 mm, conic 0),
which is also the stop, and the image 1000 mm back towards the light (thickness -1000 mm). There are
no coordinate breaks: in Zemax the z of the image space points against the light, as after the one
mirror of the `fold_*` designs. Zemax's standard set is run: rays at the image, RMS spot radius,
wavefront (OPD), ray fans, field curvature and distortion, MTF (FFT and Huygens), Huygens PSF, RMS
spot against focus, and the chessboard image.

## Expected

RayCrafter, at the paraxial focus (z = 1100 mm, 1000 mm from the mirror): EFL 1000 mm, F/5, RMS spot
radius 62.41, 63.27 and 66.98 um at 0, 0.25 and 0.5 deg (62.78 um on the axis since raycrafter #390, as in Zemax). Here a sphere at F/5 has spherical aberration (about 5.7 waves of OPD at the rim, 3.1 um), so the spot at the paraxial focus is large on the axis and grows a little off it.
**Pass:** Zemax reads the file as exported (no `as_exported:` warning), its EFL is 1000 mm and its
RMS spot radii (about the centroid, as RayCrafter's) agree with these to well under 1 %.
