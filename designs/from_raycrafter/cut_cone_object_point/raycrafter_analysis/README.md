# RayCrafter analysis: cut_cone_object_point

RayCrafter (at the version and commit recorded in the results) on the `.raycrafter` project, against our Zemax run of the `.zmx` exported from it. Regenerate with `uv run python -m evaluation_tools.from_raycrafter.compare_zemax cut_cone_object_point`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, and every number beside Zemax's |
| `figs/layout.png` | RayCrafter's ray diagram |
| `figs/spots.png` | Spot diagrams about the chief ray, both programs |
| `figs/stopped_rays.png` | The pupil: which rays get through |
| `figs/height_distortion.png` | Distortion against object height, both programs |
| `figs/grid_distortion.png` | Image of a grid, both programs, and the difference in distortion |
| `figs/image_simulation.png` | A chessboard imaged by RayCrafter and by Zemax (three ways) |
| `figs/mtf_field_1.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/colour_mtf_field_1.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/mtf_field_2.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/colour_mtf_field_2.png` | RayCrafter's own plot, with Zemax's points over it |
