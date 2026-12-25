# RayCrafter analysis: partly_filled_stop_aperture_in_front

RayCrafter (at the version and commit recorded in the results) on the `.raycrafter` project, against our Zemax run of the `.zmx` exported from it. Regenerate with `uv run python -m evaluation_tools.from_raycrafter.compare_zemax partly_filled_stop_aperture_in_front`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, and every number beside Zemax's |
| `figs/layout.png` | RayCrafter's ray diagram |
| `figs/spots.png` | Spot diagrams about the chief ray, both programs |
| `figs/ray_differences.png` | Rays both traced: worst difference at the image |
| `figs/footprint_surface_2.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/rms_vs_field.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/wavefront_vs_field.png` | RayCrafter's own plot, with Zemax's points over it |
