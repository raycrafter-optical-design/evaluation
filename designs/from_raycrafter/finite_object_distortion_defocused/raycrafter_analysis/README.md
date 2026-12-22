# RayCrafter analysis: finite_object_distortion_defocused

RayCrafter (at the version and commit recorded in the results) on the `.raycrafter` project, against our Zemax run of the `.zmx` exported from it. Regenerate with `uv run python -m evaluation_tools.from_raycrafter.compare_zemax finite_object_distortion_defocused`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, and every number beside Zemax's |
| `figs/layout.png` | RayCrafter's ray diagram |
| `figs/spots.png` | Spot diagrams about the chief ray, both programs |
| `figs/ray_differences.png` | Rays both traced: worst difference at the image |
| `figs/height_distortion.png` | Distortion against object height, both programs |
| `figs/grid_distortion.png` | Image of a grid, both programs, and the difference in distortion |
| `figs/image_simulation.png` | A chessboard imaged by RayCrafter and by Zemax (three ways) |
