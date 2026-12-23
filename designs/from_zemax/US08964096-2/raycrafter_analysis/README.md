# RayCrafter analysis: US08964096-2

RayCrafter (its `dev` branch, at the commit pinned in `pyproject.toml` and recorded in the results; not the release on PyPI) against our own Zemax run of the file as written (`own_fields`). Regenerate with
`uv run python -m evaluation_tools.from_zemax.compare_raycrafter designs/from_zemax/US08964096-2`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, import notes, the field angles of both programs, and every number beside Zemax's |
| `figs/rms_vs_field.png`, `figs/wavefront_vs_field.png` | RayCrafter's own plots, with Zemax's points over them |
| `figs/layout.png` | RayCrafter's ray diagram, the page's layout, as Optiland refuses the file |
