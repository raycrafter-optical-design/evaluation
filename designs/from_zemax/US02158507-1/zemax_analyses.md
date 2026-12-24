# Zemax analyses: US 2,158,507 (stop on the front lens, ray aiming real)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes `Zemax_reference_output/`.
The `.zmx` is the file from the lens_vault, unchanged.

## The design

The file has an entrance pupil diameter of 2.032 mm (the stop on the first surface), fields at 0, 7 and
10 degrees and ray aiming real (RAIM 2). The stop is the curved front surface, so real aiming moves the
rays: Zemax fills the stop to the real on-axis marginal ray. RayCrafter (#204) used the file's pupil over the
vertex plane, as Zemax does with aiming off, until raycrafter #572 (and #573 for its Seidel terms); now every
row matches. `own_fields_ray_aiming_off` is Zemax's own run with aiming off; it differs from the as-authored
run by 7.09e-4 in ray slope at the image.

## What Zemax is asked for

Beyond the usual `own_fields` set (see `RUN_ZEMAX.md`), the run records what #204 needs:

| Number | Where it is written |
|---|---|
| Chief ray position on the image, per field | `fields.csv`: `chief_x`, `chief_y`; `rays_at_image.csv` first row of each field |
| RMS spot about the centroid, per field | `fields.csv`: `rms_spot_centroid_mm` (about the chief ray: `rms_spot_chief_mm`) |
| RMS wavefront, per field | `fields.csv`: `rms_wavefront_centroid_waves`, `rms_wavefront_chief_waves` |
| Fraction of rays through (vignetting), per field | `rays_at_image.csv`: `ErrorCode`, `vignetteCode` per pupil point; `surfaces.csv`: `rays`, `vignetted` |
| Height of the on-axis marginal ray at the stop surface | `surfaces.csv`, field 1, the stop's row: `max_radius_mm` (real rays, full pupil) and `paraxial_marginal_y_mm` (operand PARY) |

Ray aiming is set through Zemax, never by hand, in the system `own_fields_ray_aiming_off` (`system.zmx` is saved, and
`system.json` records `ray_aiming`).

## What counts as a pass for #204

RayCrafter's values now (dev, hexapolar pupil, primary wavelength). A pass is each number within
1 % of the larger of the two, chief ray within 0.02 mm, fraction through within 0.05, RMS within
5 %, and the on-axis marginal ray height at the stop within 1 %.

| Field (deg) | Chief y (mm) | RMS spot about centroid (um) | Fraction through |
|---|---|---|---|
| 0 | 0 | 0.37 | 1.00 |
| 7 | 2.9847 | 3.78 | 1.00 |
| 10 | 4.3349 | 10.76 | 1.00 |
