# Optiland analysis: US005899585_Example01P

Optiland as released (the version is in `results.json`) on the file, and against our own Zemax run (`zemax_comparison.json`, written by `compare_optiland`). Regenerate with
`uv run python -m evaluation_tools.from_zemax.analyze_zmx designs/from_zemax/US005899585_Example01P`.

| File | What it is |
|---|---|
| `results.json` | Versions, first order, the RMS spot, chief ray and fraction of rays through at each field, and the stored semi-diameters beside Optiland's |
| `US005899585_Example01P_utf8.zmx` | The file as Optiland read it, in UTF-8 |
| `figs/layout.png`, `figs/layout_3d.png` | The layout, flat and in 3D |
| `figs/spots.png`, `figs/rms_spot.png` | Spot diagrams, and RMS spot against field |
| `zemax_comparison.json` | Optiland beside our own Zemax run of the file as written, number by number |
| `figs/zemax_own_fields_fields.png` | Optiland beside Zemax at each field (written by `compare_optiland`) |
