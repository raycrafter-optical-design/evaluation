# RayCrafter analysis: double_pass_relay_1300nm

RayCrafter (its `dev` branch, at the commit pinned in `pyproject.toml` and recorded in the results;
not the release on PyPI) against our own Zemax run. Regenerate with
`uv run python -m evaluation_tools.from_zemax.compare_raycrafter designs/from_zemax/double_pass_relay_1300nm`
and `uv run python -m evaluation_tools.from_zemax.configuration_import`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | The file as written (configuration 2, `own_fields`): versions, import notes and every number beside Zemax's; `parallel_light` is beside Zemax's run with Afocal Image Space ticked (`own_fields_afocal`) |
| `configuration_import.json` | Both configurations: the editor's rows and the pickups as Zemax applies them, the numbers, and Zemax's saved copy read back |
| `figs/ray_fan.png` | RayCrafter's own plot, with Zemax's points over it |
