# RayCrafter analysis: relay_custom_spha

RayCrafter (its `dev` branch, at the commit pinned in `pyproject.toml` and recorded in the results; not the release on PyPI) against our own Zemax run. Regenerate with
`uv run python -m evaluation_tools.from_zemax.compare_raycrafter designs/from_zemax/relay_custom_spha`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, import notes, and every number beside Zemax's |
| `figs/ray_fan.png` | RayCrafter's ray fan, with Zemax's rays carried 1 mm on to its image |
