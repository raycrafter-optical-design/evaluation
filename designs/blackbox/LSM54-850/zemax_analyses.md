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

Also asked for (second run, 2026-12-05): footprints at the stop and just after the box, and rays
at the other wavelengths (`scan_wavelengths`). Zemax's `RSCE`/`RWCE` operands, which on the LSM
boxes disagreed with its own traced rays by up to 30 %, are explained: those files have a Gaussian
apodization (`GFAC 1 1`), and the operands weight each ray by it (RMS spot by intensity, RMS
wavefront by amplitude). The comparison weights Optiland's rays the same way.

## Wider sampling (waiting for Zemax)

The box is sampled again, to 21 deg, the pupil as it was (now 17.4 deg; `blackbox/sampling_domain.py`), as all but 0.1 % of its own beam still passed
near the edge, so where the light falls off is not known (a precaution).
`wide_fields` names fields near the new edge, 20 deg. `sample_blackbox.py` traces them with the samples
(`reference_wide_w...`); they are no step of `make_zemax_reference.py`, as Zemax's ray trace takes no field beyond the
file's own. Zemax's error code of every ray is kept. Every blocked ray so far had error 6, also those the rim
plainly stops; another code would mean another cause. If the rays stop before the new edge, that is a result.

**The new fit replaces the old one only if** it passes evaluation #33's limits (`fit_blackbox.py`) **and** is no worse than
the old one within the old range, both measured on the old samples' test rays: image, path, and rays wrongly passed or
blocked. The old samples are kept where they are, under the archive's name.
