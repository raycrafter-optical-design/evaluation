# RayCrafter analysis: thorlabs_oap_MPD129-G01

RayCrafter (its `dev` branch, at the commit pinned in `pyproject.toml` and recorded in the results;
not the release on PyPI) on Thorlabs' file as authored. It refuses the file, so its refusal is all
there is, and it needs no Zemax run. Regenerate with
`uv run python -m evaluation_tools.from_zemax.compare_raycrafter designs/from_zemax/thorlabs_oap_MPD129-G01`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, and RayCrafter's message refusing the file (`import_refused`) |
