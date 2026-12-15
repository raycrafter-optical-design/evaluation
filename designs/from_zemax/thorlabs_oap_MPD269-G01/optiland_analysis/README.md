# Optiland analysis: thorlabs_oap_MPD269-G01

Optiland as released (the version is in `results.json`) on the file. No Zemax run yet, so no
comparison. Regenerate with
`uv run python -m evaluation_tools.from_zemax.analyze_zmx designs/from_zemax/thorlabs_oap_MPD269-G01`.

| File | What it is |
|---|---|
| `results.json` | Versions, first order, the RMS spot, chief ray and fraction of rays through at each field |
| `MPD269-G01-Zemax-ZMX_utf8.zmx` | The file as Optiland read it: UTF-8, with the `SCBD` decentre expanded into a coordinate break |
| `figs/` | Layout and spot figures |
