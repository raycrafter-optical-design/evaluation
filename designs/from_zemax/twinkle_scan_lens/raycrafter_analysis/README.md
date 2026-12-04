# RayCrafter analysis: twinkle_scan_lens

RayCrafter (its `dev` branch, at the commit pinned in `pyproject.toml` and recorded in the results; not the release on PyPI) against our own Zemax run: on the file's curved image, which RayCrafter imports flat and so fails, and on the systems with a flat image. Regenerate with
`uv run python -m evaluation_tools.from_zemax.compare_raycrafter designs/from_zemax/twinkle_scan_lens`.

| File | What it is |
|---|---|
| `zemax_comparison.json` | Versions, import notes, and every number beside Zemax's |
| `figs/rms_vs_field.png`, `wavefront_vs_field.png`, `distortion.png`, `field_curvature.png` | RayCrafter's own plots, with Zemax's points over them |
| `figs/mtf_field_N.png`, `figs/colour_mtf_field_N.png` | RayCrafter's two MTF plots for the first, third and fifth field, with Zemax's |
| `figs/psf_section.png` (`curved_psf_section.png`) | RayCrafter's PSF against Zemax's Huygens PSF: a section through the peak at each field (not scored) |
| `figs/galvo_scan.png` | The galvo scan, with beams at the equivalent angles |
| `figs/curved_*.png` | The same plots on the file's curved image: the failure |
