# Zemax analyses: Rectangular aperture and glass block in a wide beam

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. **Run on 2026-12-24** (no failed step, no warning); **passed**: 366 and 381 of 469
rays stopped, the same rays as RayCrafter; Zemax's FFT MTF on the axis within 0.0090 of the exact lines and
RayCrafter's within 0.0019 of Zemax's at every field. The f-number differs by definition, as below.

`python -m evaluation_tools.from_raycrafter.rectangular_opening_designs` rebuilds the project.

## The design

A collimated 30 mm beam at 587.6 nm, at 0 and 8 degrees (in y), defined at the aperture. Along the
axis: a rectangular aperture 20 mm wide (x) and 12 mm high (y) at z = 20 mm; an N-BK7 block 14 mm
wide, 25 mm high and 25 mm thick, its front at z = 60 mm; an ideal lens, f = 100 mm, 50 mm across,
at z = 100 mm; the image at its focus, z = 200 mm. No element is the stop.

## What is tested ([raycrafter #23](https://github.com/raycrafter-optical-design/raycrafter/issues/23))

RayCrafter's rectangular apertures and windows, which the export writes as Zemax's rectangular
aperture `SQAP` (half-widths in x and y): `10 6` on the aperture, `7 12.5` on both faces of the
block. On the axis the aperture cuts the beam in y alone and the block in x alone, so 14 x 12 mm
gets through only if both are there and each is the right way round. At 8 degrees the block's top
edge cuts the light in y too.

## Expected

| | 0 degrees | 8 degrees |
|---|---|---|
| Rays through, of Zemax's 469 (12 rings) | 103 | 88 |
| Share of a uniformly filled beam | 0.2377 | 0.210 |
| Chief ray at the image, y (mm) | 0 | 14.0541 |

The share on the axis is exact: 14 x 12 mm over the area of a 30 mm circle. RayCrafter traces the
share at 8 degrees with about a million rays.

The diffraction MTF on the axis is that of a rectangular pupil, a straight line down to 12 mm / (wavelength
x f) = 204.2 cycles/mm tangentially and 14 mm / (wavelength x f) = 238.3 cycles/mm sagittally:

| cycles/mm | 50 | 100 | 150 | 200 |
|---|---|---|---|---|
| tangential, exact | 0.755 | 0.510 | 0.266 | 0.021 |
| tangential, RayCrafter | 0.753 | 0.507 | 0.260 | 0.013 |
| sagittal, exact | 0.790 | 0.580 | 0.370 | 0.161 |
| sagittal, RayCrafter | 0.787 | 0.576 | 0.364 | 0.152 |

**Pass:** no `as_exported:` warning; the same rays stopped as RayCrafter at both fields, ray by ray;
the rays at the image within 1e-4 mm of RayCrafter's; Zemax's FFT MTF within 0.01 of the exact lines
on the axis, and RayCrafter's within the MTF row's tolerance of Zemax's.

**A row that will fail, by definition:** the f-number. Zemax's Image Space F/# is the focal length over
the entrance pupil as set, 100 / 30 = 3.33, whatever the rectangles cut. RayCrafter's is over the
circle with the area of the light that gets through: 100 / 14.47 = 6.91 (exactly, 100 / 14.63 =
6.84, which RayCrafter gives since raycrafter 20accdff). The focal length itself, 100 mm, must match.
