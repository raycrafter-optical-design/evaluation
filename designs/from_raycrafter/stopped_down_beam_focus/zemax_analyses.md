# Zemax analyses: Stopped-down beam: autofocus

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. First run on 2026-12-02 (OpticStudio 24.1.3).

## The design

A 10 mm beam at 555 nm cut to 1.001 mm by an aperture 5 mm in front of an ideal 50 mm lens, with the image plane 10 mm behind the focus. RayCrafter's autofocus once sent it 1 mm behind the lens (raycrafter #129).

The image plane is at 160 mm, 10 mm behind the focus, so that there is a spot to compare and autofocus has somewhere to go (150 mm).

The aperture is 1.001 mm rather than 1 mm so that the tenth ring of Zemax's pupil grid, at
0.5 mm, is inside it and not on its edge.

## What is compared

`cut_beam` in the settings selects the comparison of `from_raycrafter/cut_beam.py`. The grid has
100 rings, of which the middle 10 (331 rays) get through. From those rays: the radius of the light
at the image, the RMS spot, the divergence and the plane of smallest RMS spot (against autofocus).
RayCrafter's rays cannot be paired with Zemax's, as it fits its own pattern to the opening.

## Zemax's own RMS numbers

They are on record in `fields.csv` and the RMS analyses; no verdict uses them, as they are not
sure to sample only the light that gets through. For this design its RMS spot operand gives 0.707 mm, ten times what its own traced rays
show (0.0709 mm): about what the whole, unstopped beam would give.

## The edge of the opening

RayCrafter finds it by probing. In the first comparison (2026-12-02) its sizes were 2.5 to 3 %
small; with the finer search of raycrafter #197 they agree within 1 %.
