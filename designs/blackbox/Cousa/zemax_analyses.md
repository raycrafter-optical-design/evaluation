# Zemax analyses: Pacific Optica Cousa (black box)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Pacific Optica's open-source Cousa objective ([product page](https://pacificoptica.com/cousa/);
download [`Cousa_BlackBox.zip`](https://pacificoptica.com/Cousa_BlackBox.zip), design paper in
Nature Methods 2023, doi 10.1038/s41592-023-02098-1). Unlike the Thorlabs boxes it is not a `.zar`
but loose files, unchanged, in the git-ignored `vendor/`: `Cousa_BlackBox.zmx` (UTF-16,
OpticStudio VERS 220726), `Cousa_BlackBox.ZBB` (the box) and `Cousa_BlackBox.ZDA`. Their SHA-256
and the zip's are in `zemax_analyses.json` (`vendor_sha256`, `zbb_zip_sha256`); the script refuses
a file that differs. It copies the lens file and `.ZDA` to a temporary folder, gives Zemax the
`.ZBB` (placed in `BlackBoxes` unless one of that name is already there, which must then be the
same), and records the size and SHA-256 of the box Zemax traced in `run.json`.

The file: surface 1 is the stop, the back aperture (10 mm semi-diameter, a circular aperture,
aperture type Float By Stop Size, object at infinity, no ray aiming), surface 2 the box, then
65.116 mm to surface 3, 20.006 mm of air, a 0.17 mm BK7 coverslip, 0.35 mm of SEAWATER and the
image, also in SEAWATER. Fields are angles 0, 1.732, 2.449, 3 and -3 deg. The wavelengths in use
are 0.91, 0.92 and 0.93 um (primary 0.92; the file's `FTYP` gives three); 1.09, 1.10 and 1.12 um
and eighteen of 0.55 um are stored but not in use. The run checks this (`own_fields.wavelengths_um`
warns if Zemax holds others). The apodization is uniform (`GFAC 1 0`).

## The one change to the file: SEAWATER becomes water

The 0.35 mm of SEAWATER after the coverslip stands for the tissue the air objective images into;
it is not an immersion medium. RayCrafter has water (Daimon and Masumura, 20 C), not sea water,
so, by Rob's decision (2026-12-06), Zemax is given that water: the script sets surfaces 5, 6 and
7 to a model glass whose index is RayCrafter's at 0.91, 0.92 and 0.93 um, exactly as RayCrafter
exports water in the designs made in RayCrafter (`model_glass_for`; nd 1.33375, Vd 68.75, dPgF
-0.240, within 6.5e-7 of RayCrafter's water at all three wavelengths since raycrafter #569; the
run of 2026-12-06 had nd 1.33366, Vd 64.3, dPgF -0.190, which missed it by 7e-6 at 0.91 and
0.93 um, evaluation #272), reads every value back and stops if one differs (`zemax_replaced_glass.py`). `run.json`
says so as a warning, and the page says so. Nothing else of the file is changed. Zemax's index of
the replaced glass at 0.91 to 1.12 um is tabulated (`index_wavelengths_um`, `glass_indices.csv`)
to check it against RayCrafter's water.

## What it is for

Evaluation #33, as for the other black boxes: the surrogate fitted to rays through this box
(`evaluation_tools/blackbox/`) must give what Zemax gives through the box itself. The run is
`own_fields`, at the primary wavelength: spot diagrams, ray and OPD fans, wavefront maps, FFT MTF
(to 1100 cycles/mm, the cutoff 2 NA / wavelength of an NA 0.5 beam at 0.92 um) and Huygens PSF
(0.2 um pixels) at each field, and RMS spot, RMS wavefront, Strehl ratio, field curvature and
distortion against field. The RMS spot against focus covers +-0.05 mm: the depth of focus is a few
micrometres. Footprints at the stop and just after the box, and rays at the other two wavelengths
(`scan_wavelengths`), are asked for as on the other boxes.

Sanity numbers the run should show (vendor: EFL 20 mm, NA 0.5, F/# image space about 1, working
distance 20 mm in air): `own_fields/fields.csv` effective focal length about 20 mm, entrance pupil
20 mm, image-space F/# about 1.

## The surrogate

Not part of this run: it is fitted from rays Zemax traces through the box
(`probe_blackbox.py --design Cousa`, `sample_blackbox.py --design Cousa --range`,
`fit_blackbox.py`), over 0.405 to 1.30 um (the vendor's full range is 0.80 to 1.30 um; the
visible is for using the objective backwards) in two bands that meet at 0.78 um, 0.405 to
0.78 and 0.78 to 1.30 um (0.40 um was refused by the box), a 13 mm radius pupil and fields to
8.5 deg since 2026-12-26, 7 before (a point 2 mm off the axis is 5.7 deg; the vendor says the
scan is usable to 5 deg).

## The run of 2026-12-24 (evaluation #272)

The water was refitted (above), so this run replaces the one of 2026-12-06, which is retired at
every date (`progress/retired.json`) and moves to `superseded/` when the new run is made.
Result: Zemax's run finished on 2026-12-24 ("No step failed"). At the pin (84d04087), "Rays at the image, ray by
ray: slope" is 7.4e-08 at 0.91 um, 2.3e-07 at 0.92 um (worst over the five fields) and 1.5e-07
at 0.93 um, below the 1e-6 that counts as a pass and within the predicted 2.6e-7 (before:
2.46e-06 and 2.57e-06 at 0.91 and 0.93 um). Every row matches (15 of 15). The old run is in
`superseded/2026-12-06_settings_changed/`.

## Wider sampling

The box is sampled again, to 8.5 deg, the pupil as it was, in both bands (now 7 deg; `blackbox/sampling_domain.py`), as the corner of the vendor's
usable +-5 deg scan is at 7.06 deg.
`wide_fields` names fields near the new edge, 8 deg. `sample_blackbox.py` traces them with the samples
(`reference_wide_w...`); they are no step of `make_zemax_reference.py`, as Zemax's ray trace takes no field beyond the
file's own. Zemax's error code of every ray is kept. Every blocked ray so far had error 6, also those the rim
plainly stops; another code would mean another cause. If the rays stop before the new edge, that is a result.

**The new fit replaces the old one only if** it passes evaluation #33's limits (`fit_blackbox.py`) **and** is no worse than
the old one within the old range, both measured on the old samples' test rays: image, path, and rays wrongly passed or
blocked. The old samples are kept (`blackbox_files/superseded/`).

### Result: fitted again on 2026-12-26

Zemax's samples of 2026-12-25 were fitted to 8.5 degrees (7 before), with
`--transfer-order 12`. The fit passes every limit of #33 over the whole range. RMS errors on Zemax
test rays in neither fit (image um, path waves):

| | Fit before | New fit |
|---|---|---|
| Inside the old range | 1.0e-5, 2.2e-5 | 3.3e-6, 6.9e-6 |
| In the new part | not traced | 8.7e-6, 1.6e-5 |

At 8 degrees (`wide_fields`) the image is within 2.0e-4 um and the path within 5.5e-4 waves of Zemax's;
13 of 41 248 rays are on the wrong side of the rim. Rays the coverslip stops, behind the box, count as
passed by the box.

RayCrafter has the new fit once the pin moves; the numbers on the page are of the fit before until then.
