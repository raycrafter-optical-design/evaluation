# Zemax analyses: Distortion of a finite object, defocused

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

The finite-object system with the image 53.9 mm behind the last lens, 10 mm from the earlier design.

## What is tested ([raycrafter #69](https://github.com/raycrafter-optical-design/raycrafter/issues/69))

RayCrafter's undistorted reference. If it used the paraxial magnification, a defocused image would show about +13 % distortion.

Not asked for (`sampling.skip`): `wavefront_map`, `zernike_standard`, `opd_fan`, `huygens_psf`, `fft_mtf`, `strehl_vs_field`.
