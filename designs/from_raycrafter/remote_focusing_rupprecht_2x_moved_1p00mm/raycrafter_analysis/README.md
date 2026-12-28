# RayCrafter analysis: remote_focusing_rupprecht_2x_moved_1p00mm

RayCrafter (at the version and commit recorded in the results) on the `.raycrafter` project, against our Zemax run of the `.zmx` exported from it. Regenerate with `uv run python -m evaluation_tools.from_raycrafter.compare_zemax remote_focusing_rupprecht_2x_moved_1p00mm`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, and every number beside Zemax's |
| `figs/layout.png` | RayCrafter's ray diagram |
| `figs/spots.png` | Spot diagrams about the chief ray, both programs |
| `figs/ray_differences.png` | Rays both traced: worst difference at the image |
| `figs/layout_3d.png` | RayCrafter's 3D scene from three sides |
| `figs/mtf_field_1.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/colour_mtf_field_1.png` | RayCrafter's own plot, with Zemax's points over it |
| `figs/strehl_zemax_spread.png` | Strehl ratio against field: each of Zemax's own numbers, the band between them, and RayCrafter's |
| `predictions_check.json` | Zemax against the numbers predicted before its run, written by `from_raycrafter/instrument_check.py` |
| `causes_check.json` | Why some numbers differ from Zemax's, each cause put to a test by `from_raycrafter/instrument_causes.py` |
