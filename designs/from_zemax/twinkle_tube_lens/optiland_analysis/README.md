# Optiland analysis: twinkle_tube_lens

Our best attempt to make Optiland (0.6.3) reproduce what Zemax stores for `../just_tubelens.ZMX`, with the local workarounds in `evaluation_tools/from_zemax/zemax_text.py` and `load_system.py` (tilted surfaces, pickups, galvo configurations, thin-lens patch). Regenerate everything with
`uv run python -m evaluation_tools.from_zemax.analyze_zmx designs/from_zemax/twinkle_tube_lens`.

| File | What it is |
|---|---|
| `results.json` | All numbers behind the page: prescription, semi-diameter check, spots, scan, wavefront probe |
| `figs/chief_ray_position.png` | Chief-ray position on the image plane against galvo angle |
| `model.glb` | 3D model (glTF binary) for the page's interactive viewer |
| `*_utf8.zmx` | UTF-8 copy of the Zemax file as Optiland reads it (tilted surfaces expanded to coordinate breaks) |
| `figs/layout.png` | Layout drawn by `draw_layout.py` from Optiland geometry: glass, mirrors, rays (Optiland's `draw` mangles folds) |
| `figs/layout_3d.png` | Render from Optiland's VTK 3D viewer |
| `figs/spots.png`, `figs/rms_spot.png` | Spot diagrams and RMS spot radius |
| `zemax_comparison.json` | Optiland against our own Zemax run (`compare_optiland.py`): glasses, geometry, rays, OPD, first order, spots, wavefront, MTF, PSF, distortion, field curvature |
| `figs/zemax_galvo_scan.png`, `figs/zemax_galvo_spots.png` | The galvo scan of the file as authored, Optiland and Zemax |
| `figs/zemax_field_sweep_*.png`, `figs/zemax_field_sweep_flat_image_*.png` | Field sweeps, Optiland and Zemax: `_fields` (RMS, field curvature, distortion), `_diffraction` (MTF, PSF) |
