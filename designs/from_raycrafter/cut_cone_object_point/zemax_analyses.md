# Zemax analyses: Cut-cone object point: MTF

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. First run on 2026-12-02 (OpticStudio 24.1.3).

## The design

The regression test of raycrafter #142 (the MTF cutoff was too high for an object point whose cone
a lens rim cuts) and #174 (the MTF tab is now computed from RayCrafter's own rays).

Two object points, on the axis and 1 mm from it, each with an object-space NA of 0.04 at 555 nm.
The object plane is at z = 0 and the lens, a Thorlabs AC254-100-A (f = 100.1 mm, 25.4 mm across,
the stop on its first surface), has its front 400 mm away. Its rim is at 12.7 mm, so it lets
through rays up to NA 12.7 / 400.2 = 0.0317: 79 % of the cone's diameter (62 % of the rays
RayCrafter launches). The image plane is at z = 536.29 mm, RayCrafter's autofocus for the axial
point (magnification -0.332).

**Why NA 0.04 and not larger.** With a much larger NA (0.3, say) only about 1 % of the cone gets
through, so the FFT pupil of either program has only about 10 points across the light that
passes, and the cutoff found depends on that sampling and not on the physics. At 0.04 the passing
part is about 80 % of the pupil, well sampled, and the cut and the whole cone still differ clearly.

The numbers to expect (RayCrafter, pinned commit 28c6c4b): the light that gets through has an
image-space NA of about 0.095, so the all-wavelengths MTF (`polychromatic_mtf`, what the MTF tab
shows) ends at 343 cycles/mm, on axis and at 1 mm. The whole cone would give about
2 x (0.04 / 0.332) / 0.555 um = 434 cycles/mm: that is the too-high cutoff of the bug (Optiland's
`Bench.mtf` still gives 441 and 434 cycles/mm here), 27 % too far, and Zemax must not give it.

An achromat is used because Zemax then sees a real rim (the `CLAP` of the surface), not an
ideal lens whose aperture the export has to invent. The aberrations are large (RMS spot about
11 um against an Airy radius of 4.2 um), so the MTF is low, but the cutoff, where it falls to
zero, is still set by the pupil.

## What is compared

One system, `as_exported`: `cut_cone_object_point.zmx` exactly as RayCrafter exported it
(`left_out_of_zmx` is empty: nothing was left out). The run refuses to start unless the file fits
`zmx_export.json`. The comparison is the ordinary one of `from_raycrafter/compare_zemax.py`; no
special code is needed, as the case is an object point with an NA (as in `simple_paraxial_microscope`).
Pay attention to:

| # | Zemax result | Files (in `as_exported/`) | Why |
|---|---|---|---|
| 1 | FFT MTF, tangential and sagittal, both fields, to 500 cycles/mm | `field_*/fft_mtf*` | **The point of the design**: where it falls to zero (about 343 cycles/mm), and that Zemax's does not go to the whole cone's (about 434) |
| 2 | Image-space F-number, working F/# and pupils | `fields.csv` | How much of the cone Zemax lets through; the image-space NA of about 0.095 |
| 3 | Rays at the image, how far they reach on each surface, how many are vignetted | `rays_at_image.csv`, `surfaces.csv` | The rim must stop about 38 % of the rays |
| 4 | Spot diagram and RMS spot radius | `field_*/spot.txt`, `fields.csv` | RayCrafter about 11 um (on axis) |
| 5 | Chief ray, EFL, magnification | `fields.csv` | Object distance, and the 1 mm field (chief ray at -0.33 mm at the image) |
| 6 | RMS wavefront and Strehl ratio, Huygens PSF, field curvature, distortion, ray fans | as for `simple_paraxial_microscope` | Context; the aberrations are large |

If the cutoffs disagree, look at how Zemax scales its FFT pupil (to the whole NA 0.04 cone or to the
light that gets through): that is what the cutoff depends on.

## What Zemax gave

- **MTF cutoff:** Zemax's FFT MTF falls to nothing at 347.8 cycles/mm on axis and 346.2 at 1 mm,
  the cutoff of the light the rim lets through (RayCrafter: 343). The whole cone would give about
  434. RayCrafter's all-wavelengths MTF agrees to 1.4 % (curves within 0.007); its one-wavelength
  MTF (`Bench.mtf`, Optiland) ends at 441 and 434: **Fail**, the bug of raycrafter #142, shown by
  the "cutoff frequency" rows (the curves themselves differ by under 0.01 because the aberrated
  MTF is low there).
- **Rays:** Zemax traces 331 rays, 169 of which get through the rim. RayCrafter's spot has 61 rays,
  a pattern fitted to the opening, so the rays are not paired (`compare_zemax.py` says so in a row
  and compares the RMS spot of Zemax's rays that get through, 11.07 and 11.11 um, with
  RayCrafter's 10.83 and 10.90: 2.2 % apart, a **Fail** at the 2 % tolerance). Zemax's own RMS
  spot operand (34 um) counts the rays that are stopped, so it is on record only.
- **Also failing:** RMS wavefront (Zemax 0.82 waves, RayCrafter 0.33), Strehl at 1 mm (0.133 and
  0.170), and RMS spot against focus. These are not the MTF; they are probably Zemax's wavefront and
  focus-scan operands counting the stopped part of the pupil. Not investigated yet.

## Suggested tolerances (to settle when the Zemax numbers are in)

As for `simple_paraxial_microscope`. For this design the cutoff of the MTF is the point: it should
agree to a few per cent of 343 cycles/mm, much less than the 27 % between the cut and the whole cone.

## Left out, and why

- **Chromatic analyses:** the design has one wavelength.
- **Coatings and transmission:** the export has no coatings.

## Settings asked for in the investigate round ([evaluation #263](https://github.com/raycrafter-optical-design/evaluation/issues/263))

Zemax's Huygens MTF is asked for ([evaluation #263](https://github.com/raycrafter-optical-design/evaluation/issues/263)), on a 512 x 512 pupil and a 512 x 512 image of 1.0 um pixels (a 0.51 mm window,
10 times the spot's diameter; Nyquist 500 cycles/mm, as `mtf_max_per_mm`), and the FFT MTF on a 512 x 512 pupil (was 256;
`zernike_pupil` keeps the Zernike fit at 256).

Prediction: the FFT MTF moves by no more than 0.001, which rules out Zemax's FFT sampling as the cause of the 0.0043;
RayCrafter is within 0.005 of the Huygens MTF. If it is not, the remainder is in RayCrafter: reopen it.

**Run 2026-12-24 17:40 (no failed step).** The FFT MTF on a 512 x 512 pupil moves by up to 0.0021 from the 256 x 256 one (predicted: no more than 0.001), so Zemax's FFT sampling accounts for some of the 0.0043,
not all. Zemax's Huygens MTF is 0.0061 from RayCrafter on axis, 0.0048 and 0.0061 (tangential, sagittal) at 1 mm (predicted: within 0.005): a little above, so the remainder is not shown to be
in Zemax; open ([evaluation #263](https://github.com/raycrafter-optical-design/evaluation/issues/263)). The row stays Partial (0.0061, against the Huygens MTF; it was 0.0066 against the FFT MTF).
