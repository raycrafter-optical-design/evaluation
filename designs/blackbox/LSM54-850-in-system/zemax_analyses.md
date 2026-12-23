# Zemax analyses: Thorlabs LSM54-850 black box in a scan microscope

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

The forward black-box file of the LSM54-850 (design `LSM54-850`; its archive, in
`../LSM54-850/vendor/`, is not in git), with lenses behind it. The archive is not changed: the
script unpacks it, loads `STN012326-S02.zmx`, and inserts the surfaces listed under
`inserted_surfaces` behind the box's output plane (surface 4), reading every value back
(`zemax_inserted_surfaces.py`). The stop, fields (0, 10.25 and 14.5 degrees), wavelengths and
Gaussian beam are the vendor's.

| Surfaces | Part | Where |
|---|---|---|
| 5 to 10 | tube lens: two ACT508-500-B, back to back (f = 250 mm) | its front focus on the box's image (305.29 mm behind the output plane) |
| 11 to 13 | focusing lens: AC508-150-B, crown side to the beam | at the image of the stop (291.77 mm behind the tube lens) |
| 14 | the vendor's image surface, flat | 144.92 mm behind the focusing lens, where the RMS wavefront is smallest on axis |

The tube lens's prescription is from SMOD4.5's file (surfaces 10 to 15, the second flipped); the focusing lens's is
Thorlabs' AC508-150-B as RayCrafter's catalogue has it. Every
inserted surface has a 25.4 mm semi-diameter, fixed, with a floating aperture: the 2-inch parts'
rims. Spacings were worked out in Optiland at 0.85 um from the surrogate's paraxial data (the box's
exit pupil is 1107 mm in front of the stop).

## What it is for

Evaluation #34: a surrogate that matches when the box is alone can still fail among other parts.
Here the tube lens's rim clips the edge of the 14.5 degree beam (19 of RayCrafter's 127 rays), so
what vignettes depends on where the surrogate puts the rays leaving the box. The run is
`own_fields`, as for the box alone, with footprints at the stop and on the front of each lens.

## The focusing lens: AC508-150-B since 2026-12-23 (evaluation #225)

Until 2026-12-23 the focusing lens was SMOD4.5's AC508-075-B: an f/2.7 achromat at this 28 mm beam,
where Zemax gave 2 to 3 waves RMS and a Strehl ratio of 0.005 to 0.016. No diffraction number means
much there. Rob chose AC508-150-B instead, about f/5.4. That run (2026-12-05) is retired at every date
(`progress/retired.json`, by the hash of its `inserted_surfaces`), so the history has no step.

The lens's front stays where the old one's was. The image is at RayCrafter's best focus on axis by
RMS wavefront (`Bench.autofocus("wavefront")`), 144.92 mm behind its back vertex. The Airy radius is
about 6 um, so the Huygens PSF is sampled at 1 um (256 um across), and the MTF is
asked for to 200 cycles/mm (the cutoff is about 216).

## Expected (RayCrafter, pin 492ce4a9)

The bench of `blackbox/raycrafter_bench.py` with this lens and image plane, primary wavelength
(0.85 um):

| | 0 deg | 10.25 deg | 14.5 deg |
|---|---|---|---|
| RMS wavefront (`Bench.psf`, mean and tilt removed) | 0.131 waves | 0.377 waves | 0.541 waves |
| Strehl ratio | 0.50 | 0.24 | 0.07 |
| Chief ray at the image, y | 0 mm | -5.832 mm | -8.243 mm |
| Rays through the tube lens's rim (`summary`) | 127 of 127 | 127 of 127 | 108 of 127 |
| Light through (`Bench.psf`, `fraction_through`) | 1 | 1 | 0.942 |

## Pass

The run inserts every surface and reads it back without an error, and Zemax's RMS wavefront is about
0.13, 0.38 and 0.54 waves at the three fields (within about 0.05). If it is far from that, the run is
not of the system this file is meant to be. The rows themselves are scored as before.

## Result: Zemax's run of 2026-12-23 (OpticStudio 24.1.3; no failed step)

As expected. The run's one warning is the insertion of surfaces 5 to 13, which the settings ask for. Zemax
gives 0.131, 0.376 and 0.541 waves RMS (Zernike Standard, to centroid) at 0, 10.25 and 14.5 deg (expected 0.131, 0.377 and 0.541), and
Huygens Strehl ratios of 0.505, 0.238 and 0.067 (expected 0.50, 0.24 and 0.07). Its Wavefront Map's Strehl
ratios are lower (0.471, 0.140, 0.032). At 14.5 deg Zemax stops 46 of its 331 pupil points, the same 46 as
RayCrafter. The 2D layout was saved again with the new lens.

At the pin (492ce4a9) every one of RayCrafter's 15 scored rows matches
(`raycrafter_analysis/zemax_comparison.json`): rays at the image within 1.4e-10 mm, the RMS wavefront within
0.0022 waves, the Strehl ratio within 0.0039 (RayCrafter 0.501, 0.236, 0.066) and the MTF within 0.00498, just
inside the match limit of 0.005. With AC508-075-B the MTF row was Partial (evaluation #141). Seidel sums are
not scored: RayCrafter has none for a black box, and Zemax warns that the box may invalidate its table.
Optiland is not compared on a black box (evaluation #225, WP3f).
