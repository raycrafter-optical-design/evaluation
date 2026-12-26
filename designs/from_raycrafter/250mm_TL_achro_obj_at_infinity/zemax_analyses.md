# Zemax analyses: 250 mm achromat, object at infinity

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. First run on 2026-12-01; the comparison is in `raycrafter_analysis/`
and the page.

## The design

A Thorlabs ACT508-250-A cemented doublet (N-BK7 and N-SF2, f = 250 mm) with a 40 mm collimated beam at
0.555 um, fields 0, 0.5, 1 and 2 degrees, f/6.2 (Airy radius 4.2 um).

**Why this one:** On axis the RMS spot (3.3 um) is inside the Airy radius, so this is the best of the single lenses for the wavefront, Strehl ratio, PSF and MTF. Off axis it tests field curvature and astigmatism.

## What is run

One system, `as_exported`: `250mm_TL_achro_obj_at_infinity.zmx` exactly as RayCrafter exported it, at its own fields.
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
| D2 | RMS wavefront and Strehl ratio against field | `field_scan.csv`, `rms_wavefront_vs_field*`, `strehl_vs_field*` | plot |
| D3 | Field curvature, tangential and sagittal | `field_curvature_distortion_*` | plot |
| D4 | Distortion (f-tan and f-theta), grid distortion | `field_curvature_distortion_*`, `grid_distortion*` | plot |
| D5 | Ray fans and OPD fans | `field_*/ray_fan*`, `opd_fan*` | plot (ray fan) |
| D6 | Wavefront map, 37 standard Zernikes | `field_*/` | no |
| D7 | FFT MTF | `field_*/fft_mtf*` | plot |
| D8 | Huygens PSF with Strehl ratio | `field_*/huygens_psf*` | plot (its own PSF) |
| D9 | RMS spot against focus, +/-2 mm | `rms_spot_vs_focus*` | plot |
| D10 | Seidel coefficients | `seidel.txt` | no |

"Yes" and "plot" mean that we expect RayCrafter to give it, not that it has been compared.

## Look at first

On-axis wavefront and Strehl ratio; the two indices in `system.json`.

## Sampling

At most 11 waves across the pupil radius. The Huygens image is 128 um wide for the first two fields and 192 um for the others, whose blur reaches 74 um.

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

- **Chromatic analyses:** the design has one wavelength.
- **Coatings and transmission:** the export has no coatings.
- **Flat-image and field-sweep versions** (as for the designs made in Zemax): the image is already
  flat, and the file has its own fields.

## Run of the tolerancing builds, 2026-12-25

The step below ran at 11:00 with no failed step; all 11 files are Okay, with a number at all 5863 points. **It passes.** Every field's RMS wavefront
is within 4e-7 waves of Zemax's on every build (limit 1e-3), and every refocus within 0.10 um (limit 0.87 um; the largest is
the focal length 1 % short). The points at the largest angle have their chief rays at the height of the file's largest field.

## Tolerancing builds, one error at a time

([raycrafter #257](https://github.com/raycrafter-optical-design/raycrafter/issues/257), stage A; `tolerancing`, added to a run with `--only tolerancing` or with the first run.) Each file in `tolerancing/` is this design's export with one build error of RayCrafter's tolerance set written in, at + and - its tolerance (`tolerancing/errors.json`; written by `evaluation_tools/from_raycrafter/tolerancing_designs.py` from Zemax's conventions, not by RayCrafter). On each, Zemax checks the status is Okay, runs Quick Focus on the RMS wavefront, adds a field at the farthest diagonal (RayCrafter's diagonals are at the largest angle to the axis, so a little past the largest field in x and y angle), reads the chief rays, and reads the RMS wavefront from the centroid (RWCE) at RayCrafter's 13 field points (`fields_deg` in the settings) with the image moved 0.02 mm at a time over 0.4 mm either way.

**Predictions** (RayCrafter's `evaluate_errors`, refocus alone; all 13 fields in `tolerancing/raycrafter_predictions.json`): the refocus, the RMS wavefront on the axis and the largest over the fields, at the refocused plane.

| File | Error | Refocus (mm) | RMS on axis (waves) | Largest RMS (waves) |
|---|---|---|---|---|
| `250mm_TL_achro_obj_at_infinity.zmx` | none (the design) | -0.31980 | 0.46524 | 0.46651 |
| `tolerancing/lens1_decentre_y_plus.zmx` | ACT508-250-A: decentre_y_mm +0.05 | -0.32093 | 0.46714 | 0.46847 |
| `tolerancing/lens1_decentre_y_minus.zmx` | ACT508-250-A: decentre_y_mm -0.05 | -0.32093 | 0.46714 | 0.46847 |
| `tolerancing/lens1_tilt_x_plus.zmx` | ACT508-250-A: tilt_x_deg +0.05 | -0.33015 | 0.48236 | 0.48402 |
| `tolerancing/lens1_tilt_x_minus.zmx` | ACT508-250-A: tilt_x_deg -0.05 | -0.33015 | 0.48236 | 0.48402 |
| `tolerancing/lens1_wedge_x_plus.zmx` | ACT508-250-A: wedge_x_deg +0.05 | -0.32746 | 0.47808 | 0.47976 |
| `tolerancing/lens1_wedge_x_minus.zmx` | ACT508-250-A: wedge_x_deg -0.05 | -0.32746 | 0.47808 | 0.47976 |
| `tolerancing/lens1_centre_thickness_plus.zmx` | ACT508-250-A: centre_thickness_mm +0.2 | -0.45009 | 0.46601 | 0.46601 |
| `tolerancing/lens1_centre_thickness_minus.zmx` | ACT508-250-A: centre_thickness_mm -0.2 | -0.19027 | 0.46575 | 0.46654 |
| `tolerancing/lens1_focal_length_plus.zmx` | ACT508-250-A: focal_length_percent +1 | +2.16907 | 0.46078 | 0.46078 |
| `tolerancing/lens1_focal_length_minus.zmx` | ACT508-250-A: focal_length_percent -1 | -2.80961 | 0.47137 | 0.47168 |

**Pass** (`pages/tolerancing_section.py`, the site's own tolerances): each field's RMS wavefront, Zemax's read off its curve at RayCrafter's refocused plane, a Match on `RMS_WAVEFRONT` (within 1e-3 waves); the refocus, where the largest of Zemax's curves is least, a Match on `BEST_FOCUS` (within the larger of 1e-4 mm and a hundredth of the depth of focus: 0.87 um on the achromat). RayCrafter stops refocusing within 1e-3 mm, so the refocus compared is its own run on to 1e-5 mm (`refocus_fine_mm` in the predictions). A dry run with RayCrafter's own RMS wavefront through focus in place of Zemax's (each build's image moved and traced again, about where Quick Focus would put it) matches on every row: within 4e-7 waves, and the refocus within 1.2e-4 mm (7e-4 mm with RayCrafter's refocus as it stops). On the design's own file, every point at the largest angle to the axis must have its chief ray as high on the image as the file's largest field (to 1e-6 of it), or the rows are one Fail: the points are not RayCrafter's.

**Other outcomes:** the design's own file off, but its builds' changes from it right: the standard set's wavefront, not the builds. One kind of error off on every lens: that error is written differently in the two (its convention in `perturbed_designs.with_errors`, or RayCrafter's `perturbation`). The RMS right but the refocus off: the refocus criterion (RayCrafter's minimax of the 13 fields), not the builds. A file Zemax calls not Okay is a failed step: a fault in the request.

## Tolerancing, stage B: Zemax's own sensitivity table

([raycrafter #257](https://github.com/raycrafter-optical-design/raycrafter/issues/257), stage B; `--only zemax_tolerancer`.) Zemax's Tolerancing tool in Sensitivity mode on this lens and the beam on its axis alone, where no average over fields enters: the criterion is the RMS wavefront, the image distance is the one compensator, and there is no Monte Carlo. `on_axis.zmx` is the export with the stop on a plane of its own, or Zemax would move the beam with the lens. **The tool has not been driven by script here before**, so this lens, whose answer is known, is its first use.

**Predictions** (RayCrafter, RMS wavefront refocused, waves): the design 0.014685. Zemax's number is its nominal criterion plus its estimated change. The script first puts the image at the on-axis best with Quick Focus (predicted: -0.042 mm).

| Operand | Size | At − | At + | Turned about the middle instead, at + |
|---|---|---|---|---|
| TEDX | 4 | 0.016649 | 0.016649 |  |
| TEDY | 4 | 0.016649 | 0.016649 |  |
| TETX | 1 | 0.142130 | 0.142130 | 0.140168 |
| TETY | 1 | 0.142130 | 0.142130 | 0.140168 |
| TSTX | 0.2 | 0.083996 | 0.083996 |  |
| TSTY | 0.2 | 0.083996 | 0.083996 |  |
| TTHI | 1 | 0.011605 | 0.017773 |  |

`TETX` and `TETY` turn the lens about its front vertex, by Zemax's documentation; RayCrafter turns it about the middle of its thickness. The predictions allow for it (the middle's move goes in as a decentre), and the last column is what a turn about the middle would give. The lens files Zemax saves of its own tilted systems (`saved/`) show which it does.

**Pass:** each within `RMS_WAVEFRONT` (1e-3 waves). **Other outcomes:** 0.061 for `TEDX` and `TEDY`, 0.34 for the tilts and 0.25 for `TSTX` and `TSTY` would mean that Zemax's criterion is taken from the chief ray, not the centroid. **If the step fails** (a name of the API, a setting that does not take), `sensitivity_failed.json`, `tolerance_editor.csv`, `settings.json` and `report.txt` say why and how far it came.
