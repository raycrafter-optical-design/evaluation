# Zemax analyses: Thorlabs FTH100-1064 (black box, F-theta scan lens)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. For the new boxes, `evaluation_tools/blackbox/run_new_boxes.py` runs
every Zemax step in one command.

## The design

Thorlabs' black-box file of the FTH100-1064 F-theta scan lens
([product page](https://www.thorlabs.com/item/FTH100-1064)), `FTH100-1064-Zemax.zar`. It is not
in git: it goes in `vendor/`. The script unpacks it, gives Zemax its black box (`.ZBB`) and loads
`FTH100-1064-R2A_BB.ZMX`. The file has a 12 mm stop (Float By Stop Size) with a Gaussian beam,
and wavelengths 1.062, 1.064 and 1.066 um (primary 1.064).

Two changes are made in memory by the run; the archive is not changed:

- **The scan mirrors are removed** (`"unfold_before_box": true`). The file has two flat scan
  mirrors between its stop and the box, and is saved with them turned. Flat mirrors only fold
  the axis, so the run keeps the configuration at rest, takes them out and puts the stop the
  same distance straight in front of the box, after checking that rays behind the box do not
  change (`blackbox/prepare_box.py`).
- **The fields are ours** (`"set_fields"`, `"add_missing_fields"`): 0, 14.14 and 20 deg.
  20 deg is our choice, the corner of a scan of +/-14.14 deg in x and y, not a figure of the
  vendor's.

## What it is for

Evaluation #33: the surrogate fitted to rays through this box must give what Zemax gives through
the box itself, and RayCrafter, with the box as a part, must too. The run is `own_fields`, at the
file's primary wavelength: spot diagrams, ray and OPD fans, wavefront maps, FFT MTF (to 100
cycles/mm) and Huygens PSF at each field; RMS spot, RMS wavefront, Strehl ratio, field curvature
and distortion against field; RMS spot against focus; footprints at the stop and just after the
box; and rays at the other wavelengths (`scan_wavelengths`). A chessboard's image is asked for
too (`image_simulation`, evaluation #176).

## What Zemax could not do (run of 2026-12-18)

- **RMS against field.** RMS spot, RMS wavefront and Strehl ratio against field end in
  "Computation aborted; invalid results!" (`run.json`). The box's own rims stop no ray at
  16 deg, the first by 16.5 deg (traced through the surrogate) and a fifth of them at 20 deg
  (73 of 331). Zemax reports those rays as errors, not as vignetted, and its RMS operands are
  exactly 0 from 17 deg (`field_scan.csv`). Most likely it gives up on those rays. The
  comparison reads a 0 there as a failed operand, not a value, and at 20 deg uses Zemax's own
  traced rays instead. Its RMS spot against focus came out empty. Not to be re-run.
- **No cross-section picture.** `save_zemax_layouts.py` exported none (`Zemax_layouts/layouts.json`
  lists no view); the cause is not known. It needs the Zemax PC and does not hold up the page.
