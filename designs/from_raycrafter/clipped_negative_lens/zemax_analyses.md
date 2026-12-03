# Zemax analyses: Negative lens under a wide beam

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Thorlabs ACN127-020-A (12.7 mm) under a collimated 20 mm beam at 587.6 nm.

## What is tested ([raycrafter #4](https://github.com/raycrafter-optical-design/raycrafter/issues/4), [raycrafter #5](https://github.com/raycrafter-optical-design/raycrafter/issues/5))

RayCrafter blocks rays outside the clear aperture at every surface, so a negative lens clips more at its back surface than at its front. Which rays does Zemax let through, and what f-number does it report?

Not asked for (`sampling.skip`): `field_curvature_distortion_f_tan`, `field_curvature_distortion_f_theta`, `grid_distortion`, `rms_spot_vs_field`, `rms_wavefront_vs_field`, `strehl_vs_field`, `zernike_standard`, `opd_fan`, `huygens_psf`, `fft_mtf`, `rms_spot_vs_focus`, `rms_wavefront_vs_focus`.

The run is repeated with the aperture type "Float By Stop Size" (`also_float_by_stop_size`),
to record the f-numbers Zemax then gives.

The wavefront map (64 x 64) at the axis is now asked for (it was in `sampling.skip`): the map RayCrafter's Strehl and share-of-light are checked against. **Pass:** `field_+0_deg/wavefront_map.txt` and `_grid.csv` are written.
