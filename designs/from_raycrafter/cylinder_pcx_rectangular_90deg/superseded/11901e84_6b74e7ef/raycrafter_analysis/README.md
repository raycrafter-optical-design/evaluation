# RayCrafter analysis: cylinder_pcx_rectangular_90deg

RayCrafter (at the version and commit recorded in the results) on the `.raycrafter` project, against our Zemax run of the `.zmx` exported from it. Regenerate with `uv run python -m evaluation_tools.from_raycrafter.compare_zemax cylinder_pcx_rectangular_90deg`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, and every number beside Zemax's |
| `figs/layout.png` | RayCrafter's ray diagram |
| `figs/spots.png` | Spot diagrams about the chief ray, both programs |
| `figs/stopped_rays.png` | The pupil: which rays get through |
| `figs/grid_distortion.png` | Image of a grid, both programs, and the difference in distortion |
| `figs/rms_vs_field.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/wavefront_vs_field.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/distortion.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/field_curvature.png` | RayCrafter's own plot, with Zemax's points over it |
