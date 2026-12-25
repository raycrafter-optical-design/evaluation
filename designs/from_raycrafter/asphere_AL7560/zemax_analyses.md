# Zemax analyses: Asphere AL7560

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Thorlabs AL7560, with high-order terms below 1e-16, the right way round, under a collimated 60 mm beam at 587.6 nm, 0 and 1 degree, image at RayCrafter's autofocus.

## What is tested ([raycrafter #160](https://github.com/raycrafter-optical-design/raycrafter/issues/160))

RayCrafter's ZMX export of an asphere (it writes the PARM lines itself), and the rays through it traced by both programs.

## Geometric MTF ([raycrafter #551](https://github.com/raycrafter-optical-design/raycrafter/issues/551); evaluation #225, WP8)

At 1 degree the aberrations are too large for a diffraction MTF, so RayCrafter (since raycrafter
#551) gives its geometric MTF there: from where the rays land, times the diffraction limit. It is
compared only with Zemax's Geometric MTF, asked for here (`sampling.geometric_mtf`: a 128 x 128
pupil of rays, "Multiply by diffraction limit" on, to the design's `mtf_max_per_mm`).

**Pass:** RayCrafter's geometric MTF within 0.03 of Zemax's at every one of its frequencies up to
Zemax's last, both azimuths, at those fields.

### Zemax's settings for the re-run ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256))

Zemax's first Geometric MTF (Rob's run eb40f33ac, 2026-12-23: 128 x 128 rays, to the design's
`mtf_max_per_mm`, 1830 cycles/mm, which Zemax sampled every 20 cycles/mm, 92 frequencies) differed
from RayCrafter's by more than 0.03 (0.47 at 1 degree, as scored), the worst at Zemax's first or
second frequency. The geometric MTF of a spot many waves wide falls to near 0 far below the
diffraction cutoff, so Zemax had few samples where the curve falls. RayCrafter's curve does not move
with its own ray grid (#256), so Zemax is asked again, with finer settings, before the row is scored
(`sampling.geometric_mtf`):

- `max_per_mm` 170 cycles/mm: about 8 / (RMS spot radius) at the worst field, 1 degree, where
  Zemax's own RMS spot radius (centroid) is 47.8 µm (8 / 0.0478 mm = 167.3 cycles/mm). By then the
  curve has fallen to near 0. RayCrafter's own geometric MTF goes to at most 8 / (its RMS spot
  radius) too.
- `sample_size` `S_1024x1024`: 1024 x 1024 rays across the pupil, 64 times as many as before.
- `multiply_by_diffraction_limit` on, as before and as RayCrafter's is.

No ZOS-API setting for the frequency step is known here (the script sets none): Zemax chooses it. In
every Geometric MTF it has made here (12 designs), the step is the smallest 1, 2 or 5 times a power
of ten that is at least a hundredth of the maximum frequency. So 170 cycles/mm should give a step of
2 cycles/mm and 85 frequencies (before: 20 and 92). It did.

**Expected:** if Zemax's coarse sampling caused the Fails, its new curve comes within 0.03 of
RayCrafter's at every field, as the pass rule above asks. If it is still more than 0.03 away, the
cause is not the sampling, and #256 stays open. The axis, near the diffraction limit, is now checked
only up to 170 cycles/mm, not to its cutoff; it passed to the cutoff before (0.0053, a spot of 2.5
µm RMS), and RayCrafter's curve there runs to the cutoff, so it is compared at Zemax's frequencies, up to 170 cycles/mm. The settings changed, so `--pending` runs the whole design again; nothing
else was changed, so the other analyses should repeat. The result is below.

## Result: Zemax's re-run of 2026-12-23 (b4adadd7b), RayCrafter dev 54b0ced7

**The pass holds at both fields.** At Zemax's frequencies (every 2 cycles/mm to 170), RayCrafter's geometric MTF is within 0.0058 of Zemax's on the axis and 0.0147 at 1 degree (tangential, 6 cycles/mm: 0.356 against 0.341). The row "Geometric MTF, every field" is Partial against the MTF's 0.005 match limit. Scored at Zemax's own frequencies (its `geometric_mtf.txt`), as far as RayCrafter's curve goes, as the pass rule says; before, the row used Zemax's plot series between them. Zemax's first run (eb40f33ac: every 20 cycles/mm to 1830, 128 x 128 rays) was 0.28 away at 1 degree at its own frequencies (scored 0.4704), so that Fail was Zemax's coarse sampling ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)). **Worked out at Zemax's frequencies** ([evaluation #253](https://github.com/raycrafter-optical-design/evaluation/issues/253)): RayCrafter's transfer at each of them, no longer read by straight lines between its own points, is within 0.0056 and 0.0190 of Zemax's (1 degree, tangential, 2 cycles/mm, Zemax's first step: 0.883 against 0.864). It agrees with the transfer of Zemax's own rays (`rays_at_image.csv`) to 0.0013 at every frequency, so what is left is Zemax's ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)).
