# Zemax analyses: Asphere AL7560, turned round

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Thorlabs AL7560, with high-order terms below 1e-16, turned round, under a collimated 30 mm beam at 587.6 nm, 0 and 1 degree, image at RayCrafter's autofocus.

## What is tested ([raycrafter #160](https://github.com/raycrafter-optical-design/raycrafter/issues/160))

RayCrafter's ZMX export of an asphere (it writes the PARM lines itself), and the rays through it traced by both programs. Turned round, so the radius and every coefficient change sign, and the spherical aberration is large: no wave-based quantity is asked for.

Not asked for (`sampling.skip`): `wavefront_map`, `zernike_standard`, `opd_fan`, `huygens_psf`, `fft_mtf`, `strehl_vs_field`.

## Image Simulation's sampling ([evaluation #193](https://github.com/raycrafter-optical-design/evaluation/issues/193))

**Question** (as on `asphere_ACL2520U_flipped`, whose `zemax_analyses.md` gives the method in
full). RayCrafter and Geometric Image Analysis wash the chessboard out; Zemax's two Image
Simulations, run at their default sampling, show it almost sharp. Is that because each PSF is cut
to a window of `ImageSampling` bitmap pixels?

**Why the sampling.** Here a pixel is 2.59 µm (the 512-pixel bitmap over the picture's 1.327 mm
image). The blur is RMS spot radius 749 µm, largest 1363 µm on the axis and 1409 µm at 1 deg:
about 1100 pixels across. Asked for, on `image_simulation_geometric` only: `ImageSampling`
S_1024x1024 (a 2.65 mm window, which holds 99.9 % of the axial geometric PSF; S_512x512 holds
70 %), `PupilSampling` S_1024x1024, `PSFXPoints` and `PSFYPoints` 3 (the blur changes
by under 0.01 % from 0 to 1 deg). `image_simulation_diffraction` stays at Zemax's defaults, as there.

**Run** (not picked up by `--pending`), in `evaluation_tools/from_zemax`:

    python make_zemax_reference.py --only image_simulation asphere_AL7560_flipped

Cost: 9 PSFs of 1024 x 1024 (0.08 GB as doubles). If it fails for memory or time, ask for `PupilSampling` S_512x512. Every setting is read back
before and after the run; one not held as given is listed in `not_taken` and fails the step, with
the images still written.

**Board contrast** (W - B) / (W + B), inner 6 x 6 squares, as on `asphere_ACL2520U_flipped`. Now
(run of 2026-12-22): RayCrafter 0.047, Geometric Image Analysis 0.060, Image Simulation geometric
0.999, diffraction 0.999.

**Prediction.** The emulation (the board convolved with Zemax's axial ray fan, the PSF cut to N
bitmap pixels) gives 1.00 at N = 32 or 64, 0.25 at 128, 0.12 at 256, 0.063 at 512, 0.076 from 1024 up and with no window. With the window asked for, Image Simulation, geometric, should
give 0.04 to 0.12; the diffraction panel should stay near 1.00.

**Pass rule and when it comes in:** as on `asphere_ACL2520U_flipped`. The script moves the first
run's `image_simulation/` to `superseded/2026-12-22_image_simulation_settings_changed/` itself
(now in the git history, commit ce244c057),
and the new run is the reference.

**Run 2026-12-25 11:06 (no failed step, `not_taken` empty): the default PSF window was the cause.** With the window
asked for, Image Simulation, geometric, washes the board out as RayCrafter and Geometric Image Analysis do. The
diffraction one, left at Zemax's defaults, stays sharp, and reads back `ImageSampling` S_32x32, `PupilSampling` S_32x32 and 3 x 3 PSFs.

| Panel | Board contrast, 2026-12-22 | 2026-12-25 |
|---|---|---|
| RayCrafter | 0.049 | 0.049 |
| Geometric Image Analysis | 0.061 | 0.064 |
| Image Simulation, geometric | 1.000 | 0.063 (predicted 0.04 to 0.12) |
| Image Simulation, diffraction | 1.000 | 1.000 |
