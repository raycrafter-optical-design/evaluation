# RayCrafter analysis: scan_system_SL50_TL200_Cousa

RayCrafter (at the version and commit recorded in the results) on the `.raycrafter` project, against our Zemax run of the `.zmx` exported from it. Regenerate with `uv run python -m evaluation_tools.from_raycrafter.compare_zemax scan_system_SL50_TL200_Cousa`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, and every number beside Zemax's |
| `figs/layout.png` | RayCrafter's ray diagram |
| `figs/spots.png` | Spot diagrams about the chief ray, both programs |
| `figs/ray_differences.png` | Rays both traced: worst difference at the image |
| `figs/layout_3d.png` | RayCrafter's 3D scene from three sides |
| `figs/stopped_rays.png` | The pupil: which rays get through |
| `figs/mtf_field_1.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/colour_mtf_field_1.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/strehl_zemax_spread.png` | Strehl ratio against field: each of Zemax's own numbers, the band between them, and RayCrafter's |
