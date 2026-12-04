# Zemax analyses: 75 mm scan lens for the OrganGrinder

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. The `.ZMX` and `.ZDA` are Rob's files, copied unchanged except that the
spaces in the file name became underscores (`75 mm scan lens for organgrinder` to
`75mm_scan_lens_for_organgrinder`).

## The design

Read from the file on 2026-12-04 (Zemax has not been run on it).

- A collimated 5.5 mm beam (entrance pupil diameter), stop on surface 1 (semi-diameter 2.75 mm), in
  air, 18 mm before the first lens.
- Spherical surfaces only: a negative lens (comment LC1120-B), a plano-convex lens (LB1106-B) and an
  ACT508-200-B pair of doublets (N-SF57 and N-SK2 with N-BK7), then 88 mm to a flat image whose
  semi-diameter Zemax stored is 13.883 mm.
- No coordinate breaks, tilts, pickups or solves; one configuration. Nothing needs `prepare_zmx`
  or a workaround.
- Fields: angles 0, 5 and 11 degrees in y, weights 1. Wavelengths 0.78, 0.92 and 1.064 um in use
  (the file stores six; the primary, number 2, is 0.92 um). `sampling.wavelength` is 2 for that
  reason.
- Optiland on the file as it stands: EFL 73.36 mm (the file's name says 75), f/13.34, Airy radius
  15.0 um, RMS spot 2.1, 4.4 and 8.2 um, chief rays at the image 0, 6.3775 and 13.8124 mm.

## Systems

Only `own_fields`: the file untouched, at its own fields. The galvo is not in the file, so there is
no scan to test, and no field sweep is needed: Zemax's field analyses (field curvature, distortion,
RMS against field) have the three fields to work with. The 11 degree field is the edge, and the
file is a scan lens, so f-tan and f-theta distortion are kept.

## What is tested

| Zemax result | Optiland | RayCrafter |
|---|---|---|
| Index of each glass at the three wavelengths | yes | yes |
| Prescription, EFL, f-number, pupils | yes | EFL, f-number |
| Chief ray and 331 rays with OPD at each field | yes | spot positions |
| RMS spot, RMS wavefront, Strehl against field | yes | plots |
| Field curvature, f-tan and f-theta distortion, grid distortion | yes | plots |
| Ray fans, OPD fans, wavefront maps, Zernikes | yes | ray fan |
| FFT MTF to 80 cycles/mm (cutoff is about 81), Huygens PSF | yes | plots |
| RMS spot against focus, +/-2 mm | yes | plots |
| Seidel coefficients | yes | no |

"Yes" means we expect the tool to give it. Tried on 2026-12-04: Optiland ran `analyze_zmx`
(semi-diameters, wavefront, spot, field scan); RayCrafter loaded the file with no notes and its
chief rays equal Optiland's. Nothing else is compared until a run exists.

## Tolerances

Those of the other designs (see `twinkle_scan_lens/zemax_analyses.md`); none is set for this design.

## Left out

Chromatic analyses beyond the three wavelengths' indices, coatings and transmission (THORB coating
files may be absent on the Zemax PC), relative illumination.
