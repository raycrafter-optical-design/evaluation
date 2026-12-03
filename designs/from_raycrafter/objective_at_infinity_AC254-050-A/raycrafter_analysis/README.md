# RayCrafter analysis: objective_at_infinity_AC254-050-A

RayCrafter (its `dev` branch, at the commit recorded in the results; not the release on PyPI) on the `.raycrafter` project, against our Zemax run of the `.zmx` exported from it. Regenerate with `uv run python -m evaluation_tools.from_raycrafter.compare_zemax objective_at_infinity_AC254-050-A`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, and every number beside Zemax's |
| `figs/layout.png` | RayCrafter's ray diagram |
| `figs/spots.png` | Spot diagrams about the chief ray, both programs |
| `figs/ray_differences.png` | Rays both traced: worst difference at the image |
| `figs/height_distortion.png` | Distortion against object height, both programs |
