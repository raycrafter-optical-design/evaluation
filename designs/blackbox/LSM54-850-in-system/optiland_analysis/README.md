# Surrogate in Optiland: LSM54-850-in-system

Written by `python -m evaluation_tools.blackbox.compare_zemax`: the black box's surrogate (`evaluation_tools/blackbox/`), as one surface of an Optiland system with Zemax's other surfaces, compared with `../Zemax_reference_output/`. Not the vendor's file: Optiland cannot read a black box (`vendor_files` in the JSON).

| File | What |
|---|---|
| `figs/zemax_own_fields_diffraction.png` | figure (see the design's page) |
| `figs/zemax_own_fields_fields.png` | figure (see the design's page) |
| `zemax_comparison.json` | both tools' numbers side by side, the surrogate used, and what Optiland does with the vendor's files |
