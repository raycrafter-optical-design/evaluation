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

## Wider sampling

The box is sampled again, to 16 deg, the pupil as it was (now 12.7 deg; `blackbox/sampling_domain.py`), as 99 % of its own beam still passed
near the edge, so where the light falls off is not known (a precaution).
`wide_fields` names fields near the new edge, 15 deg. `sample_blackbox.py` traces them with the samples
(`reference_wide_w...`); they are no step of `make_zemax_reference.py`, as Zemax's ray trace takes no field beyond the
file's own. Zemax's error code of every ray is kept. Every blocked ray so far had error 6, also those the rim
plainly stops; another code would mean another cause. If the rays stop before the new edge, that is a result.

**The new fit replaces the old one only if** it passes evaluation #33's limits (`fit_blackbox.py`) **and** is no worse than
the old one within the old range, both measured on the old samples' test rays: image, path, and rays wrongly passed or
blocked. The old samples are kept where they are, under the archive's name.

### Result: fitted again on 2026-12-26

Zemax's samples of 2026-12-25 were fitted to 16 degrees (12.7 before), with
`--transfer-order 8`. The fit passes every limit of #33 over the whole range. RMS errors on Zemax
test rays in neither fit (image um, path waves):

| | Fit before | New fit |
|---|---|---|
| Inside the old range | 2.1e-5, 6.3e-6 | 2.7e-6, 7.6e-7 |
| In the new part | not traced | 2.5e-6, 4.1e-7 |

At 15 degrees (`wide_fields`) Zemax gives no ray to compare, as the lens stops the chief ray.

RayCrafter has the new fit once the pin moves; the numbers on the page are of the fit before until then.
