# Zemax analyses: Thorlabs TL200-2P2 (black box, reverse direction)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. `evaluation_tools/from_zemax/run_zemax_session.py` runs
every Zemax step that is waiting in one command.

## The design

Thorlabs' reverse black-box file of the TL200-2P2 tube lens
([product page](https://www.thorlabs.com/item/TL200-2P2)),
`TL200-2P2-Zemax-ZAR---Reverse-Black-Box.zar`, unchanged. It is not in git: it goes in `vendor/`.
The script unpacks it, gives Zemax its black box (`.ZBB`) and loads `TL200-2P2-rev_BB.ZMX`.
In this file collimated light enters from the stop's side and is focused to an image behind the
box. The file has an entrance pupil of 20 mm on a flat stop in front of the
lens, wavelengths 0.68, 0.8, 1.0, 1.3 and 1.6 um (primary 0.8), and Zemax traces through the box
without showing what is inside.

The fields are **real image heights**, 0, 6, 10 and 11 mm (11 mm is 3.156 deg in object space).
The run keeps them so (`"field_type": "RealImageHeight"`). Zemax draws its field curvature and
distortion against the field angle, not the height, and says so in its text ("Field units have
been changed from real image height to field angle"); the comparison reads those curves in degrees
(`zemax_reference.axis_in_degrees`). The sampler, which needs angles, replaces the heights by the
angles of the chief rays that reach them (`blackbox/prepare_box.py`).

## What it is for

Evaluation #33: the surrogate fitted to rays through this box must give what Zemax gives through
the box itself, and RayCrafter, with the box as a part, must too. The run is `own_fields`, at the
file's primary wavelength: spot diagrams, ray and OPD fans, wavefront maps, FFT MTF (to 100
cycles/mm) and Huygens PSF at each field; RMS spot, RMS wavefront, Strehl ratio, field curvature
and distortion against field; RMS spot against focus; footprints at the stop and just after the
box; and rays at the other wavelengths (`scan_wavelengths`). A chessboard's image is asked for
too (`image_simulation`, evaluation #176).

## Wider sampling

The box is sampled again, to 5 deg and a pupil radius of 16 mm (now 3.79 deg, 13 mm; `blackbox/sampling_domain.py`), as every ray of its own beam still
passed at the edge, and the wings of a Gaussian beam from a scan system pass 13 mm.
`wide_fields` names fields near the new edge, 16.5 mm of image height (about 4.7 deg). `sample_blackbox.py` traces them with the samples
(`reference_wide_w...`); they are no step of `make_zemax_reference.py`, as Zemax's ray trace takes no field beyond the
file's own. Zemax's error code of every ray is kept. Every blocked ray so far had error 6, also those the rim
plainly stops; another code would mean another cause. If the rays stop before the new edge, that is a result.

**The new fit replaces the old one only if** it passes evaluation #33's limits (`fit_blackbox.py`) **and** is no worse than
the old one within the old range, both measured on the old samples' test rays: image, path, and rays wrongly passed or
blocked. The old samples are kept (`blackbox_files/superseded/`).

### Result: fitted again on 2026-12-26

Zemax's samples of 2026-12-25 were fitted to 5 degrees and a 16 mm beam radius (3.8 and 13 before), with
`--transfer-order 8`. The fit passes every limit of #33 over the whole range. RMS errors on Zemax
test rays in neither fit (image um, path waves):

| | Fit before | New fit |
|---|---|---|
| Inside the old range | 1.8e-4, 1.3e-5 | 4.7e-5, 4.1e-6 |
| In the new part | not traced | 5.8e-5, 5.1e-6 |

At 4.75 degrees (`wide_fields`) the image is within 6e-5 um and the wavefront within 1.1e-5 waves of
Zemax's; 6 of 28 358 rays are on the wrong side of the rim.

RayCrafter has the new fit once the pin moves; the numbers on the page are of the fit before until then.
