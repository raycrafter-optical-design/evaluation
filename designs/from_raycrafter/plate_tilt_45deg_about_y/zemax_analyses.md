# Zemax analyses: a 2 mm plate turned 45 degrees about y, in converging light

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it); this design is picked up
by `--pending`. Nothing is set by hand in OpticStudio, and the script needed no new step.

## The design

A Thorlabs AC254-100-A achromat (f = 100.1 mm) focuses an 11 mm collimated beam of 550 nm light (f/9.1). A 2 mm
N-BK7 window, 25.4 mm across, is turned 45 degrees about y 43 mm behind the lens, where the cone is 6 mm
wide. The image plane is at z = 204.437 mm, 0.1 mm in front of RayCrafter's best focus (the
minimum RMS spot radius with the plate tilted), so that the plate's astigmatism makes the x and y widths differ
(at the best focus they are equal). Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.plate_tilt_designs`;
`export_zmx` writes the `.zmx`.

## What is tested ([raycrafter #425](https://github.com/raycrafter-optical-design/raycrafter/issues/425))

RayCrafter turns the plate about its centre and leaves the lens and the image plane on the axis (the hardware: a
tilting holder). Zemax carries its axis through a tilted plate's back vertex; RayCrafter's export writes
coordinate breaks that turn the plate, then a decentring break that brings the axis back onto the bench's.
So Zemax's image must be RayCrafter's, with nothing behind the plate moved. The numbers compared are those of the
on-axis field, by `from_raycrafter/plate_tilt_comparison.py`: the chief ray's landing point (x, y), the RMS spot
radius and the x and y widths (over Zemax's 20 hexapolar rings, the same rings in RayCrafter), and the Zernike
coefficients Z4, Z5 and Z6 (Zemax's Standard Zernike file; RayCrafter's are Optiland's fit to the system
RayCrafter builds, since RayCrafter has no Zernikes of its own).

## Expected (RayCrafter, pin bcb57e9)

| | RayCrafter |
|---|---|
| Chief ray at the image, x, y | 0.670078, 0.000000 mm |
| RMS spot radius | 11.4651 µm |
| RMS x width, y width | 10.3911, 4.8449 µm |
| Z4 (defocus) | -0.0863 waves |
| Z5 (astigmatism, sin 2A) | 0 (to 1e-12) waves |
| Z6 (astigmatism, cos 2A) | -0.3029 waves |

Checks of those numbers against the third-order formulas (2 mm, n = 1.5185 at 550 nm): the plate's lateral shift
d = t sin i (1 - cos i / sqrt(n^2 - sin^2 i)) = 0.67008 mm, in x, against RayCrafter's 0.67008 mm;
the line foci of a plate in a converging beam are (L / n)(1 - cos^2 i / cos^2 r) = 0.5381 mm apart along
the axis (L = t / cos r the path in the glass), where RayCrafter's rays give the same to 0.0002 mm, and the astigmatism
that gives, separation / (16 F^2 sqrt(6) lambda), is 0.3015 waves in Z5 and Z6 together, against RayCrafter's 0.3029.

## Pass

All of these within the limits the page uses (`tolerances.PLATE_SPOT`, `PLATE_SHIFT`, `WAVES`):

- the chief ray's landing point within 1 µm in x and in y (the plate's shift is 0.670 mm, so
  this is 0.15 % of it);
- the RMS radius and the x and y widths each within 1 %. Both tools trace Zemax's own pupil points, so they should
  agree far better (the ordinary rows pair the rays one by one);
- Z4, Z5 and Z6 each within 0.01 waves: about 3 % of the astigmatism here, and the limit of the other wave metrics
  (evaluation #33). Zemax fits 37 terms to a 256 x 256 grid, Optiland 37 to 15 rings, so a few thousandths are sampling.

**A sign slip is not a pass but is named:** if Zemax's landing point or its Zernike terms agree with RayCrafter's with
the sign turned over, the row says so (the sign of the shift depends on how Zemax turns about y, which this
tests for the first time).

## Huygens MTF ([evaluation #260](https://github.com/raycrafter-optical-design/evaluation/issues/260), [raycrafter #567](https://github.com/raycrafter-optical-design/raycrafter/issues/567))

Zemax's Huygens MTF is the reference for RayCrafter's (it follows the reference sphere, raycrafter
#558). It is asked for on a 512 x 512 pupil and a 1 mm image window (512 x 2 um): light
outside the window raises the curve by about 0.4 / (cutoff x window), here under 0.0025.

RayCrafter (pin 7d02fc04), tangential then sagittal at three frequencies (cycles/mm), and its cutoff:

| field | | | | cutoff |
|---|---|---|---|---|
| 0 | 20: 0.764, 0.405 | 50: 0.386, 0.091 | 100: 0.133, 0.013 | 200.7 |

**Pass:** RayCrafter within 0.01 of Zemax's Huygens MTF at every frequency of every field, and the
cutoff within 1 %.

**Result, Zemax's run of 2026-12-24: passed** (OpticStudio's own output, no failed step, no warning).

| field | largest MTF difference | cutoff, Zemax and RayCrafter |
|---|---|---|
| 0 | 0.0027 | 200.34, 200.47 (0.07 %) |
