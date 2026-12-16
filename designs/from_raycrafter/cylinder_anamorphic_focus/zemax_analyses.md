# Zemax analyses: Anamorphic pair of cylindrical lenses focusing together

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Two plano-convex N-BK7 cylinders, 4 mm thick, 25.4 x 25.4 mm, curved side first, made with
`Bench.make_singlet_part(f, 25.4, shape="plano", centre_thickness_mm=4, cylinder=True,
width_mm=25.4)` at 587.56 nm: f = 100 mm (R = 51.680 mm) at z = 20 mm, turn 0 (power in y), and
f = 51.363 mm (R = 26.544 mm) at z = 70 mm, turned 90 degrees (power in x). The second's focal
length puts its focus on the y focus: both sections focus 48.7257 mm behind it, at z = 122.7257 mm,
where the image is. A collimated 8 mm beam at 587.56 nm, 0 and 1 degree (in y); the stop is the
first lens. Built with RayCrafter's `Bench`.

## What is tested ([raycrafter #400](https://github.com/raycrafter-optical-design/raycrafter/issues/400))

`cylinder_pcx` and `cylinder_crossed_pair` test a line focus and two foci 13 mm apart, whose
wavefront has more waves than Zemax's grids hold. Here the two sections focus together, so the
FFT MTF, the Huygens PSF and the Wavefront Map are sampled well, and the image is anamorphic: the
pupil seen from the image is an ellipse, f/12.5 along y and f/6.4 along x. It tests RayCrafter's
pupil laid out on the reference sphere (its MTF along x reaches 266 cycles/mm, along y 136), and
the reference sphere of the y section's exit pupil (100.0 mm from the image; the x section's is
far away), which Zemax also uses.

## Expected (RayCrafter, branch `cyl-wavefront-400`, 1f88e8e)

- Sections: y EFL 100.000 mm, f/12.5; x EFL 51.363 mm, f/6.42; both BFL 48.7257 mm.
- RMS wavefront (centroid) at 0, 0.25, 0.5, 0.75, 1 deg: 0.1758, 0.1768, 0.1797, 0.1847, 0.1917
  waves; Strehl ratio 0.4624, 0.4590, 0.4489, 0.4318, 0.4074.
- Huygens PSF Strehl ratio (1 um grid): 0.458 on axis, 0.404 at 1 deg.
- FFT MTF on axis, tangential / sagittal: 10 c/mm 0.897 / 0.870; 25: 0.740 / 0.618; 50: 0.508 /
  0.390; 100: 0.146 / 0.161; 200: 0 / 0.009. At 1 deg: 25: 0.696 / 0.584; 50: 0.441 / 0.352;
  100: 0.129 / 0.139.

**Pass:** no `as_exported:` warning and no "Sampling too low"; Zemax's EFL 100.000 mm (y-z plane);
the rays at the image within 1e-4 mm of RayCrafter's; RMS wavefront within 1 %; Strehl ratio
within 0.01; FFT MTF within 0.02 at every frequency below each section's cutoff (a sagittal
frequency scale off by the two f-numbers' ratio would show as 0.1 or more at 50 c/mm).
