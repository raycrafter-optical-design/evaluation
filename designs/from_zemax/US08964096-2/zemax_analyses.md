# Zemax analyses: US 8,964,096 example 2 (F/1.5, ray aiming off as written, and real)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes `Zemax_reference_output/`.
The `.zmx` is the file from the lens_vault, unchanged.

## The design

The file has an image-space F/# of 1.5, fields at 0, 16 and 23 degrees and ray aiming off (RAIM 0).
The stop is in air at surface 7. `own_fields` is the file as written. `own_fields_ray_aiming_real`
sets real aiming through Zemax. RayCrafter (dev, #204) fills the stop, which is real aiming, so
it should match `own_fields_ray_aiming_real`, and may differ from `own_fields`: that difference is
the point of running both.

**Glass catalogues.** The file's GCAT line names only SCHOTT, but its glasses are also Hikari
(E-LASFH9, J-SF14), Hoya (TAFD35), CDGM (H-LAFL5) and perhaps Sumita (LASFN8), so Zemax finds no
index for them and the first run stopped. `glass_catalogues_added` in `zemax_analyses.json` has
Zemax load those catalogues too; the glasses and geometry are the file's, and `run.json` warns
that catalogues were added. `system.json` records the catalogue each glass was taken from.

## What Zemax is asked for

Beyond the usual `own_fields` set (see `RUN_ZEMAX.md`), the run records what #204 needs:

| Number | Where it is written |
|---|---|
| Chief ray position on the image, per field | `fields.csv`: `chief_x`, `chief_y`; `rays_at_image.csv` first row of each field |
| RMS spot about the centroid, per field | `fields.csv`: `rms_spot_centroid_mm` (about the chief ray: `rms_spot_chief_mm`) |
| RMS wavefront, per field | `fields.csv`: `rms_wavefront_centroid_waves`, `rms_wavefront_chief_waves` |
| Fraction of rays through (vignetting), per field | `rays_at_image.csv`: `ErrorCode`, `vignetteCode` per pupil point; `surfaces.csv`: `rays`, `vignetted` |
| Height of the on-axis marginal ray at the stop surface | `surfaces.csv`, field 1, the stop's row: `max_radius_mm` (real rays, full pupil) and `paraxial_marginal_y_mm` (operand PARY) |

Ray aiming is set through Zemax, never by hand, in the system `own_fields_ray_aiming_real` (`system.zmx` is saved, and
`system.json` records `ray_aiming`).

## What counts as a pass for #204

RayCrafter's values now (dev, hexapolar pupil, primary wavelength). A pass is each number within
1 % of the larger of the two, chief ray within 0.02 mm, fraction through within 0.05, RMS within
5 %, and the on-axis marginal ray height at the stop within 1 %.

| Field (deg) | Chief y (mm) | RMS spot about centroid (um) | Fraction through |
|---|---|---|---|
| 0 | 0 | 6.0 | 1.00 |
| 16 | 14.532 | 44.1 | 0.682 |
| 23 | 21.273 | 112.6 | 0.406 |

Optiland on the file as written (`optiland_analysis/results.json`) gives, for comparison,
chief y 0 / 14.5329 / 21.2776 mm, RMS 5.37 / 27.9 / 92.2 um and fractions through 1.00 / 0.93 /
0.75. Its RMS and fraction need not be defined as RayCrafter's above, so they are a rough guide
only, and do not by themselves say whether Zemax as written is far from a filled stop. The test is Zemax
itself: if `own_fields_ray_aiming_real` agrees with the table, RayCrafter's rule copies real
aiming; `own_fields` shows how far that is from the file as written.
