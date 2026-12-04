# RayCrafter analysis: SMOD4.5

RayCrafter's own numbers for this design, from the folded file as authored, calculated by RayCrafter at
the commit pinned in `pyproject.toml`. How the design is set up is in `../raycrafter.json`.
Regenerate with
`uv run python -m evaluation_tools.from_zemax.analyze_raycrafter designs/from_zemax/SMOD4.5` (a few seconds), then
`uv run python -m evaluation_tools.build_summary`.

| File | What it is |
|---|---|
| `raycrafter_results.json` | Versions used, adjustments made, RayCrafter's import notes, the footprint numbers Zemax prints (`zemax_comparison`), and RMS wavefront and Strehl ratio against scan angle (`wavefront`) |
| `zemax_comparison.json` | RayCrafter's numbers against Zemax's for the page's plots, with `psf_sections` (where RayCrafter's and Zemax's PSF peaks are, how wide, their Strehl ratios) |
| `figs/psf_section.png` | RayCrafter's PSF against Zemax's Huygens PSF: a section through the peak at each field (not scored) |
