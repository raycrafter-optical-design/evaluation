# Zemax analyses: Galilean telescope with an eye

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. First run on 2026-12-01; the comparison is in `raycrafter_analysis/`
and the page.

## The design

An ACT508-300-A objective (BK7 and SF2), a LC2679 negative lens (N-SF11) as the eyepiece, and an ideal
17 mm lens as the eye that brings the beams to a focus, with a 50 mm collimated beam at 0.555 um and
fields 0 and 1.5 degrees, f/3.5 (Airy radius 2.4 um).

**Why this one:** A multi-element system with a negative lens, glass of three kinds, an ideal lens and an off-axis field.

## What is run

One system, `as_exported`: `Galilean_telescope.zmx` exactly as RayCrafter exported it, at its own fields.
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

BK7 and SF2 (not N-BK7, N-SF2) are old glass names: `system.json` gives Zemax's catalogue and index for each. The run stops, on purpose, if this PC has no data for one. The eye is an ideal lens of f = 17 mm. `PARM 2 1` in the `.zmx` asks Zemax to treat it as perfect in path as well as in angle; the wavefronts depend on it. The 50 mm beam nearly fills the 50.8 mm objective: see how many rays Zemax vignettes (`surfaces.csv`).

## Sampling

At 1.5 degrees the blur is 0.3 mm, or 74 waves across the pupil radius, so the pupil has 1024 x 1024 points (Huygens 512 x 512, 0.3 waves a point). The Huygens image is 64 um wide on axis and 640 um at 1.5 degrees.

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

### Zemax's settings for the re-run ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256))

Zemax's first Geometric MTF (Rob's run eb40f33ac, 2026-12-23: 128 x 128 rays, to the design's
`mtf_max_per_mm`, 200 cycles/mm, which Zemax sampled every 2 cycles/mm, 100 frequencies) differed
from RayCrafter's by more than 0.03 (0.127 at 1.5 degrees, as scored), the worst at Zemax's first or
second frequency. The geometric MTF of a spot many waves wide falls to near 0 far below the
diffraction cutoff, so Zemax had few samples where the curve falls. RayCrafter's curve does not move
with its own ray grid (#256), so Zemax is asked again, with finer settings, before the row is scored
(`sampling.geometric_mtf`):

- `max_per_mm` 65 cycles/mm: about 8 / (RMS spot radius) at the worst field, 1.5 degrees, where
  Zemax's own RMS spot radius (centroid) is 122.1 µm (8 / 0.1221 mm = 65.5 cycles/mm). By then the
  curve has fallen to near 0. RayCrafter's own geometric MTF goes to at most 8 / (its RMS spot
  radius) too.
- `sample_size` `S_1024x1024`: 1024 x 1024 rays across the pupil, 64 times as many as before.
- `multiply_by_diffraction_limit` on, as before and as RayCrafter's is.

No ZOS-API setting for the frequency step is known here (the script sets none): Zemax chooses it. In
every Geometric MTF it has made here (12 designs), the step is the smallest 1, 2 or 5 times a power
of ten that is at least a hundredth of the maximum frequency. So 65 cycles/mm should give a step of
1 cycles/mm and 65 frequencies (before: 2 and 100). It did.

**Expected:** if Zemax's coarse sampling caused the Fails, its new curve comes within 0.03 of
RayCrafter's at every field, as the pass rule above asks. If it is still more than 0.03 away, the
cause is not the sampling, and #256 stays open. The axis, near the diffraction limit, is now checked
only up to 65 cycles/mm, not to its cutoff; it passed to the cutoff before (0.0018, a spot of 4.9 µm
RMS), and RayCrafter's curve there runs to the cutoff, so it is compared at Zemax's frequencies, up to 65 cycles/mm. The settings changed, so `--pending` runs the whole design again; nothing
else was changed, so the other analyses should repeat. The result is below.

## Result: Zemax's re-run of 2026-12-23 (b4adadd7b), RayCrafter dev 54b0ced7

**The pass holds at both fields.** At Zemax's frequencies (every 1 cycles/mm to 65), RayCrafter's geometric MTF is within 0.0014 of Zemax's on the axis and 0.0058 at 1.5 degrees (tangential, 6 cycles/mm: 0.155 against 0.149). The row "Geometric MTF, every field" is Partial against the MTF's 0.005 match limit. Scored at Zemax's own frequencies (its `geometric_mtf.txt`), as far as RayCrafter's curve goes, as the pass rule says; before, the row used Zemax's plot series between them. Zemax's first run (eb40f33ac: every 2 cycles/mm to 200, 128 x 128 rays) was 0.109 away at 1.5 degrees (2 cycles/mm, tangential: Zemax 0.520, now 0.410; RayCrafter 0.412), so that Fail was Zemax's coarse sampling ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)). **Worked out at Zemax's frequencies** ([evaluation #253](https://github.com/raycrafter-optical-design/evaluation/issues/253)): RayCrafter's transfer at each of them, no longer read by straight lines between its own points, is within 0.0033 and 0.0066 of Zemax's (1.5 degrees, tangential, 5 cycles/mm: 0.167 against 0.173). It agrees with the transfer of Zemax's own rays (`rays_at_image.csv`) to 0.0013 at every frequency, so what is left is Zemax's ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)).
