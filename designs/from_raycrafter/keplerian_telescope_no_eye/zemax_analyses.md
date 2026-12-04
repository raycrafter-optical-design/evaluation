# Zemax analyses: Keplerian telescope without an eye

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. First run on 2026-12-01; the comparison is in `raycrafter_analysis/`
and the page.

## The design

The telescope of `keplerian_telescope` without the eye: an ACT508-300-A objective (BK7 and SF2) and an
AC254-030-A eyepiece (N-BAF10 and N-SF6HT), with a 50 mm collimated beam at 0.555 um and fields 0 and
1.5 degrees. The light leaves collimated, so RayCrafter ticks "Afocal Image Space" in the file. The
image plane is close to the exit pupil.

**Why this one:** It tests the afocal export: that Zemax opens the file with Afocal Image Space on, and gives the angles, wavefronts and distortion RayCrafter gives.

## What is run

One system, `as_exported`: `keplerian_telescope_no_eye.zmx` exactly as RayCrafter exported it, at its own fields.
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
| C1 | EFL, f-numbers, pupils (not meaningful where the light leaves collimated) | `fields.csv` | EFL, f-number |
| **D** | **Aberrations** |  |  |
| D1 | Spot diagram and RMS spot (an angle: the unit is in the text) | `field_*/spot.txt`, `field_scan.csv`, `rms_spot_vs_field*` | plot |
| D2 | RMS wavefront and Strehl ratio against field | `field_scan.csv`, `rms_wavefront_vs_field*`, `strehl_vs_field*` | plot |
| D3 | Field curvature, tangential and sagittal | `field_curvature_distortion_*` | plot |
| D4 | Distortion (f-tan and f-theta), grid distortion; on the leaving angles, as RayCrafter measures it | `field_curvature_distortion_*`, `grid_distortion*` | plot |
| D5 | Ray fans and OPD fans | `field_*/ray_fan*`, `opd_fan*` | plot (ray fan) |
| D6 | Wavefront map, 37 standard Zernikes | `field_*/` | no |
| D7 | FFT MTF | `field_*/fft_mtf*` | plot |
| D8 | Huygens PSF with Strehl ratio | `field_*/huygens_psf*` | plot (its own PSF) |
| D9 | RMS spot against focus (Zemax scans another quantity when afocal: read the unit in the text) | `rms_spot_vs_focus*` | plot |
| D10 | Seidel coefficients | `seidel.txt` | no |

"Yes" and "plot" mean that we expect RayCrafter to give it, not that it has been compared.

## Look at first

BK7 and SF2 (not N-BK7, N-SF2) are old glass names: `system.json` gives Zemax's catalogue and index for each. The run stops, on purpose, if this PC has no data for one. `afocal_image_space` in `system.json` must be true (the run warns if not). Angles of the leaving chief ray and 331 rays (L, M, N in `rays_at_image.csv`), not their focus.

## Sampling

At 1.5 degrees there are about 82 waves across the pupil radius, so the pupil has 1024 x 1024 points. Zeros for the MTF and the Huygens image ask Zemax for its own range: their units change when the image space is afocal.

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

## Footprint diagram ([raycrafter #238](https://github.com/raycrafter-optical-design/raycrafter/issues/238))

Zemax's Footprint Diagram (all fields, the primary wavelength) at surface 4, the front of the eyepiece (element 1), as `as_exported/footprint_surface_4.txt` (Ray X and Y Min and Max, Max Radius), and the rays round the rim of each field's pupil traced to it (`footprint_rim_rays_surface_4.csv`, the same 121 pupil points as RayCrafter's `Bench.footprint_diagram`). The 50 mm beam at 1.5 degrees leaves the objective displaced by 8 mm on a 25.4 mm eyepiece: the footprint shows how near the eyepiece's edge the off-axis beam lands (the design's off-axis RMS spot is a Partial). Tests `Bench.footprint_diagram`. Only the surfaces named in `zemax_analyses.json` (`footprint`) are done; a fold mirror cannot be (RayCrafter's footprint declines a tilted face), nor can a design whose cut beam is compared ray by ray (`cut_beam`).
