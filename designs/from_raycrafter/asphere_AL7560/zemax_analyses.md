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
pupil of rays, "Multiply by diffraction limit" on, to the design's `mtf_max_per_mm`). Until Zemax
has run it, the page shows that row with no verdict.

**Pass:** RayCrafter's geometric MTF within 0.03 of Zemax's at every one of its frequencies up to
Zemax's last, both azimuths, at those fields.
