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
pupil of rays, "Multiply by diffraction limit" on, to the design's `mtf_max_per_mm`).

**Pass:** RayCrafter's geometric MTF within 0.03 of Zemax's at every one of its frequencies up to
Zemax's last, both azimuths, at those fields.

### Zemax's settings for the re-run ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256))

Zemax's first Geometric MTF (Rob's run eb40f33ac, 2026-12-23: 128 x 128 rays, to the design's
`mtf_max_per_mm`, 390 cycles/mm, which Zemax sampled every 5 cycles/mm, 78 frequencies) differed
from RayCrafter's by more than 0.03 (0.087 to 0.100 at every field, as scored), the worst at Zemax's
first or second frequency. The geometric MTF of a spot many waves wide falls to near 0 far below the
diffraction cutoff, so Zemax had few samples where the curve falls. RayCrafter's curve does not move
with its own ray grid (#256), so Zemax is asked again, with finer settings, before the row is scored
(`sampling.geometric_mtf`):

- `max_per_mm` 100 cycles/mm: about 8 / (RMS spot radius) at the worst field, 0 degrees, where
  Zemax's own RMS spot radius (centroid) is 70.4 µm (8 / 0.0704 mm = 113.6 cycles/mm). By then the
  curve has fallen to near 0. RayCrafter's own geometric MTF goes to at most 8 / (its RMS spot
  radius) too.
- `sample_size` `S_1024x1024`: 1024 x 1024 rays across the pupil, 64 times as many as before.
- `multiply_by_diffraction_limit` on, as before and as RayCrafter's is.

No ZOS-API setting for the frequency step is known here (the script sets none): Zemax chooses it. In
every Geometric MTF it has made here (12 designs), the step is the smallest 1, 2 or 5 times a power
of ten that is at least a hundredth of the maximum frequency. So 100 cycles/mm should give a step of
1 cycles/mm and 100 frequencies (before: 5 and 78).

**Expected:** if Zemax's coarse sampling caused the Fails, its new curve comes within 0.03 of
RayCrafter's at every field, as the pass rule above asks. If it is still more than 0.03 away, the
cause is not the sampling, and #256 stays open. The settings changed, so `--pending` runs the whole
design again; nothing else was changed, so the other analyses should repeat. No verdict changes
until that run.

## Result: Zemax run of 2026-12-23 (eb40f33ac), RayCrafter dev 54b0ced7

**The pass fails at every field.** At Zemax's own frequencies (every 5 cycles/mm), RayCrafter's geometric MTF is up to 0.062, 0.063 and 0.065 from Zemax's at 0, 0.25 and 0.5 degrees. The gap is largest at 10 cycles/mm, where Zemax's curve dips (on the axis RayCrafter 0.268, Zemax 0.206, Zemax's FFT MTF 0.265). Scored against Zemax's plotted curve: 0.1002, 0.0960 and 0.0866. The row Fails. Cause not located ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)): Zemax computes its Geometric MTF at only 80 to 100 round steps up to `mtf_max_per_mm`, and where it differs, Zemax's own FFT MTF is mostly nearer RayCrafter's. RayCrafter's curve does not change with a finer pupil grid (129 to 513 rays across).
