# Zemax analyses: TWINKLE tube lens, exported by RayCrafter

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

The TWINKLE tube lens imported into RayCrafter with its fold mirror and curved image and exported again: 0, 0.5 and 1 degree at 920 nm.

## What is tested ([raycrafter #159](https://github.com/raycrafter-optical-design/raycrafter/issues/159))

A fold out of the side plane and a curved image, read and written again by RayCrafter. The mirror clips the beam off axis.

## Footprint diagram ([raycrafter #238](https://github.com/raycrafter-optical-design/raycrafter/issues/238))

Zemax's Footprint Diagram (all fields, the primary wavelength) at surface 5, the front of the first tube lens, which is the stop (element 1), as `as_exported/footprint_surface_5.txt` (Ray X and Y Min and Max, Max Radius), and the rays round the rim of each field's pupil traced to it (`footprint_rim_rays_surface_5.csv`, the same 121 pupil points as RayCrafter's `Bench.footprint_diagram`). The galvo mirror is 150 mm before the lens, so a scanned beam is shifted and clipped by the mirror before it reaches the stop: a footprint where rays are stopped earlier than the surface, which tests that both programs lose the same rim rays. Tests `Bench.footprint_diagram`. Only the surfaces named in `zemax_analyses.json` (`footprint`) are done; a fold mirror cannot be (RayCrafter's footprint declines a tilted face), nor can a design whose cut beam is compared ray by ray (`cut_beam`).
