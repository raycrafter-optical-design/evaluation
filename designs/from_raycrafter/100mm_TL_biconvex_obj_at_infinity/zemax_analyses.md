# Zemax analyses: 100 mm biconvex singlet, object at infinity

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. First run on 2026-12-01; the comparison is in `raycrafter_analysis/`
and the page.

## The design

A Thorlabs LB1630-A biconvex singlet (f = 99.4 mm at 555 nm) with a 40 mm collimated beam at 0.555 um,
fields 0, 0.5, 1 and 2 degrees, f/2.5. It has very large spherical aberration: an RMS spot radius of
about 280 um against an Airy radius of 1.6 um.

**Why this one:** The simplest prescription, so any disagreement is in the export and not the lens; and large aberrations, where approximations (Strehl, sampling, the best focus) show.

## What is run

One system, `as_exported`: `100mm_TL_biconvex_obj_at_infinity.zmx` exactly as RayCrafter exported it, at its own fields.
The run refuses to start unless the file fits `zmx_export.json`, the record of its export.

| # | Zemax result | Files (in `as_exported/`) | RayCrafter gives it |
|---|---|---|---|
| **A** | **Was the export read as RayCrafter meant it?** |  |  |
| A1 | Aperture, fields, wavelength, afocal flag against what the design says | `system.json`; a warning in `run.json` if one differs | yes |
| A2 | Index of each glass; radii, thicknesses, stop, apertures | `system.json`, `prescription.txt` | yes |
| **B** | **Does it trace the same rays?** |  |  |
| B1 | Chief ray at the image: position, direction, path | `fields.csv` | yes |
| B2 | 331 rays at the image, each with its OPD | `rays_at_image.csv` | spot positions |
| B3 | How far rays reach on each surface, and how many are vignetted | `surfaces.csv` | yes |
| **C** | **First order** |  |  |
| C1 | EFL, f-numbers, pupils | `fields.csv` | EFL, f-number |
| **D** | **Aberrations** |  |  |
| D1 | Spot diagram and RMS spot radius | `field_*/spot.txt`, `field_scan.csv`, `rms_spot_vs_field*` | plot |
| D2 | RMS wavefront against field | `field_scan.csv`, `rms_wavefront_vs_field*` | plot |
| D3 | Field curvature, tangential and sagittal | `field_curvature_distortion_*` | plot |
| D4 | Distortion (f-tan and f-theta), grid distortion | `field_curvature_distortion_*`, `grid_distortion*` | plot |
| D5 | Ray fans and OPD fans | `field_*/ray_fan*`, `opd_fan*` | plot (ray fan) |
| D6 | Wavefront map, 37 standard Zernikes | `field_*/` | no |
| D7 | FFT MTF | `field_*/fft_mtf*` | plot |
| D8 | Geometric MTF, to 10 cycles/mm, 128 x 128 rays, times the diffraction limit | `field_*/geometric_mtf*` | geometric MTF (raycrafter #551) |
| D9 | RMS spot against focus, +/-5 mm | `rms_spot_vs_focus*` | plot |
| D10 | Seidel coefficients | `seidel.txt` | no |

"Yes" and "plot" mean that we expect RayCrafter to give it, not that it has been compared.

## Look at first

The spots and rays. Wavefront numbers are hundreds of waves and the Strehl ratio is not meaningful.

## Geometric MTF ([raycrafter #551](https://github.com/raycrafter-optical-design/raycrafter/issues/551), [#560](https://github.com/raycrafter-optical-design/raycrafter/issues/560))

Added 2026-12-23 (evaluation #225, WP3c). The aberrations (23 to 24 waves RMS in Zemax) are kept
on purpose, so no diffraction number is scored here (`progress/retired.json`). RayCrafter (dev
since raycrafter #551) gives a geometric MTF in place of the diffraction MTF it refuses, and a
Strehl ratio of about 0 where its bound from the rays is at most 0.01. Zemax's Geometric MTF is
asked for at every field (`sampling.geometric_mtf`: to 10 cycles/mm, 128 x 128 rays, "Multiply by
diffraction limit" on), so that the same Zemax run checks it.

**Expected (RayCrafter dev 7c4b9fcb):** geometric MTF, tangential, on the axis: 0.472, 0.002,
0.066, 0.082 and 0.004 at 1, 2, 4, 6 and 10 cycles/mm (the sagittal the same); the other fields
within 0.03 of it. Strehl ratio "about 0" on the axis and at 2 degrees (bounds 0.0098 and
0.0054); at 0.5 and 1 degree the bound (0.013) is above 0.01, so RayCrafter gives no number.

**Pass:** RayCrafter's geometric MTF within 0.03 of Zemax's at each of its frequencies to 10
cycles/mm, both azimuths, every field (`compare_zemax` stores it as each field's `geometric_mtf`).

**Result (Zemax's run of 2026-12-23, no failed step):** Zemax's Geometric MTF on the axis is
0.472, 0.004, 0.065, 0.082 and 0.004 at 1, 2, 4, 6 and 10 cycles/mm, both azimuths, within 0.002
of the numbers expected; the other fields are within 0.03 of it (the largest gap, 0.026, at 4
cycles/mm, 2 degrees, tangential). RayCrafter at the pin (492ce4a9) has no geometric MTF, so
nothing is compared yet: that waits for the pin to move to a `dev` with #551 (evaluation #225,
WP8). The diffraction rows stay retired; every other row matches as before.

## Sampling

Up to 190 waves across the pupil radius need 2048 x 2048 pupil points for the MTF (0.2 waves a point).

## Suggested tolerances (to settle when the Zemax numbers are in)

| Quantity | Match | Partial |
|---|---|---|
| Index of refraction | 1e-6 | 1e-4 |
| Ray positions at the image | 1e-6 mm | 1e-3 mm |
| Ray directions at the image | 1e-8 | 1e-5 |
| EFL, pupils | 1e-6 of the value | 0.1 % |
| RMS spot from the same rays | 0.1 % | 2 % |
| RMS wavefront | 0.001 waves | 0.01 waves |
| Strehl ratio, MTF | 0.005 | 0.02 |
| Field curvature | 0.01 mm | 0.1 mm |
| Distortion | 0.005 percentage points | 0.05 |

## Left out, and why

- **Huygens PSF and Strehl ratio against field:** far from the diffraction limit. A Huygens PSF would need about 2048 x 2048 pupil points, which takes too long, and the Strehl ratio is zero.
- **Chromatic analyses:** the design has one wavelength.
- **Coatings and transmission:** the export has no coatings.
- **Flat-image and field-sweep versions** (as for the designs made in Zemax): the image is already
  flat, and the file has its own fields.

## Result at the pin with #551 (evaluation #225, WP8)

RayCrafter dev 54b0ced7 (with #551): its geometric MTF is within 0.0041, 0.0056, 0.0041 and 0.0115
of Zemax's Geometric MTF at 0, 0.5, 1 and 2 degrees, so the pass holds (the row is Partial against
the MTF's 0.005 match limit, at 2 degrees, sagittal). Scored at Zemax's own frequencies (its `geometric_mtf.txt`) since evaluation #256; against its plot series it was 0.0027, 0.0036, 0.0027 and 0.0066.

## Settings asked for in the investigate round ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256))

Zemax's Geometric MTF is asked for on a 1024 x 1024 pupil (was 128 x 128), the optional item of [evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256).

Prediction: if the sampling was the cause, Zemax gives about 0.006 at 1.9 cycles/mm and 0.014 at 1.8 (against 0.0007 and
0.0099 now).

**Run 2026-12-24 17:23 (no failed step).** At 1024 x 1024 (was 128 x 128) Zemax's sagittal Geometric MTF at 2 degrees is 0.00986 at 1.8 cycles/mm and 0.00067 at 1.9 (0.00989 and 0.00069 before); the prediction if the sampling
were the cause was 0.014 and 0.006. So Zemax's pupil sampling is ruled out ([evaluation #253](https://github.com/raycrafter-optical-design/evaluation/issues/253), [evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)); the row is unchanged, Partial at 0.0115. Worked out at Zemax's frequencies since [evaluation #253](https://github.com/raycrafter-optical-design/evaluation/issues/253) (no longer read between RayCrafter's own points), the row is 0.0055 (2 degrees, sagittal, 1.9 cycles/mm: RayCrafter 0.0062, as the transfer of Zemax's own rays, against Zemax's 0.0007), and Zemax's ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)).
