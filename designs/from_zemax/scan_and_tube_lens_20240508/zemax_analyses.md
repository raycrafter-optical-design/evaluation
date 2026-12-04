# Zemax analyses: scan and tube lens, 8 May 2024

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. The `.ZMX` and `.ZDA` are Rob's files, copied unchanged.

## The design

Read from the file on 2026-12-04 (Zemax has not been run on it). It is a sibling of
`SMOD4.5` (4.5 mm beam, 54 mm scan lens, 250 mm tube lens), here with a 6 mm beam.

- A collimated 6 mm beam (entrance pupil diameter), stop on surface 1, then a scan lens
  (comments AC508-100-B, a doublet, and LE1015-B), 60.3 mm and 190.3 mm of air with an empty
  surface 7 between, and a tube lens of two ACT508-400-B doublets back to back (N-SF5 and N-SK2).
- Then 53.33 mm to a 45 degree fold mirror made with two coordinate breaks (surfaces 14 to 16; the
  mirror has a semi-diameter, 19.6875 mm, and no aperture), 142.67 mm to an ideal (Paraxial)
  objective of focal length 12.5 mm and OPD mode 1, and an image 12.5 mm behind it.
- One configuration; no pickups or solves. Optiland's loader needs the usual preparation (the
  tilts are `COORDBRK` surfaces already, so `prepare_zmx` only converts the encoding).
- Fields: the file lists eight, with y angles 0, 1, 2, 3, 6, 0, 0 and 0 degrees, all weight 1. The
  last three repeat the on-axis field. Rob's decision (2026-12-04): the duplicates are a mistake;
  they stay in the `.ZMX` but are ignored. `make_zemax_reference.py` skips a field that repeats an
  earlier one (same x, y and type) in every analysis (no extra `field_*` folders, no double weight in
  averages over fields) and lists the skipped file fields in `run.json` (`duplicate_fields_skipped`).
  `own_fields.fields_y` lists the five distinct angles; the run's check accepts the file having
  the duplicates. Optiland and RayCrafter likewise take the five (RayCrafter reads the extra
  wavelengths as on-axis fields).
- Wavelengths: 0.8 (primary), 0.95, 1.0 and 1.04 um in use; the file stores six.
- It is very fast: f/0.70, image-side NA about 0.58 (Optiland), Airy radius 0.84 um, RMS spot 0.38
  um on axis and 0.53 um at 6 degrees, so the sampling is fine: MTF to 1500 cycles/mm (the
  cutoff 2 NA / lambda is 1455 cycles/mm at 0.8 um), Huygens pixels of 0.25 um, focus range
  +/-0.01 mm (about ten depths of focus). Optiland's EFL is -4.19 mm (negative after the mirror).
- As in `SMOD4.5`, the image side is an ideal (tangent-law) lens at high NA, so the density of
  Zemax's rays in direction cosine varies across the pupil (about 2 times at NA 0.58) and its FFT
  MTF's linear pupil mapping is an approximation (evaluation #86). So Zemax's Huygens MTF is
  asked for too (`huygens_mtf`), with `SMOD4.5`'s trusted grid: pupil and image S_1024x1024, the
  pixel that of Nyquist at 1500 cycles/mm (0.33 um), a window of 341 um and a frequency step of
  2.9 cycles/mm (`huygens_trust.py` asks for at most 10). Without it an MTF row that fails would
  only be Partial (the #86 stopgap), and the "not comparable" rule needs both Zemax MTFs. The
  Huygens PSF pupil is S_256x256, as `SMOD4.5`'s.

## Systems

Only `own_fields`, as for the other single-configuration designs with fields of their own. There
is no galvo angle to turn, so nothing like `as_authored` or `field_sweep`.

## What is tested

As for `SMOD4.5` and `organgrinder_75mm_scan_lens`: glass indices at the four wavelengths,
prescription, first-order numbers, chief rays and 331 rays with OPD per field, RMS spot, RMS
wavefront and Strehl against field, field curvature and distortion, fans, Zernikes, MTF (FFT and Huygens), Huygens
PSF, RMS spot against focus, Seidel coefficients. Optiland on a mirror: grid distortion and field
curvature after a fold are known to fail (issue 24), and are expected to here.

Tried on 2026-12-04: Optiland (`analyze_zmx`) agrees with Zemax's stored semi-diameters on the
fold mirror and the image (the one at surface 7 is 0.03 % apart). RayCrafter loads the file, enlarges
the mirror to 41.4 mm across because it has no aperture, and its chief rays equal Optiland's.

## Tolerances and left out

As for the other designs; none set here. Coatings, transmission and relative illumination are left
out.
