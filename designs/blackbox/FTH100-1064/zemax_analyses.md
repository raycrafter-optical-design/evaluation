# Zemax analyses: Thorlabs FTH100-1064 (black box, F-theta scan lens)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. `evaluation_tools/from_zemax/run_zemax_session.py` runs
every Zemax step that is waiting in one command.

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
  lists no view); the cause is not known. It failed with the scan mirrors (first run) and without
  them (second run, one field on the axis). The next session tries, each on the file loaded afresh:
  the Cross-Section of the file as authored; of the unfolded file with the fields above, then with
  its own one field; and the 3D layout from the side, as authored and unfolded. `layouts.json`
  records each outcome with Zemax's message. A picture of the unfolded file is named `_unfolded`,
  and the page says so.

## Relative illumination ([evaluation #194](https://github.com/raycrafter-optical-design/evaluation/issues/194))

Added to the run that exists: `uv run make_zemax_reference.py FTH100-1064 --only relative_illumination`
(`Zemax_reference_output/relative_illumination/`; `zemax_relative_illumination.py`). Run on 2026-12-25; the result is at the
end. It is not scored.

**Question.** Along the chessboard's diagonal Zemax's Image Simulation is darker than RayCrafter's (since raycrafter #582) at
mid-field, though they agree at the corner. Is that Zemax's relative illumination, or something its Image Simulation adds?

**Predictions, relative to the axis.** "Light" is the light through over the image area it covers, from Zemax's own committed
chief rays (`field_scan.csv`); the solid angle its rays fill at the image gives the same (0.958 at 14.14 degrees), as it must
for real lenses. The pictures are the white squares on the diagonal against the middle ones.

| | 7.8 deg | 12.8 deg | 14.14 deg | 17.7 deg | 20 deg |
|---|---|---|---|---|---|
| **A.** Light, before the lens cuts any | **0.988** | **0.967** | 0.959 | 0.937 | 0.919 |
| Zemax's Image Simulation | **0.970** | **0.918** | | 0.872 | |
| RayCrafter's image simulation | 0.989 | 0.967 | | 0.878 | |
| cos^4 | 0.964 | 0.904 | 0.884 | 0.824 | 0.780 |

At 20 degrees 0.80 of the pupil gets through (committed rays), so A predicts about 0.73 there; RayCrafter's picture
has it cut a little at 17.7 degrees too, so A is below 0.937 there.

**A usable run:** `status` empty or "Okay" and nothing in `failed` in `relative_illumination_run.json`, and the curves at 100 and
200 rays across within 0.005 of each other at the angles read. The 50-ray curve is only the density known to run: Zemax's count of
rays makes it uneven by about 0.01 (twinkle_collection), too coarse to judge by. If Zemax refuses 200, that one fails alone; then
read the 100 curve, averaged over a degree. Zemax scales its curve to its largest value: divide by its value on the axis (`Rel. Ill`
against `Y Field` in `ray_density_200_curves.csv`). The beam is Gaussian in the file (apodization factor 1), which the numbers above
leave out: it moves them by 0.001 at most.

**Within 0.010 of A at 7.8, 12.8 and 14.14 degrees (predicted):** Zemax's own relative illumination agrees with RayCrafter's, and the
extra darkening at mid-field is made by its Image Simulation: that part of #194 is Zemax's. **Within 0.010 of its Image
Simulation's row (0.970, 0.918):** Zemax counts something RayCrafter does not; #194 stays `Explore further`, with a
curve to fit it to. **Neither:** the same, and the two Zemax analyses disagree with each other.

**Result, Zemax's run of 2026-12-25: A.** No failed step, status "Okay" (empty).

| | 7.8 deg | 12.8 deg | 14.14 deg | 17.7 deg | 20 deg |
|---|---|---|---|---|---|
| Zemax's Relative Illumination | 0.987 | 0.966 | 0.959 | 0.930 | 0.853 |
| **A**, as above | 0.988 | 0.967 | 0.959 | 0.937 (uncut) | 0.919 (uncut) |

Up to 16 degrees it is within 0.0008 of A everywhere. So Zemax's own relative illumination agrees with RayCrafter's rule, and its
Image Simulation darkens the mid-field (0.970, 0.918) by itself; how is not known, and nothing in RayCrafter follows from it.

At 20 degrees "about 0.73" was wrong: it counted the stopped rays alike. Zemax weights the pupil with the beam's Gaussian
squared, exp(-4 r^2): its Effective F/# on the axis is 16.83, against 16.82 with that weight and 8.33 without. With it 0.928 of the
light gets through at 20 degrees (committed rays), times 0.919 is 0.853, as Zemax has. Uncut fields are not changed by it.

**The three densities say nothing about convergence.** Zemax held 50, 100 and 200 (read back), yet the three curves are
identical to the last digit, also at 20 degrees, where the pupil is cut and
a finer grid must change them: the analysis does
not use the setting as it is given here. The rule "100 and 200 within 0.005" is therefore met but is no evidence. What stands in
for it: the curve is smooth (second differences under 7e-5 below 16 degrees; twinkle_collection's is uneven by 0.01) and
within 0.0008 of a value worked out from Zemax's rays alone. The verdict does not rest on the setting.
