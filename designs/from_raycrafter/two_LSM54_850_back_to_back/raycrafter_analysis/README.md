# RayCrafter analysis: two_LSM54_850_back_to_back

RayCrafter (at the version and commit recorded in the results) on the `.raycrafter` project, against our Zemax run of the `.zmx` exported from it. Regenerate with `uv run python -m evaluation_tools.from_raycrafter.compare_zemax two_LSM54_850_back_to_back`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, and every number beside Zemax's |
| `figs/layout.png` | RayCrafter's ray diagram |
| `figs/spots.png` | Spot diagrams about the chief ray, both programs |
| `figs/ray_differences.png` | Rays both traced: worst difference at the image |
| `figs/grid_distortion.png` | Image of a grid, both programs, and the difference in distortion |
| `figs/wavefront_vs_field.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/distortion.png` | RayCrafter's own plot, with Zemax's points over it |
| `predictions_check.json` | Zemax against the numbers predicted before its run, written by `from_raycrafter/scan_lens_pair_check.py` |
