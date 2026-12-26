# Zemax analyses: Thorlabs SL50-2P2 (black box, forward direction)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Thorlabs' forward black-box file of the SL50-2P2 ([product page](https://www.thorlabs.com/item/SL50-2P2)),
`SL50-2P2-Zemax-ZAR---Forward-Direction.zar`, unchanged. It is not in git: it goes in `vendor/`. The script unpacks it, gives Zemax its
black box (`.ZBB`) and loads `SL50-2P2_BB.ZMX`. The file has an entrance pupil of 4 mm on a flat stop in
front of the lens (the scan mirror's place), fields at 0, 5, 9 and 11.5 degrees, and wavelengths
0.68, 0.8, 1.0, 1.3 and 1.6 um (primary 0.8). Zemax traces through the box without showing what is inside.

## What it is for

Evaluation #33: the surrogate fitted to rays through this box (`evaluation_tools/blackbox/`), as
one surface of an Optiland system, must give what Zemax gives through the box itself. The run is
`own_fields`, at the file's primary wavelength: spot diagrams, ray and OPD fans, wavefront maps,
FFT MTF (to 100 cycles/mm, about the cutoff at this F-number) and Huygens PSF at each field, and
RMS spot, RMS wavefront, Strehl ratio, field curvature and distortion against field.

Also asked for (second run, 2026-12-05): footprints at the stop and just after the box, and rays
at the other wavelengths (`scan_wavelengths`). Zemax's `RSCE`/`RWCE` operands, which on the LSM
boxes disagreed with its own traced rays by up to 30 %, are explained: those files have a Gaussian
apodization (`GFAC 1 1`), and the operands weight each ray by it (RMS spot by intensity, RMS
wavefront by amplitude). The comparison weights Optiland's rays the same way.

## Wider sampling

The box is sampled again, to 16.5 deg and a pupil radius of 6 mm (now 13.8 deg, 5 mm; `blackbox/sampling_domain.py`), as the corner of a galvo pair
scanned +-10 deg is at 14.1 deg (raycrafter #575).
`wide_fields` names fields near the new edge, 13.8, 14.1 and 16 deg on y and at (10.15, 10) deg. `sample_blackbox.py` traces them with the samples
(`reference_wide_w...`); they are no step of `make_zemax_reference.py`, as Zemax's ray trace takes no field beyond the
file's own. Zemax's error code of every ray is kept. Every blocked ray so far had error 6, also those the rim
plainly stops; another code would mean another cause. If the rays stop before the new edge, that is a result.

**The new fit replaces the old one only if** it passes evaluation #33's limits (`fit_blackbox.py`) **and** is no worse than
the old one within the old range, both measured on the old samples' test rays: image, path, and rays wrongly passed or
blocked. The old samples are kept where they are, under the archive's name.

### Result: fitted again on 2026-12-26

Zemax's samples of 2026-12-25 were fitted to 16.5 degrees and a 6 mm beam radius (13.8 and 5 before), with
`--transfer-order 8`. The fit passes every limit of #33 over the whole range. RMS errors on Zemax
test rays in neither fit (image um, path waves):

| | Fit before | New fit |
|---|---|---|
| Inside the old range | 4.1e-4, 1.5e-5 | 1.1e-4, 4.9e-6 |
| In the new part | not traced | 1.4e-4, 6.8e-6 |

At 13.8, 14.1 and 14.11 degrees (`wide_fields`) the image is within 3.2e-4 um and the wavefront within
4.4e-5 waves of Zemax's; 234 of 85 074 rays are on the wrong side of the rim. At 16 degrees Zemax gives no
ray to compare, as the lens stops the chief ray.

RayCrafter has the new fit once the pin moves; the numbers on the page are of the fit before until then.
