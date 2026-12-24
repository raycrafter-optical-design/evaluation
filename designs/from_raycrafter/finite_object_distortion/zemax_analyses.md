# Zemax analyses: Distortion of a finite object

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Two Thorlabs achromats imaging a finite object 95 mm away (object-space NA 0.05, 555 nm), object heights 0 to 5 mm.

## What is tested ([raycrafter #69](https://github.com/raycrafter-optical-design/raycrafter/issues/69))

The distortion of a finite object, where RayCrafter and Optiland's default (f-tan) disagree by almost a factor of two. Chief-ray heights, the distortion curve and the grid.

## Settings asked for in the investigate round ([evaluation #263](https://github.com/raycrafter-optical-design/evaluation/issues/263))

Zemax's Huygens MTF is asked for ([evaluation #263](https://github.com/raycrafter-optical-design/evaluation/issues/263)), on a 512 x 512 pupil and a 1024 x 1024 image of 1.0 um pixels (a 1.02 mm
window, so a frequency step of about 1 cycles/mm, fine enough to resolve the nulls; Nyquist 500 cycles/mm).

Prediction: if the Huygens nulls sit at RayCrafter's frequencies (within about 0.05 cycles/mm), the offset near the nulls is
Zemax's FFT MTF.

**Not yet run with these settings.**
