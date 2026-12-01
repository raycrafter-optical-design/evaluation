# Optiland analysis: twinkle_collection

Our best attempt to make Optiland (0.6.3) reproduce what Zemax stores for `../collection_optics.ZMX`, with the local workarounds in `evaluation_tools/from_zemax/zemax_text.py` and `load_system.py` (tilted surfaces, pickups, galvo configurations, thin-lens patch). Regenerate everything with
`uv run python -m evaluation_tools.from_zemax.analyze_zmx designs/from_zemax/twinkle_collection`.

| File | What it is |
|---|---|
| `results.json` | All numbers behind the page: prescription, semi-diameter check, spots, scan, wavefront probe |
| `figs/relative_illumination.png` | Zemax relative illumination (digitised) against the Optiland pupil fraction |
| `model.glb` | 3D model (glTF binary) for the page's interactive viewer |
| `*_utf8.zmx` | UTF-8 copy of the Zemax file as Optiland reads it (tilted surfaces expanded to coordinate breaks) |
| `figs/layout.png` | Layout drawn by `draw_layout.py` from Optiland geometry: glass, mirrors, rays (Optiland's `draw` mangles folds) |
| `figs/layout_3d.png` | Render from Optiland's VTK 3D viewer |
| `figs/spots.png`, `figs/rms_spot.png` | Spot diagrams and RMS spot radius |
