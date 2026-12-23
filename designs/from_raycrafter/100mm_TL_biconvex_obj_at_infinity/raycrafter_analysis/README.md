# RayCrafter analysis: 100mm_TL_biconvex_obj_at_infinity

RayCrafter (at the version and commit recorded in the results) on the `.raycrafter` project, against our Zemax run of the `.zmx` exported from it. Regenerate with `uv run python -m evaluation_tools.from_raycrafter.compare_zemax 100mm_TL_biconvex_obj_at_infinity`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, and every number beside Zemax's |
| `figs/layout.png` | RayCrafter's ray diagram |
| `figs/spots.png` | Spot diagrams about the chief ray, both programs |
| `figs/ray_differences.png` | Rays both traced: worst difference at the image |
| `figs/grid_distortion.png` | Image of a grid, both programs, and the difference in distortion |
| `figs/image_simulation.png` | A chessboard imaged by RayCrafter and by Zemax (three ways) |
| `figs/rms_vs_field.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/wavefront_vs_field.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/distortion.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/field_curvature.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/mtf_field_1.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/colour_mtf_field_1.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/mtf_field_2.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/colour_mtf_field_2.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/mtf_field_3.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/colour_mtf_field_3.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/mtf_field_4.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/colour_mtf_field_4.png` | RayCrafter's own plot, with Zemax's points over it |
