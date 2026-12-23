# Zemax analyses: Keplerian telescope with an eye

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. First run on 2026-12-01; the comparison is in `raycrafter_analysis/`
and the page.

## The design

An ACT508-300-A objective (BK7 and SF2), an AC254-030-A eyepiece (N-BAF10 and N-SF6HT), and an ideal
17 mm lens as the eye, near the exit pupil, with a 50 mm collimated beam at 0.555 um and fields 0
and 1.5 degrees, f/3.4 (Airy radius 2.3 um). The image is inverted.

**Why this one:** The most surfaces of the set: two doublets and an ideal lens, with an intermediate focus. Compare with `keplerian_telescope_no_eye`, which is the same without the eye.

## What is run

One system, `as_exported`: `keplerian_telescope.zmx` exactly as RayCrafter exported it, at its own fields.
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

BK7 and SF2 (not N-BK7, N-SF2) are old glass names: `system.json` gives Zemax's catalogue and index for each. The run stops, on purpose, if this PC has no data for one. The eye is an ideal lens of f = 17 mm. `PARM 2 1` in the `.zmx` asks Zemax to treat it as perfect in path as well as in angle; the wavefronts depend on it. The sign of the EFL (RayCrafter gives -171 mm) and of the chief ray height, which an intermediate image reverses.

## Sampling

At 1.5 degrees the blur is 0.36 mm, or 94 waves across the pupil radius, so the pupil has 1024 x 1024 points (Huygens 512 x 512, 0.4 waves a point: near the limit). The Huygens image is 64 um wide on axis and 768 um at 1.5 degrees.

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

## Geometric MTF ([raycrafter #551](https://github.com/raycrafter-optical-design/raycrafter/issues/551); evaluation #225, WP8)

At 1.5 degrees the aberrations are too large for a diffraction MTF, so RayCrafter (since raycrafter
#551) gives its geometric MTF there: from where the rays land, times the diffraction limit. It is
compared only with Zemax's Geometric MTF, asked for here (`sampling.geometric_mtf`: a 128 x 128
pupil of rays, "Multiply by diffraction limit" on, to the design's `mtf_max_per_mm`).

**Pass:** RayCrafter's geometric MTF within 0.03 of Zemax's at every one of its frequencies up to
Zemax's last, both azimuths, at those fields.

## Result: Zemax run of 2026-12-23 (eb40f33ac), RayCrafter dev 54b0ced7

**The pass fails at 1.5 degrees.** At Zemax's own frequencies (every 2 cycles/mm), RayCrafter's geometric MTF is up to 0.19 from Zemax's (tangential, 2 cycles/mm: RayCrafter 0.177, Zemax 0.370, Zemax's FFT MTF 0.136). Scored: 0.2746. On the axis they agree within 0.0016 (scored 0.0010). The row Fails. Cause not located ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)): Zemax computes its Geometric MTF at only 80 to 100 round steps up to `mtf_max_per_mm`, and where it differs, Zemax's own FFT MTF is mostly nearer RayCrafter's. RayCrafter's curve does not change with a finer pupil grid (129 to 513 rays across).
