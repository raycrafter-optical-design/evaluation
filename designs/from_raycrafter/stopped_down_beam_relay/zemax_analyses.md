# Zemax analyses: Stopped-down relay: Collimate

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

A 10 mm beam at 555 nm cut to 1.001 mm by an aperture in front of two ideal 100 mm lenses, saved at the 200 mm gap RayCrafter's Collimate found. It once set that gap to 0 mm (raycrafter #193).

The file is saved at the gap Collimate found (200 mm), so Zemax's rays show whether that gap collimates. The comparison then sets the gap to 190 mm and runs Collimate again.

The aperture is 1.001 mm rather than 1 mm so that the tenth ring of Zemax's pupil grid, at
0.5 mm, is inside it and not on its edge.

## What is compared

`cut_beam` in the settings selects the comparison of `from_raycrafter/cut_beam.py`. The grid has
100 rings, of which the middle 10 (331 rays) get through. From those rays: the radius of the light
at the image, and the divergence, which must be zero.
RayCrafter's rays cannot be paired with Zemax's, as it fits its own pattern to the opening.

## What may not work in Zemax

Zemax's own RMS analyses sample the whole pupil, so they may find few rays or none here. They are
still asked for, so that what Zemax says is on record; no verdict uses them.

## Known beforehand

RayCrafter finds the edge of the opening only to about 1/20 of its width, so sizes measured from
its rays are expected to be a few percent small.
