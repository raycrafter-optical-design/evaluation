# Zemax analyses: Hubble Space Telescope, original (as flown) primary

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which
writes `Zemax_reference_output/`. Rebuilt by
`python -m evaluation_tools.from_raycrafter.hubble_designs`.

## The design

RayCrafter's Hubble instrument (`add_instrument("hubble", mirror="original")`), traced unfolded: the secondary's baffle, a disc 792 mm across with no vanes (33 % of the aperture); the primary, 2400 mm across (the stop), radius 11041.70 mm, conic -1.0132360, 4906.888 mm behind the baffle; the secondary, 281 mm across, convex, radius -1358.065 mm, conic -1.496, 4906.888 mm in front of the primary. Collimated beams 2400 mm across at 0 and 0.05 degrees, at 550 nm. The image is at the wavefront's best focus, 1521.519 mm behind the primary (the nominal 1500 mm is the instruments').

Source: J. L. Allen et al., *The Hubble Space Telescope Optical Systems Failure Report* (NASA, November 1990), Appendix E, Tables E-1 and E-2; secondary diameter and obstruction from M. D. Lallo, Opt. Eng. 51, 011011 (2012), Table 1.

## What is tested ([raycrafter #422](https://github.com/raycrafter-optical-design/raycrafter/issues/422))

The primary as flown (conic -1.013236, Table E-2), with the spherical aberration the Allen report puts at 0.4 wave RMS at 632.8 nm (0.253 um at best focus). The standard set is run, with the Diffraction Encircled Energy.

## Expected (RayCrafter, at the version that built this design)

| Number | RayCrafter |
|---|---|
| Effective focal length | 57611.9221 mm |
| Working f-number | 24.0050 |
| Image from the secondary | 6428.4071 mm |
| Image from the primary | 1521.519 mm behind the primary |
| RMS spot, on the axis | 152.782 um |
| RMS spot, 0.05 degrees | 141.151 um |
| Strehl ratio, on the axis | 0.1055 |
| RMS wavefront, on the axis | 0.4448 waves |
| Encircled energy within 0.1 arcsec | 0.128 |
| Encircled energy within 0.5 arcsec | 0.679 |
| Chief ray at the image, 0.05 degrees | 50.43097 mm |
| Seidel S_I, sum of all surfaces | -0.033905 |

## What counts as a pass

- Effective focal length within 0.01 %, and the working f-number within 0.01 %.
- The image where RayCrafter puts it: Zemax's best focus of the RMS wavefront (the through-focus minimum) within 0.5 mm; the best focus of the spot is shallower, and nearer the paraxial focus.
- The central obstruction: Zemax's spot and PSF lose the same share of the light (the obstruction's surface in the export is a circular obscuration).
- The RMS wavefront on the axis within 3 % of RayCrafter's.
- The Strehl ratio on the axis within 0.02 of RayCrafter's.
- Diffraction encircled energy at the two radii within 0.02.
- Seidel S_I sum within 2 % (of its value without the mirrors' difference: for the corrected primary it is near zero, so within 0.01 waves' worth).
- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual tolerances of the comparison pages.

## Settings asked for in the investigate round ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265))

Zemax's Huygens MTF is asked for on a 512 x 512 pupil and a 512 x 512 image of 6.5 um pixels (a 3.3 mm window, 4.7 times the largest spot's diameter; Nyquist 77 cycles/mm, above the design's `mtf_max_per_mm`). (`mtf_max_per_mm` 76; [evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265).) The FFT MTF stays as it was, so the two can be compared: Zemax's frequency axis is short by 0.435 % on axis.

Prediction (evaluation #265): each field's Huygens MTF is within about 0.003 of RayCrafter's MTF at 385 rays across the pupil (the Newtonian's axis with its vanes included; at 129 rays the coma fields can be up to about 0.005 further off). If a Huygens MTF is more than 0.005 from RayCrafter on axis, the causes found do not account for that design: reopen it.

**Run 2026-12-24 17:52 (no failed step).** Zemax's Huygens MTF is 0.0074 from RayCrafter on axis and 0.0069 at 0.05 degrees
(its FFT MTF: 0.0078 and 0.0087; the two Zemax MTFs differ by 0.0109). Predicted: within about 0.003 (385 rays; a little more at 129).
On axis it is above 0.005, so the causes found in [evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265) do not account for this design; open. The Huygens cutoff, 75.39 cycles/mm,
is 0.12 % above RayCrafter's 75.30; the FFT MTF's, 74.77, is 0.7 % below.

**Since (2026-12-25).** Against the MTF worked out from Zemax's own rays, Zemax's Huygens MTF is up to 0.0088 off on axis and 0.0076 at
0.05 degrees, and RayCrafter within 0.001. The gap is Zemax's ([evaluation #265](https://github.com/raycrafter-optical-design/evaluation/issues/265), its independent review).
