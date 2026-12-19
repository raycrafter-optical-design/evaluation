# Zemax analyses: Hubble Space Telescope, corrected primary

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which
writes `Zemax_reference_output/`. Rebuilt by
`python -m evaluation_tools.from_raycrafter.hubble_designs`.

## The design

RayCrafter's Hubble instrument (`add_instrument("hubble", mirror="corrected")`), traced unfolded: the secondary's baffle, a disc 792 mm across with no vanes (33 % of the aperture); the primary, 2400 mm across (the stop), radius 11041.70 mm, conic -1.0022985, 4906.888 mm behind the baffle; the secondary, 281 mm across, convex, radius -1358.065 mm, conic -1.496, 4906.888 mm in front of the primary. Collimated beams 2400 mm across at 0 and 0.05 degrees, at 550 nm. The image is at the wavefront's best focus, 1500.145 mm behind the primary (the nominal 1500 mm is the instruments').

Source: J. L. Allen et al., *The Hubble Space Telescope Optical Systems Failure Report* (NASA, November 1990), Appendix E, Tables E-1 and E-2; secondary diameter and obstruction from M. D. Lallo, Opt. Eng. 51, 011011 (2012), Table 1.

## What is tested ([raycrafter #422](https://github.com/raycrafter-optical-design/raycrafter/issues/422))

The same telescope with the primary's intended conic (-1.0022985, Table E-1): the report's observation that as-built parts with the design conic are ideal. The standard set is run, with the Diffraction Encircled Energy.

## Expected (RayCrafter, at the version that built this design)

| Number | RayCrafter |
|---|---|
| Effective focal length | 57611.9221 mm |
| Working f-number | 24.0050 |
| Image from the secondary | 6407.0326 mm |
| Image from the primary | 1500.145 mm behind the primary |
| RMS spot, on the axis | 0.946 um |
| RMS spot, 0.05 degrees | 30.849 um |
| Strehl ratio, on the axis | 0.9997 |
| RMS wavefront, on the axis | 0.0028 waves |
| Encircled energy within 0.1 arcsec | 0.893 |
| Encircled energy within 0.5 arcsec | 0.975 |
| Chief ray at the image, 0.05 degrees | 50.27752 mm |
| Seidel S_I, sum of all surfaces | -0.000210 |

## What counts as a pass

- Effective focal length within 0.01 %, and the working f-number within 0.01 %.
- The image where RayCrafter puts it: Zemax's best focus of the RMS wavefront (the through-focus minimum) within 0.5 mm; the best focus of the spot is shallower, and nearer the paraxial focus.
- The central obstruction: Zemax's spot and PSF lose the same share of the light (the obstruction's surface in the export is a circular obscuration).
- The RMS wavefront on the axis within 3 % (a hundredth of a wave or less: within 0.005 waves).
- The Strehl ratio on the axis within 0.01 of RayCrafter's (above 0.95).
- Diffraction encircled energy at the two radii within 0.02.
- Seidel S_I sum within 2 % (of its value without the mirrors' difference: for the corrected primary it is near zero, so within 0.01 waves' worth).
- The standard set (spot, wavefront, Strehl, MTF, encircled energy) within the usual tolerances of the comparison pages.
