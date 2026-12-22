# RayCrafter analysis: objective_olympus_uplsapo10x

RayCrafter (at the version and commit recorded in the results) on the `.raycrafter` project, against our Zemax run of the `.zmx` exported from it. Regenerate with `uv run python -m evaluation_tools.from_raycrafter.compare_zemax objective_olympus_uplsapo10x`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, and every number beside Zemax's |
| `figs/layout.png` | RayCrafter's ray diagram |
| `figs/spots.png` | Spot diagrams about the chief ray, both programs |
| `figs/ray_differences.png` | Rays both traced: worst difference at the image |
| `figs/stopped_rays.png` | The pupil: which rays get through |
| `figs/footprint_surface_1.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/footprint_surface_3.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/footprint_surface_17.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/height_distortion.png` | Distortion against object height, both programs |
| `figs/grid_distortion.png` | Image of a grid, both programs, and the difference in distortion |
