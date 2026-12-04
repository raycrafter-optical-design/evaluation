# RayCrafter analysis: paraxial_excitation_chamber

RayCrafter (its `dev` branch, at the commit pinned in `pyproject.toml` and recorded in the results; not the release on PyPI) against our own Zemax run. Regenerate with
`uv run python -m evaluation_tools.from_zemax.compare_raycrafter designs/from_zemax/paraxial_excitation_chamber`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, import notes, and every number beside Zemax's |
| `figs/rms_vs_field.png`, `distortion.png`, `ray_fan.png`, `mtf_field_N.png` | RayCrafter's own plots, with Zemax's points over them |
| `figs/psf_section.png` | RayCrafter's PSF against Zemax's Huygens PSF: a section through the peak at each field (not scored) |
