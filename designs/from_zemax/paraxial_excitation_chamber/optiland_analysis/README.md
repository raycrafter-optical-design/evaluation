# Optiland analysis: paraxial_excitation_chamber

Our best attempt to make Optiland (0.6.3) reproduce Zemax for `../Paraxial-NA0.15-f50mm-n1.52-30mm.ZMX`, with the file preparation and patches of `evaluation_tools/from_zemax/load_system.py`. Regenerate with `analyze_zmx` and then `compare_optiland` on this design (see the root README).

| File | What it is |
|---|---|
| `results.json` | `analyze_zmx`: prescription, semi-diameter check, spots, wavefront probe |
| `zemax_comparison.json` | `compare_optiland`: Optiland against our own Zemax run |
| `*_utf8.zmx` | The copy of the Zemax file Optiland reads |
| `figs/layout.png`, `figs/spots.png`, `figs/rms_spot.png` | Layout, spot diagrams and RMS spot radius |
| `figs/zemax_own_fields_fields.png`, `figs/zemax_own_fields_diffraction.png` | Optiland and Zemax against field, and MTF and PSF |
