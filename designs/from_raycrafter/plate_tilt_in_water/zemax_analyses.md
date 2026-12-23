# Zemax analyses: a 3 mm plate turned 20 degrees about x, water in front and air behind

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it); this design is picked up
by `--pending`. Nothing is set by hand in OpticStudio, and the script needed no new step.

## The design

A Thorlabs AC254-100-A achromat under a 10 mm collimated beam of 550 nm light. Water fills the space from its back
face to a 3 mm N-BK7 window, 25.4 mm across, 43.5 mm behind it and turned 20 degrees about x. Air is behind the window.
The image plane is at z = 241.808 mm, 1 mm in front of RayCrafter's best focus.
Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.liquid_and_curved_image_designs`;
`export_zmx` writes the `.zmx`.

## What is tested ([raycrafter #525](https://github.com/raycrafter-optical-design/raycrafter/issues/525))

The export of a tilted plate with a different medium on each side. With water on one side the plate no longer only
shifts the beam: it turns it, as a prism does. A medium lost or put on the wrong side moves the chief ray by
millimetres. The numbers are compared by `from_raycrafter/plate_tilt_comparison.py`, as for `plate_tilt_30deg_about_x`.

## Expected (RayCrafter, pin 5f36829)

| | RayCrafter |
|---|---|
| Chief ray at the image, x, y | 0.000000, 11.013947 mm |
| RMS spot radius (20 rings) | 141.110 µm |
| RMS x width, y width | 119.795, 74.574 µm |
| Z4 (defocus) | -0.4672 waves |
| Z5 (astigmatism, sin 2A) | 0 (to 1e-12) waves |
| Z6 (astigmatism, cos 2A) | -2.7010 waves |

## Pass

The file opens without an error, Zemax shows water in front of the plate and air behind it, and the limits of
`plate_tilt_30deg_about_x` hold (`tolerances.PLATE_SPOT`, `PLATE_SHIFT`, `WAVES`): the chief ray within 1 µm in x and
in y, the RMS radius and both widths within 1 %, and Z4, Z5 and Z6 within 0.01 waves. The astigmatism is twenty times
that design's, so if only the Zernike terms miss, look first at how the two programs place the reference sphere.
