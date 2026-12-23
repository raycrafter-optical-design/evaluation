# Zemax analyses: a 3 mm plate turned 6 degrees about x, water in front and air behind

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it); this design was picked up
by `--pending`. Nothing is set by hand in OpticStudio, and the script needed no new step.

## The design

A Thorlabs AC254-100-A achromat under a 10 mm collimated beam of 550 nm light. Water fills the space from its back
face to a 3 mm N-BK7 window, 25.4 mm across, 43.5 mm behind it and turned 6 degrees about x. Air is behind the window.
The image plane is at z = 248.270 mm, RayCrafter's best focus (smallest RMS spot).
Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.liquid_and_curved_image_designs`;
`export_zmx` writes the `.zmx`.

## What is tested ([raycrafter #525](https://github.com/raycrafter-optical-design/raycrafter/issues/525))

The export of a tilted plate with a different medium on each side. With water on one side the plate no longer only
shifts the beam: it turns it, as a prism does. A medium lost or put on the wrong side moves the chief ray by
millimetres. The numbers are compared by `from_raycrafter/plate_tilt_comparison.py`, as for `plate_tilt_30deg_about_x`.

## Why 6 degrees (evaluation #225, WP3d; Rob, 2026-12-23)

Until 2026-12-23 the window was turned 20 degrees and the image plane was 1 mm in front of the focus. Zemax gave
2.75 waves RMS there and a Strehl ratio of 0.001 in both programs, so no Strehl ratio or MTF meant anything. A
misaligned window or coverslip is turned a few degrees, which gives about 0.1 to 0.3 waves RMS. That run, its export
and RayCrafter's comparison with it are in `superseded/5f368290_4285ed8b/`, and are retired at every date
(`progress/retired.json`).

The tilt was chosen from RayCrafter at the pin (492ce4a9), whose RMS wavefront matched Zemax's to 1e-7 waves on the
20 degree file (2.746240 against 2.746240). Each tilt was built as here, the image plane put at the best focus, and
RayCrafter's RMS wavefront (piston and tilt removed, as Zemax's "RMS wavefront, centroid") read from `Bench.psf`:

| Tilt | RMS wavefront | Strehl ratio | Z6 |
|---|---|---|---|
| 3 deg | 0.07 waves | 0.87 | -0.053 |
| 5 deg | 0.151 waves | 0.41 | -0.147 |
| **6 deg** | **0.217 waves** | **0.19** | **-0.213** |
| 7 deg | 0.29 waves | 0.10 | -0.291 |
| 8 deg | 0.38 waves | 0.06 | -0.382 |

6 degrees is in the middle of the range, and nearly all of it is the plate's astigmatism (Z6), which the Zernike rows
test. The 1 mm defocus is dropped: alone it would give about 0.35 waves.

## Expected (RayCrafter, pin 492ce4a9)

| | RayCrafter |
|---|---|
| Chief ray at the image, x, y | 0.000000, 3.321126 mm |
| RMS spot radius (20 rings) | 11.850 µm |
| RMS x width, y width | 8.383, 8.375 µm |
| Z4 (defocus) | 0.0166 waves |
| Z5 (astigmatism, sin 2A) | 0 (to 1e-12) waves |
| Z6 (astigmatism, cos 2A) | -0.2130 waves |
| RMS wavefront | 0.2166 waves |
| Strehl ratio | 0.189 |

## Pass

The file opens without an error, Zemax shows water in front of the plate and air behind it, and the limits of
`plate_tilt_30deg_about_x` hold (`tolerances.PLATE_SPOT`, `PLATE_SHIFT`, `WAVES`): the chief ray within 1 µm in x and
in y, the RMS radius and both widths within 1 %, and Z4, Z5 and Z6 within 0.01 waves. Zemax's RMS wavefront should be
about 0.22 waves; if it is far from that, the run is not of the realistic case this file is meant to be.

## Result: Zemax's run of 2026-12-23 (OpticStudio 24.1.3; no failed step, no warning)

As expected. Zemax reads water (n = 1.334683) in front of the plate and air behind it. Its RMS wavefront
is 0.2166 waves and its Huygens Strehl ratio 0.193 (expected 0.2166 and 0.189); its own Wavefront Map gives
0.1886. The chief ray lands at (0.000000, 3.321126) mm, the RMS radius is 11.850 µm, the widths 8.383 and
8.375 µm, and Z4, Z5, Z6 are 0.0166, 0 and -0.2130 waves, each as RayCrafter expected.

At the pin (492ce4a9) every one of RayCrafter's 24 rows matches (`raycrafter_analysis/zemax_comparison.json`):
the chief ray within 4.3e-8 mm, rays at the image within 6.7e-8 mm, Z4 to Z6 within 1.8e-6 waves, the RMS
wavefront within 1.5e-8 waves, the Strehl ratio within 0.0039 (RayCrafter 0.1891) and the MTF within 0.0026.
