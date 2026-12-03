# Zemax analyses: Periscope

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Two Thorlabs AC254-100-A with a 4 mm beam at 555 nm, 0 and 2 degrees, and two round 50 mm mirrors forming a periscope.

## What is tested ([raycrafter #159](https://github.com/raycrafter-optical-design/raycrafter/issues/159))

RayCrafter's ZMX export of a folded design (coordinate breaks, mirror and outline): Zemax must trace it to the same rays.

## FFT PSF and its Strehl ratio ([evaluation #84](https://github.com/raycrafter-optical-design/evaluation/issues/84))

Zemax's FFT PSF (built from the wavefront map, 256 x 256 pupil and image) is now also saved at each
beam, `field_*/fft_psf.txt`, beside the Huygens PSF, with its Strehl ratio in the text.
The control: its exit pupil position is negative, and its Huygens PSF agrees with RayCrafter without any flip.
**Pass:** the run has `fft_psf.txt` (and `_grid.csv`) at every field, with a Strehl ratio. Nothing
is compared by pass or fail: the question is whether Zemax's FFT Strehl agrees with RayCrafter's (and
with the Strehl of Zemax's own wavefront map) where Zemax's Huygens PSF does not.
