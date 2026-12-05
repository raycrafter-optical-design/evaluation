# Zemax analyses: 4f scan system (RayCrafter's example)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-03, with no failed steps.

## The design

RayCrafter's Help > Examples > 4f scan system, saved by RayCrafter as `4f_scan_system.raycrafter`:
the stop at the scanner (the source plane), a Plossl scan lens of two AC254-100-A (SF5 and N-BK7),
and an ACT508-250-A tube lens (N-SF2 and N-BK7) turned round. A 4 mm beam at 0.555 um, fields 0,
2.5 and 5 degrees. The light leaves collimated, so RayCrafter ticks "Afocal Image Space" in the
file. The image plane is 1 mm behind where the tube lens images the scanner.

**Why this one:** raycrafter #124. RayCrafter once gave this system a grid distortion of 558 %,
measured where the chief rays land on an image plane at the exit pupil, which means nothing for a
collimated output. It now measures distortion on the leaving angles: -0.2416 % (f-tan) and
0.0018 % (f-theta) at 5 degrees, with an angular magnification of -0.20373. Zemax, with Afocal
Image Space ticked, should give the same. The Zemax run that closed #124 was of an earlier export,
by hand; it is kept in `zemax_evidence/raycrafter_124_4f_scan/`.

## What is run

One system, `as_exported`: `4f_scan_system.zmx` exactly as RayCrafter exported it, at its own fields.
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
| C1 | EFL, f-numbers, pupils (not meaningful where the light leaves collimated) | `fields.csv` | angular magnification |
| **D** | **Aberrations** |  |  |
| D1 | Spot diagram and RMS spot (an angle: the unit is in the text) | `field_*/spot.txt`, `field_scan.csv`, `rms_spot_vs_field*` | plot |
| D2 | RMS wavefront and Strehl ratio against field | `field_scan.csv`, `rms_wavefront_vs_field*`, `strehl_vs_field*` | plot |
| D3 | Field curvature, tangential and sagittal | `field_curvature_distortion_*` | plot |
| D4 | Distortion (f-tan and f-theta), grid distortion; on the leaving angles, as RayCrafter measures it. **The point of this design.** | `field_curvature_distortion_*`, `grid_distortion*` | plot |
| D5 | Ray fans and OPD fans | `field_*/ray_fan*`, `opd_fan*` | plot (ray fan) |
| D6 | Wavefront map, 37 standard Zernikes | `field_*/` | no |
| D7 | FFT MTF | `field_*/fft_mtf*` | plot |
| D8 | Huygens PSF with Strehl ratio | `field_*/huygens_psf*` | plot (its own PSF) |
| D9 | RMS spot against focus (Zemax scans another quantity when afocal: read the unit in the text) | `rms_spot_vs_focus*` | plot |
| D10 | Seidel coefficients | `seidel.txt` | no |

"Yes" and "plot" mean that we expect RayCrafter to give it, not that it has been compared.

## Look at first

`afocal_image_space` in `system.json` must be true (the run warns if not). Grid and f-tan
distortion against RayCrafter's numbers above. The angles of the leaving chief ray and of the 331
rays (L, M, N in `rays_at_image.csv`), not where they land. The Plossl pairing and the open
aperture RayCrafter marks as the back aperture are not in the file (the export says so, and
neither changes the light), so the file has eleven surfaces.

## Sampling

As for `keplerian_telescope_no_eye`: 1024 x 1024 points across the pupil. Zeros for the MTF and
the Huygens image ask Zemax for its own range: their units change when the image space is afocal.

## Suggested tolerances (to settle when the Zemax numbers are in)

| Quantity | Match | Partial |
|---|---|---|
| Index of refraction | 1e-6 | 1e-4 |
| Ray positions at the image | 1e-6 mm | 1e-3 mm |
| Ray directions at the image | 1e-8 | 1e-5 |
| Angular magnification | 1e-6 of the value | 0.1 % |
| RMS wavefront | 0.001 waves | 0.01 waves |
| Strehl ratio, MTF | 0.005 | 0.02 |
| Distortion | 0.005 percentage points | 0.05 |

## Left out, and why

- **Chromatic analyses:** the design has one wavelength.
- **Coatings and transmission:** the export has no coatings.
- **Flat-image and field-sweep versions** (as for the designs made in Zemax): the image is already
  flat, and the file has its own fields.

## Footprint diagram ([raycrafter #238](https://github.com/raycrafter-optical-design/raycrafter/issues/238))

Zemax's Footprint Diagram (all fields, the primary wavelength) at surface 8, the front of the tube lens (element 2), as `as_exported/footprint_surface_8.txt` (Ray X and Y Min and Max, Max Radius), and the rays round the rim of each field's pupil traced to it (`footprint_rim_rays_surface_8.csv`, the same 121 pupil points as RayCrafter's `Bench.footprint_diagram`). The scanned beams (0, 2.5, 5 degrees) pivot at the scanner and walk across the tube lens by about 14 mm: the footprint shows whether the scan stays inside the lens, the main thing a 4f scan system has to do. Tests `Bench.footprint_diagram`. Only the surfaces named in `zemax_analyses.json` (`footprint`) are done; a fold mirror cannot be (RayCrafter's footprint declines a tilted face), nor can a design whose cut beam is compared ray by ray (`cut_beam`).

## Evaluation plane ([raycrafter #245](https://github.com/raycrafter-optical-design/raycrafter/issues/245))

RayCrafter's evaluation plane at z = 146.397 mm, in the Plossl-to-tube-lens gap (a dummy surface 46.18 mm behind surface 7), where RayCrafter's RMS spot radius is 0.293, 0.872 and 3.307 um at 0, 2.5 and 5 degrees. The stop is in front of the plane, so two systems are run: `as_exported_evaluation_plane` (every surface between the dummy one and the image deleted and the image moved to the plane, "Afocal Image Space" cleared, then everything done for `as_exported`) and `as_exported_evaluation_plane_whole_design` (the whole system, the analyses taken at the dummy surface). The two should agree (the row "Zemax's two systems against each other"): the second is the check that the Wavefront Map, FFT MTF and FFT PSF have a meaningful reference at a surface that is not the image. The plane is at a near-perfect focus (RayCrafter: 0.004 to 0.063 waves), so a reference sphere centred elsewhere, or a plane, would show at once; a wrong radius about the right centre would not, and matters little at a focus. Run 8 answered it: the whole system's maps equal the image-moved ones but for 0.044 waves of defocus (rho^2) at every field, so at a surface that is not the image Zemax refers the wavefront to the paraxial focus, and the whole system's wavefront, Strehl and MTF rows are not scored.
