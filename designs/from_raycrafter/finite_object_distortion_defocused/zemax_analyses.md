# Zemax analyses: Distortion of a finite object, defocused

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

The finite-object system with the image 53.9 mm behind the last lens, 10 mm from the earlier design.

## What is tested ([raycrafter #69](https://github.com/raycrafter-optical-design/raycrafter/issues/69))

RayCrafter's undistorted reference. If it used the paraxial magnification, a defocused image would show about +13 % distortion.

Not asked for (`sampling.skip`): `wavefront_map`, `zernike_standard`, `opd_fan`, `huygens_psf`, `fft_mtf`, `strehl_vs_field`.

## Image Simulation's sampling ([evaluation #193](https://github.com/raycrafter-optical-design/evaluation/issues/193))

**Question.** RayCrafter and Zemax's Geometric Image Analysis wash the chessboard out; Zemax's two
Image Simulations show it almost sharp. Is that because Image Simulation was run at its default
sampling? The first run passed no sampling, and `image_simulation_run.json` read back only the
pixel size (0: Zemax's default).

**Why the sampling.** Image Simulation takes each PSF over a window of `ImageSampling` pixels of
the source bitmap round each grid point, and a PSF larger than that is cut off. Here a pixel is
8.26 µm (the 512-pixel bitmap over the picture's 4.23 mm image). The blur is RMS spot radius 681 µm on the axis and 704 µm at 5 mm, largest 936 µm and 1004 µm: about 245 pixels across. A default window of 0.26 mm (32 pixels) or 0.53 mm (64 pixels)
keeps only the sharp core of the blur. Asked for, on `image_simulation_geometric` only:
`ImageSampling` S_512x512 (a 4.23 mm window, twice the 2.0 mm blur; S_256x256, 2.11 mm, would only just hold the blur at 5 mm), `PupilSampling` S_512x512 (about 0.2 million rays a PSF, as about 47 000 pixels lie under the blur), `PSFXPoints` and `PSFYPoints` 7 (the blur changes by 3 % over the picture).

**Not raised: `image_simulation_diffraction`**, left at Zemax's defaults so that its read-back
shows them. Diffraction cannot show here (Airy radius 3.5 µm at working F/5.2, against a blur radius of 936 µm), and a Huygens PSF that holds this blur
needs about 700 pupil points across (a Huygens PSF repeats every N x λ x F/#), with a 512-pixel image: an hour or more, for a panel that cannot differ from the geometric one. It is run again unchanged.

**Run** (not picked up by `--pending`), in `evaluation_tools/from_zemax`:

    python make_zemax_reference.py --only image_simulation finite_object_distortion_defocused

Cost: 49 PSFs of 512 x 512: small. Every Image Simulation setting is read back before and after the run
(`read_back_as_set`, `read_back` in `image_simulation_run.json`); a setting not held as given is
listed in `not_taken` and fails the step, with the images still written.

**Board contrast**, the number compared: (W - B) / (W + B), where W and B are the mean grey of the white and the black squares of the inner 6 x 6 (each square's central half in width, so its central quarter; white is the top-left square's colour, frame +-`image_half_mm`). It does not depend on how a panel is scaled. Each panel of the figure is scaled to its own brightest, so a washed-out board still shows faint squares.

Board contrast now (run of 2026-12-22, RayCrafter at the current pin):

| Panel | Board contrast |
|---|---|
| RayCrafter | 0.077 |
| Geometric Image Analysis | 0.073 |
| Image Simulation, geometric | 0.999 |
| Image Simulation, diffraction | 0.999 |

**Prediction.** An emulation (the board convolved with Zemax's own axial ray fan turned round the
axis, the PSF cut to a square window of N bitmap pixels) gives board contrast 1.00 (32 or 64 pixels), 0.00 (128), 0.090 (256 and more, and with no window). So
the default run's 1.00 is what a window of 64 pixels or less gives. With the window asked for,
Image Simulation, geometric, should give 0.04 to 0.12, as Geometric Image Analysis and RayCrafter
do. The diffraction panel should stay near 1.00, and its read-back should show `ImageSampling`
S_32x32 or S_64x64.

**Pass rule.** If `not_taken` is empty and the geometric board contrast is between -0.15 and 0.15 (a board washed out, or faintly reversed), the
cause is Image Simulation's default PSF window: #193 becomes `Explained`, and the figure caption
says that Image Simulation needs `ImageSampling` larger than the blur. If it stays above 0.5 with
the settings held (check `Oversampling` in the read-back: if it is not `None`, the window in mm may be smaller by that factor), the window is not the cause: compare one of Zemax's PSFs at the board's corner
with RayCrafter's spot. Between 0.15 and 0.5, the window still cuts the blur: ask for the next
size up. If a setting is not taken, or the step fails, the test has not been made: read the
message and ask again with what this OpticStudio accepts.

**When it comes in.** `--only` runs the whole step again (Geometric Image Analysis too,
unchanged) and first moves the first run's `image_simulation/` whole to
`superseded/<date>_image_simulation_settings_changed/` itself (`set_old_step_aside`; `<date>` is
that run's own, 2026-12-22): nothing is moved by hand. That first output is now in the git history, commit ce244c057. The new run is the reference: a window
that holds the PSF is Zemax's own advice, not a test of a mode it would not use (the PSF window
has no Auto that it overrides), and Image Simulation is not scored.

**Run 2026-12-25 11:05 (no failed step, `not_taken` empty): the default PSF window was the cause.** With the window
asked for, Image Simulation, geometric, washes the board out as RayCrafter and Geometric Image Analysis do. The
diffraction one, left at Zemax's defaults, stays sharp, and reads back `ImageSampling` S_32x32, `PupilSampling` S_32x32 and 3 x 3 PSFs.

| Panel | Board contrast, 2026-12-22 | 2026-12-25 |
|---|---|---|
| RayCrafter | 0.077 | 0.077 |
| Geometric Image Analysis | 0.073 | 0.072 |
| Image Simulation, geometric | 0.999 | 0.066 (predicted 0.04 to 0.12) |
| Image Simulation, diffraction | 0.999 | 0.999 |
