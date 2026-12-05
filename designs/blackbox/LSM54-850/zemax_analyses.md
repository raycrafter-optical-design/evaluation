# Zemax analyses: Thorlabs LSM54-850 (black box, forward direction)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Thorlabs' forward black-box file of the LSM54-850 ([product page](https://www.thorlabs.com/item/LSM54-850)),
`LSM54-850-Zemax-ZAR---Forward-Black-Box.zar`, unchanged. It is not in git: it goes in `vendor/`. The script unpacks it, gives Zemax its
black box (`.ZBB`) and loads `STN012326-S02.zmx`. The file has an entrance pupil of 6 mm on a flat stop in
front of the lens (the scan mirror's place), fields at 0, 10.25 and 14.5 degrees, and wavelengths
0.75, 0.85 and 0.95 um (primary 0.85). Zemax traces through the box without showing what is inside.

## What it is for

Evaluation #33: the surrogate fitted to rays through this box (`evaluation_tools/blackbox/`), as
one surface of an Optiland system, must give what Zemax gives through the box itself. The run is
`own_fields`, at the file's primary wavelength: spot diagrams, ray and OPD fans, wavefront maps,
FFT MTF (to 130 cycles/mm, about the cutoff at this F-number) and Huygens PSF at each field, and
RMS spot, RMS wavefront, Strehl ratio, field curvature and distortion against field.

Not yet asked for: footprints (the script records them only for designs made in RayCrafter), and
wavelengths other than the primary. On the LSM boxes Zemax's `RSCE`/`RWCE` operands disagree with
its own traced rays by up to 30 % (cause not found), so the comparison is against Zemax's rays and
analysis windows; this run gives a third opinion on that.
