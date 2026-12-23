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

## Result: Zemax run of 2026-12-23 (eb40f33ac), RayCrafter dev 54b0ced7

**The pass fails at 1 degree.** At Zemax's own frequencies (every 20 cycles/mm), RayCrafter's geometric MTF is up to 0.28 from Zemax's (0.058 against 0.335 at 20 cycles/mm, sagittal; Zemax's FFT MTF there is 0.090). Scored against Zemax's plotted curve, the gap is 0.4704. On the axis, near the diffraction limit, they agree within 0.0054. The row "Geometric MTF, every field" Fails. Cause not located ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)): Zemax computes its Geometric MTF at only 80 to 100 round steps up to `mtf_max_per_mm`, and where it differs, Zemax's own FFT MTF is mostly nearer RayCrafter's. RayCrafter's curve does not change with a finer pupil grid (129 to 513 rays across).
