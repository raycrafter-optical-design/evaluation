# Zemax analyses: Off-axis parabola built in RayCrafter, 90 degrees, RFL 50.8 mm

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

An off-axis parabolic mirror made with `Bench.add_mirror(z_mm=100, off_axis_deg=90,
reflected_focal_length_mm=50.8, diameter_mm=25.4)`: the part of Thorlabs' MPD129-G01 (parent
radius 50.8 mm, parent focal length 25.4 mm, conic -1), turning the light up. A collimated 22.86 mm
beam at 550 nm, as in Thorlabs' file, at 0 and 1 degree; image at the focus, 50.8 mm from the
mirror (z = 150.8 mm). Built with RayCrafter's `Bench`.

## What is tested ([raycrafter #376](https://github.com/raycrafter-optical-design/raycrafter/issues/376))

The export writes Thorlabs' layout: a round stop at P (where the axis meets the mirror), a
coordinate break to the parent's vertex, the paraboloid with a decentred aperture (`OBDC 0
-50.8`), and a 90 degree break onto the path. The same part, in Thorlabs' own file, is
`designs/from_zemax/thorlabs_oap_MPD129-G01`.

The beams of a built OAP pivot at P, where the stop is written. In Thorlabs' file the stop is the
mirror surface itself, whose paraxial pupil Zemax puts in the parent's vertex plane, 25.4 mm
beyond the mirror ([raycrafter #406](https://github.com/raycrafter-optical-design/raycrafter/issues/406)).
So on the axis the two designs are the same, but at 1 degree they are not: Zemax's spot of
Thorlabs' file is 144.804 um (`spot.txt`), #406 expects about 145.960 um for a pivot at P, and
the chief ray lands at 0.886717 mm here against 0.879308 mm there.

## Expected

RayCrafter: EFL 50.8 mm (the reflected focal length; Zemax reports the parent's, 25.4 mm, for
Thorlabs' file), F/2.22. RMS spot radius 0.000 um on the axis and 145.342 um at 1 deg (about the
centroid, 12 rings); chief ray at 0 and 0.886717 mm. No ray is stopped.

**Pass:** no `as_exported:` warning; every ray at the image within 1e-4 mm of RayCrafter's; the
RMS spot radius under 0.01 um on the axis and within 1 % at 1 deg. **Expected to fail**, as for
Thorlabs' file: the focal length row (Zemax gives the parent focal length); the on-axis MTF, where
RayCrafter's (its round-pupil diffraction limit) is up to 0.0104 below Zemax's FFT MTF on a perfect
mirror for Thorlabs' file ([raycrafter #409](https://github.com/raycrafter-optical-design/raycrafter/issues/409),
cause not found); and at 1 deg the MTF and Strehl ratio, which RayCrafter does not give
(aberrations too large for its diffraction calculation).

## Geometric MTF ([raycrafter #551](https://github.com/raycrafter-optical-design/raycrafter/issues/551); evaluation #225, WP8)

At 1 degree the aberrations are too large for a diffraction MTF, so RayCrafter (since raycrafter
#551) gives its geometric MTF there: from where the rays land, times the diffraction limit. It is
compared only with Zemax's Geometric MTF, asked for here (`sampling.geometric_mtf`: a 128 x 128
pupil of rays, "Multiply by diffraction limit" on, to the design's `mtf_max_per_mm`). Until Zemax
has run it, the page shows that row with no verdict.

**Pass:** RayCrafter's geometric MTF within 0.03 of Zemax's at every one of its frequencies up to
Zemax's last, both azimuths, at those fields.
