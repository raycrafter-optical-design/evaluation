# Zemax analyses: Asphere ACL2520U, turned round

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Thorlabs ACL2520U-A conic condenser, turned round, under a collimated 12 mm beam at 587.6 nm, 0 and 1 degree, image at RayCrafter's autofocus.

## What is tested ([raycrafter #160](https://github.com/raycrafter-optical-design/raycrafter/issues/160))

RayCrafter's ZMX export of an asphere (it writes the PARM lines itself), and the rays through it traced by both programs. Turned round, so the radius and every coefficient change sign, and the spherical aberration is large: no wave-based quantity is asked for.

Not asked for (`sampling.skip`): `wavefront_map`, `zernike_standard`, `opd_fan`, `huygens_psf`, `fft_mtf`, `strehl_vs_field`.
