# Optiland analysis: relay_custom_spha

Our best attempt to make Optiland (0.6.3) reproduce Zemax for `../Relay-f100-f100-custom-SphA.zmx`, with the file preparation and patches of `evaluation_tools/from_zemax/load_system.py`. Regenerate with `analyze_zmx` and then `compare_optiland` on this design (see the root README).

| File | What it is |
|---|---|
| `results.json` | `analyze_zmx`: prescription, semi-diameter check, spots, wavefront probe |
| `zemax_comparison.json` | `compare_optiland`: Optiland against our own Zemax run |
| `*_utf8.zmx` | The copy of the Zemax file Optiland reads |
| `figs/layout.png`, `figs/spots.png`, `figs/rms_spot.png` | Layout, spot diagrams and RMS spot radius |
| `figs/zemax_afocal_wavefront.png` | OPD against pupil radius: Zemax (afocal) and Optiland's two references |
