# RayCrafter analysis: twinkle_excitation

RayCrafter (its `dev` branch, at the commit pinned in `pyproject.toml` and recorded in the results; not the release on PyPI) against our own Zemax run of the file as authored, at each of its galvo angles. There is no field sweep (the tilted plate rules it out), so there are no field plots. Regenerate with
`uv run python -m evaluation_tools.from_zemax.compare_raycrafter designs/from_zemax/twinkle_excitation`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, import notes, and the chief ray, RMS spot and RMS wavefront at each galvo angle beside Zemax's; under `placed_as_in_zemax`, the same with RayCrafter's objective and image where Zemax's surfaces have them (`zemax_axis_offset_mm`), and with Zemax's phase at the ideal lens (`raycrafter`: both; `raycrafter_own_lens_phase`: the move alone; `raycrafter_own_place`: the phase alone) |
