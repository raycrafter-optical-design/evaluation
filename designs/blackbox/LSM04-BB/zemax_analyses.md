# Zemax analyses: Thorlabs LSM04-BB (black box, forward direction)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Thorlabs' forward black-box file of the LSM04-BB ([product page](https://www.thorlabs.com/item/LSM04-BB)),
`LSM04-BB-Zemax-ZAR---Forward-Black-Box.zar`, unchanged. It is not in git: it goes in `vendor/`. The script unpacks it, gives Zemax its
black box (`.ZBB`) and loads `LSM04-BB Black Box.zmx`. The file has an entrance pupil of 4 mm on a flat stop in
front of the lens (the scan mirror's place), fields at 0, 7.5 and 10.6 degrees, and wavelengths
0.81, 0.85 and 0.89 um (primary 0.85). Zemax traces through the box without showing what is inside.

## What it is for

Evaluation #33: the surrogate fitted to rays through this box (`evaluation_tools/blackbox/`), as
one surface of an Optiland system, must give what Zemax gives through the box itself. The run is
`own_fields`, at the file's primary wavelength: spot diagrams, ray and OPD fans, wavefront maps,
FFT MTF (to 90 cycles/mm, about the cutoff at this F-number) and Huygens PSF at each field, and
RMS spot, RMS wavefront, Strehl ratio, field curvature and distortion against field.

Also asked for (second run, 2026-12-05): footprints at the stop and just after the box, and rays
at the other wavelengths (`scan_wavelengths`). Zemax's `RSCE`/`RWCE` operands, which on the LSM
boxes disagreed with its own traced rays by up to 30 %, are explained: those files have a Gaussian
apodization (`GFAC 1 1`), and the operands weight each ray by it (RMS spot by intensity, RMS
wavefront by amplitude). The comparison weights Optiland's rays the same way.
