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
pupil of rays, "Multiply by diffraction limit" on, to the design's `mtf_max_per_mm`).

**Pass:** RayCrafter's geometric MTF within 0.03 of Zemax's at every one of its frequencies up to
Zemax's last, both azimuths, at those fields.

### Zemax's settings for the re-run ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256))

Zemax's first Geometric MTF (Rob's run eb40f33ac, 2026-12-23: 128 x 128 rays, to the design's
`mtf_max_per_mm`, 830 cycles/mm, which Zemax sampled every 10 cycles/mm, 83 frequencies) differed
from RayCrafter's by more than 0.03 (0.72 at 1 degree, as scored), the worst at Zemax's first or
second frequency. The geometric MTF of a spot many waves wide falls to near 0 far below the
diffraction cutoff, so Zemax had few samples where the curve falls. RayCrafter's curve does not move
with its own ray grid (#256), so Zemax is asked again, with finer settings, before the row is scored
(`sampling.geometric_mtf`):

- `max_per_mm` 50 cycles/mm: about 8 / (RMS spot radius) at the worst field, 1 degree, where Zemax's
  own RMS spot radius (centroid) is 151.3 µm (8 / 0.1513 mm = 52.9 cycles/mm). By then the curve has
  fallen to near 0. RayCrafter's own geometric MTF goes to at most 8 / (its RMS spot radius) too.
- `sample_size` `S_1024x1024`: 1024 x 1024 rays across the pupil, 64 times as many as before.
- `multiply_by_diffraction_limit` on, as before and as RayCrafter's is.

No ZOS-API setting for the frequency step is known here (the script sets none): Zemax chooses it. In
every Geometric MTF it has made here (12 designs), the step is the smallest 1, 2 or 5 times a power
of ten that is at least a hundredth of the maximum frequency. So 50 cycles/mm should give a step of
0.5 cycles/mm and 100 frequencies (before: 10 and 83).

**Expected:** if Zemax's coarse sampling caused the Fails, its new curve comes within 0.03 of
RayCrafter's at every field, as the pass rule above asks. If it is still more than 0.03 away, the
cause is not the sampling, and #256 stays open. The axis, near the diffraction limit, is now checked
only up to 50 cycles/mm, not to its cutoff; it passed to the cutoff before (0.0107, a geometric spot
of nearly 0 µm RMS), and RayCrafter's curve there runs to the cutoff, so only those of its
frequencies up to 50 cycles/mm are compared. The settings changed, so `--pending` runs the whole
design again; nothing else was changed, so the other analyses should repeat. No verdict changes
until that run.

## Result: Zemax run of 2026-12-23 (eb40f33ac), RayCrafter dev 54b0ced7

**The pass fails at 1 degree.** Zemax's curve has only two points (10 and 20 cycles/mm) before it fades. At 10 cycles/mm, RayCrafter gives 0.016 and Zemax 0.213 (sagittal), where Zemax's FFT MTF gives 0.032. Scored against Zemax's plotted curve: 0.7183. On the axis, near the diffraction limit, they agree within 0.0107. The row Fails. Cause not located ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)): Zemax computes its Geometric MTF at only 80 to 100 round steps up to `mtf_max_per_mm`, and where it differs, Zemax's own FFT MTF is mostly nearer RayCrafter's. RayCrafter's curve does not change with a finer pupil grid (129 to 513 rays across).
