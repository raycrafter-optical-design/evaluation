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

## The object at 300 mm, with and without real aiming ([raycrafter #572](https://github.com/raycrafter-optical-design/raycrafter/issues/572), [evaluation #235](https://github.com/raycrafter-optical-design/evaluation/issues/235))

Not part of the reference run: `finite_object` is added to the run that exists, with
`--only finite_object US02158507-1` (written to `Zemax_reference_output/finite_object/`). Two systems, each loaded afresh:
the file's own fields (0, 7, 10 degrees) with the object surface's thickness set to 300 mm and read back, ray aiming
set to `off` and to `real` and read back, then Zemax's own status and a trace of the chief ray and four rays at half the
pupil to the image (the step stops with Zemax's message if either fails), the system saved as `system.zmx`, and
everything done for `own_fields` (`surfaces.csv`, `rays_at_image.csv`, `fields.csv`, spot).

Why: RayCrafter filled a curved front stop to its real marginal ray for an infinite object with real aiming (#572), and
left a finite object unfilled (it fills one since; see the end of this section). The question is whether Zemax fills it for a finite object too. Read the stop's row
of `surfaces.csv` (`max_radius_mm`, field 3) and the rays' reach: for an infinite object the rim rays at 10 degrees land
at +-1.016 mm on the stop surface with real aiming, and at -0.999 / +1.034 mm with aiming off. If the 300 mm
real run lands at +-1.016 mm again (and differs from the aiming-off run), Zemax fills the finite case and RayCrafter
should too. If the two runs agree, aiming makes no difference for a finite object.

**Run 2026-12-24 20:32 (no failed step).** At 300 mm, **Zemax's real aiming fills the curved stop for a finite object too:** the rim rays of the pupil land at +-1.016334 mm on the stop
surface at 0, 7 and 10 degrees (`surfaces.csv`, `max_radius_mm`, `y_min_mm`, `y_max_mm`), the predicted +-1.016 mm, and the same at every field. With aiming off they land at -1.004493 / +1.028760 (7 degrees)
and -0.999500 / +1.034375 mm (10 degrees), within 4e-4 mm of the infinite object's -0.999188 / +1.034016 mm. So aiming makes a difference for a finite object (0.034 mm at the rim at 10 degrees), and Zemax fills the stop.
RayCrafter at the pin imports the saved `system.zmx` (object points, the curved stop not filled for a finite object, as its note says) and traces the same 331 rays as Zemax's `rays_at_image.csv`
(a one-off check with `raycrafter_rays_focus.rays_one_by_one`, no stored comparison): against **aiming off** it differs by at most 1.3e-8 mm in position and 1e-9 in slope (0, 7, 10 degrees: 4e-9, 1e-8, 1.3e-8 mm); against
**real aiming** by 3.3e-7, 1.5e-4 and 9.4e-4 mm in position and 4.8e-6, 4.5e-4 and 6.3e-4 in slope. That is the size of the infinite-object case before raycrafter #572 (slope 7.1e-4 at 10 degrees). The finite case is therefore not yet
reproduced: filling the stop for a finite object (ENPD or object NA) would be the same change as #572 made.

**Since (RayCrafter dev 0bd8efcb, 2026-12-25, raycrafter #572 closed):** with real aiming, an ENPD or F/# aperture on a
curved front stop is filled for an object at any distance. On this run's saved `system.zmx` the rim rays land at
+-1.016334 mm on the stop at 0, 7 and 10 degrees (within 1e-7 mm of Zemax) and at the image within 1e-8 mm of Zemax's
real-aiming rays; aiming off is unchanged. An object-space NA is still left unfilled there; Zemax fills it
too (`front_stop_curved_object_na`, run of 2026-12-25; raycrafter #572).
The evaluation pin (23c2d9b0) is older than that merge, so the numbers above for "RayCrafter at the pin" stay as they
are until the pin moves.
