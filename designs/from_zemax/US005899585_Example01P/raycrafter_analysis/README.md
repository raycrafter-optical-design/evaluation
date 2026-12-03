# RayCrafter analysis: US005899585_Example01P

RayCrafter (its `dev` branch, at the commit pinned in `pyproject.toml` and recorded in the results; not the release on PyPI) against our own Zemax run of the file as written (`own_fields`). Regenerate with
`uv run python -m evaluation_tools.from_zemax.compare_raycrafter designs/from_zemax/US005899585_Example01P`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, import notes, the field angles of both programs, and every number beside Zemax's |
| `figs/ray_fan.png`, `figs/rms_vs_field.png`, `figs/wavefront_vs_field.png` | RayCrafter's own plots, with Zemax's points over them |
