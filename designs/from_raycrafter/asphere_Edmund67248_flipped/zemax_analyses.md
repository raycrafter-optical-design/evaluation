# Zemax analyses: Asphere Edmund67248, turned round

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Edmund 67248 (f/0.75), turned round, under a collimated 20 mm beam at 587.6 nm, 0 and 1 degree, image at RayCrafter's autofocus.

## What is tested ([raycrafter #160](https://github.com/raycrafter-optical-design/raycrafter/issues/160))

RayCrafter's ZMX export of an asphere (it writes the PARM lines itself), and the rays through it traced by both programs. Turned round, so the radius and every coefficient change sign, and the spherical aberration is large: no wave-based quantity is asked for.

Not asked for (`sampling.skip`): `wavefront_map`, `zernike_standard`, `opd_fan`, `huygens_psf`, `fft_mtf`, `strehl_vs_field`.

## Image Simulation's sampling ([evaluation #193](https://github.com/raycrafter-optical-design/evaluation/issues/193))

**Question** (as on `asphere_ACL2520U_flipped`, whose `zemax_analyses.md` gives the method in
full). RayCrafter and Geometric Image Analysis wash the chessboard out; Zemax's two Image
Simulations, run at their default sampling, show it almost sharp. Is that because each PSF is cut
to a window of `ImageSampling` bitmap pixels?

**Why the sampling.** Here a pixel is 1.26 µm (the 512-pixel bitmap over the picture's 0.646 mm
image). The blur is RMS spot radius 712 µm, largest 1313 µm on the axis and 1385 µm at 1 deg:
about 2200 pixels across. Asked for, on `image_simulation_geometric` only: `ImageSampling`
S_2048x2048 (a 2.59 mm window, which holds 99.9 % of the axial geometric PSF; S_1024x1024 holds
74 %), `PupilSampling` S_1024x1024, `PSFXPoints` and `PSFYPoints` 3 (the blur changes
by under 0.1 % from 0 to 1 deg). `image_simulation_diffraction` stays at Zemax's defaults, as there.

**Run** (not picked up by `--pending`), in `evaluation_tools/from_zemax`:

    python make_zemax_reference.py --only image_simulation asphere_Edmund67248_flipped

Cost: 9 PSFs of 2048 x 2048 (0.3 GB as doubles). If it fails for memory or time, the fallback is `ImageSampling` S_1024x1024: by the emulation its board contrast is already the unclipped 0.062. Every setting is read back
before and after the run; one not held as given is listed in `not_taken` and fails the step, with
the images still written.

**Board contrast** (W - B) / (W + B), inner 6 x 6 squares, as on `asphere_ACL2520U_flipped`. Now
(run of 2026-12-22): RayCrafter 0.107, Geometric Image Analysis 0.050, Image Simulation geometric
1.000, diffraction 1.000.

**Prediction.** The emulation (the board convolved with Zemax's axial ray fan, the PSF cut to N
bitmap pixels) gives 1.00 at N = 32 or 64, 0.27 at 128, 0.13 at 256, 0.077 at 512, 0.062 from 1024 up and with no window. With the window asked for, Image Simulation, geometric, should
give 0.04 to 0.12; the diffraction panel should stay near 1.00.

**Pass rule and when it comes in:** as on `asphere_ACL2520U_flipped`. The script moves the first
run's `image_simulation/` to `superseded/2026-12-22_image_simulation_settings_changed/` itself
(now in the git history, commit ce244c057),
and the new run is the reference.

**Run 2026-12-25 11:07 (no failed step, `not_taken` empty): the default PSF window was the cause.** With the window
asked for, Image Simulation, geometric, washes the board out as RayCrafter and Geometric Image Analysis do. The
diffraction one, left at Zemax's defaults, stays sharp, and reads back `ImageSampling` S_32x32, `PupilSampling` S_32x32 and 3 x 3 PSFs.

| Panel | Board contrast, 2026-12-22 | 2026-12-25 |
|---|---|---|
| RayCrafter | 0.109 | 0.109 |
| Geometric Image Analysis | 0.053 | 0.050 |
| Image Simulation, geometric | 1.000 | 0.052 (predicted 0.04 to 0.12) |
| Image Simulation, diffraction | 1.000 | 1.000 |
