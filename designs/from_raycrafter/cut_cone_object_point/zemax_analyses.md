# Zemax analyses: Cut-cone object point: MTF

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run in Zemax.

## The design

The regression test of raycrafter #142 (the MTF cutoff was too high for an object point whose cone
a lens rim cuts) and #174 (the MTF tab is now computed from RayCrafter's own rays).

Two object points, on the axis and 1 mm from it, each with an object-space NA of 0.3 at 555 nm
(a half-angle of 17.5 deg). The object plane is at z = 0 and the lens, a Thorlabs AC254-100-A
(f = 100.1 mm, 25.4 mm across, the stop on its first surface), has its front 400 mm away. Its rim
is at 12.7 mm, so it lets through rays up to NA 12.7 / 400.2 = 0.032: about a tenth of the cone's
half-angle, and 1.2 % of the rays RayCrafter launches (its vignetting figure). The image plane is
at z = 536.23 mm, at RayCrafter's autofocus for the axial point (magnification -0.33).

The numbers to expect: the light that gets through has an image-space NA of about 0.085 and so a
diffraction cutoff of about 308 cycles/mm (RayCrafter's polychromatic MTF with the pinned version).
The whole cone, NA 0.3 at the object, is about NA 0.1 at the image (0.3 x 0.33) and would give
about 360 cycles/mm: that is the too-high cutoff of the bug, 17 % too far, and Zemax must not
give it.

An achromat is used because Zemax then sees a real rim (the `CLAP` of the surface), not an
ideal lens whose aperture the export has to invent. The aberrations are large (RMS spot about
13 um against an Airy radius of 3.5 um), so the MTF is low, but the cutoff, where it falls to
zero, is still set by the pupil. RayCrafter's Optiland-based MTF (`Bench.mtf`) gives nothing for
this design (its aberration check refuses it); the all-wavelengths MTF (`polychromatic_mtf`) is
what the MTF tab shows.

## What is compared

One system, `as_exported`: `cut_cone_object_point.zmx` exactly as RayCrafter exported it
(`left_out_of_zmx` is empty: nothing was left out). The run refuses to start unless the file fits
`zmx_export.json`. The comparison is the ordinary one of `from_raycrafter/compare_zemax.py`; no
special code is needed, as the case is an object point with an NA (as in `simple_paraxial_microscope`).
Pay attention to:

| # | Zemax result | Files (in `as_exported/`) | Why |
|---|---|---|---|
| 1 | FFT MTF, tangential and sagittal, both fields, to 400 cycles/mm | `field_*/fft_mtf*` | **The point of the design**: where it falls to zero (about 308 cycles/mm), and that Zemax's does not go to that of NA 0.3 |
| 2 | Image-space F-number, working F/# and pupils | `fields.csv` | How much of the cone Zemax lets through; the image-space NA of about 0.085 |
| 3 | Rays at the image, how far they reach on each surface, how many are vignetted | `rays_at_image.csv`, `surfaces.csv` | The rim must stop about 99 % of the cone |
| 4 | Spot diagram and RMS spot radius | `field_*/spot.txt`, `fields.csv` | RayCrafter about 13 um (on axis) |
| 5 | Chief ray, EFL, magnification | `fields.csv` | Object distance, and the 1 mm field (chief ray at -0.33 mm at the image) |
| 6 | RMS wavefront and Strehl ratio, Huygens PSF, field curvature, distortion, ray fans | as for `simple_paraxial_microscope` | Context; the aberrations are large |

Zemax's pupil grid is sampled over the whole NA 0.3 cone, so its FFT pupil has about 10 % of its
diameter inside the rim: that is how Zemax's own MTF may differ (a coarse pupil, or a cutoff scaled
by the full cone). Look at that first if the cutoffs disagree; the first-run notes should say which.

## Suggested tolerances (to settle when the Zemax numbers are in)

As for `simple_paraxial_microscope`. For this design the cutoff of the MTF is the point: it should
agree to a few per cent of 308 cycles/mm, much less than the 17 % between the cut and the whole cone.

## Left out, and why

- **Chromatic analyses:** the design has one wavelength.
- **Coatings and transmission:** the export has no coatings.
