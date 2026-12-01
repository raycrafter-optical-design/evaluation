# Zemax analyses: AI Nikkor 105mm f/1.8S

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Nothing here has been run in Zemax yet.

## The design

The AI Nikkor 105mm f/1.8S from RayCrafter's catalogue (part Note59-Fig1, from
lens-designs.com), 11 surfaces in five glasses, with a floating stop
at a flat dummy surface. RayCrafter gives EFL 104.98 mm at f/1.72 (Airy radius 1.2 um) and fields 0, 2
and 4 degrees at 0.555 um.

**Why this one:** The fastest of the three: steep rays, an RMS spot of about 30 um and 3 waves RMS of wavefront, so RayCrafter declines its Strehl ratio and diffraction MTF. RayCrafter's spot diagram keeps only 91 of 127 rays even on axis: its outer ring is lost.

## What is run

One system, `as_exported`: `Nikkor_105mm_f1.8.zmx` exactly as RayCrafter exported it, at its own fields.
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
| D9 | RMS spot against focus, +/-1 mm | `rms_spot_vs_focus*` | plot |
| D10 | Seidel coefficients | `seidel.txt` | no |

"Yes" and "plot" mean that we expect RayCrafter to give it, not that it has been compared.

## Look at first

The aperture floats by the stop size (`FLOA`): the stop (surface 7, semi-diameter 17.09 mm) sets the entrance pupil, 61.1 mm across by RayCrafter. Zemax may report another aperture value for a floating aperture; a warning about that alone is not a problem, but compare the entrance pupil in `fields.csv`. Whether Zemax also stops rays on axis, and where (`surfaces.csv`): RayCrafter loses the outer ring of its spot diagram. The file names the glass catalogue OHARA-CALDWELL, which came with the published Zemax file of this lens, not with OpticStudio. If this PC has no `OHARA-CALDWELL.AGF` Zemax will not find the glasses (OHARA, and H-LAK52, a CDGM name) and the run stops, on purpose: then ask before going on; the `.zmx` must not be edited by hand.

## Sampling

About 3 waves RMS and perhaps 10 peak to valley across the pupil radius: 512 x 512 pupil points. The Huygens image is 192 um wide, against a blur of 56 um.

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
