# Zemax analyses: US 5,899,585 example 1 (wide angle, ray aiming real)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes `Zemax_reference_output/`.
The `.zmx` is the file from the lens_vault, unchanged.

## The design

The file has a floating aperture, fields at 0, 15.12 and 21.6 mm image height, and ray aiming real
(RAIM 2). The stop is in air at surface 11. RayCrafter (dev, #204) fills an interior stop, as real
aiming does, so each field should agree with Zemax run as written (`own_fields`).
`own_fields_ray_aiming_off` sets aiming off through Zemax, to show how much the aiming matters.

## What Zemax is asked for

Beyond the usual `own_fields` set (see `RUN_ZEMAX.md`), the run records what #204 needs:

| Number | Where it is written |
|---|---|
| Chief ray position on the image, per field | `fields.csv`: `chief_x`, `chief_y`; `rays_at_image.csv` first row of each field |
| RMS spot about the centroid, per field | `fields.csv`: `rms_spot_centroid_mm` (about the chief ray: `rms_spot_chief_mm`) |
| RMS wavefront, per field | `fields.csv`: `rms_wavefront_centroid_waves`, `rms_wavefront_chief_waves` |
| Fraction of rays through (vignetting), per field | `rays_at_image.csv`: `ErrorCode`, `vignetteCode` per pupil point; `surfaces.csv`: `rays`, `vignetted` |
| Height of the on-axis marginal ray at the stop surface | `surfaces.csv`, field 1, the stop's row: `max_radius_mm` (real rays, full pupil) and `paraxial_marginal_y_mm` (operand PMGY) |

Ray aiming is set through Zemax, never by hand, in the system `own_fields_ray_aiming_off` (`system.zmx` is saved, and
`system.json` records `ray_aiming`).

## What counts as a pass for #204

RayCrafter's values now (dev, hexapolar pupil, primary wavelength). A pass is each number within
1 % of the larger of the two, chief ray within 0.02 mm, fraction through within 0.05, RMS within
5 %, and the on-axis marginal ray height at the stop within 1 %.

| Field (image height, mm) | Chief y (mm) | RMS spot about centroid (um) | Fraction through |
|---|---|---|---|
| 0 | 0 | 14.0 | 1.00 |
| 15.12 (28.476 deg) | 15.120 | 55.5 | 0.885 |
| 21.6 (38.306 deg) | 21.606 | 130.5 | 0.516 |

The chief ray lands where Zemax puts it (15.12 and 21.6 mm) to about 0.01 mm.
