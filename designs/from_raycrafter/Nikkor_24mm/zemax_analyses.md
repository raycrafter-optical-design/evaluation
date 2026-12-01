# Zemax analyses: Nikkor-N Auto 24mm f/2.8

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Nothing here has been run in Zemax yet.

## The design

The NIKKOR-N Auto 24mm F2.8 retrofocus wide angle, from RayCrafter's catalogue (part Note14-Fig1, from lens-designs.com), 17 surfaces in eight glasses, with the stop floating at the
diaphragm. RayCrafter gives EFL 23.97 mm at f/4.0 (Airy radius 2.7 um) and fields 0, 2 and 4 degrees at
0.555 um; the published lens covers 42 degrees, which RayCrafter's project does not ask for.

**Why this one:** A real multi-element camera lens: many surfaces, cemented pairs, a zero air gap, a flat dummy surface and a floating stop. RMS spot about 17 um, RMS wavefront about 0.74 waves.

## What is run

One system, `as_exported`: `Nikkor_24mm.zmx` exactly as RayCrafter exported it, at its own fields.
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
| D9 | RMS spot against focus, +/-0.5 mm | `rms_spot_vs_focus*` | plot |
| D10 | Seidel coefficients | `seidel.txt` | no |

"Yes" and "plot" mean that we expect RayCrafter to give it, not that it has been compared.

## Look at first

The aperture floats by the stop size (`FLOA`): the stop (surface 10, semi-diameter 4.776 mm) sets the entrance pupil, 6.0 mm across by RayCrafter. Zemax may report another aperture value for a floating aperture; a warning about that alone is not a problem, but compare the entrance pupil in `fields.csv`. The file names the glass catalogue OHARA-CALDWELL2, which came with the published Zemax file of this lens, not with OpticStudio. If this PC has no `OHARA-CALDWELL2.AGF` Zemax will not find the glasses (seven OHARA and N-LASF9 (SCHOTT)) and the run stops, on purpose: then ask before going on; the `.zmx` must not be edited by hand.

## Sampling

The blur reaches 35 um, about 3 waves across the pupil radius, so 256 x 256 pupil points are plenty. The Huygens image is 128 um wide.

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
