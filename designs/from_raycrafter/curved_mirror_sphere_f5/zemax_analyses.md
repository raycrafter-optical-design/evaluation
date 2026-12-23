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

## Seidel table ([raycrafter #381](https://github.com/raycrafter-optical-design/raycrafter/issues/381))

Nothing new is asked of Zemax: every run writes its Seidel Coefficients window
(`as_exported/seidel.txt`, the `seidel` scan), and the comparison (`seidel_comparison.py`, asked
for by `"compare_seidel"` in `design.json`) reads S1 to S5 of each surface from its waves table,
which gives them to about 1e-9 mm (the mm table: 5e-7).

RayCrafter's `Bench.seidel` (be073ab), mirror and sums (mm), at 550 nm: S1 0.0250000,
S2 -0.0043634, S3 0.0007616, S4 -0.0007616, S5 0. Zemax's `seidel.txt` of the earlier run agrees
within 8e-10 mm, with the same signs.

**Pass:** "Seidel coefficients S1 to S5, surface by surface" and "Seidel sums S1 to S5" within
1e-6 mm (Match), with no sign slip.

## Geometric MTF ([raycrafter #551](https://github.com/raycrafter-optical-design/raycrafter/issues/551); evaluation #225, WP8)

At 0.5 degree the aberrations are too large for a diffraction MTF, so RayCrafter (since raycrafter
#551) gives its geometric MTF there: from where the rays land, times the diffraction limit. It is
compared only with Zemax's Geometric MTF, asked for here (`sampling.geometric_mtf`: a 128 x 128
pupil of rays, "Multiply by diffraction limit" on, to the design's `mtf_max_per_mm`). Until Zemax
has run it, the page shows that row with no verdict.

**Pass:** RayCrafter's geometric MTF within 0.03 of Zemax's at every one of its frequencies up to
Zemax's last, both azimuths, at those fields.
