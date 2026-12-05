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
| 11 to 13 | focusing lens: AC508-075-B, crown side to the beam | at the image of the stop (291.77 mm behind the tube lens) |
| 14 | the vendor's image surface, flat | 64.4 mm behind the focusing lens, where the RMS spot is smallest on axis |

The prescriptions are from SMOD4.5's file (surfaces 10 to 15 and 3 to 5, the second flipped). Every
inserted surface has a 25.4 mm semi-diameter, fixed, with a floating aperture: the 2-inch parts'
rims. Spacings were worked out in Optiland at 0.85 um from the surrogate's paraxial data (the box's
exit pupil is 1107 mm in front of the stop).

## What it is for

Evaluation #34: a surrogate that matches when the box is alone can still fail among other parts.
Here the tube lens's rim clips the edge of the 14.5 degree beam (about 13 % of its rays, in
Optiland), so what vignettes depends on where the surrogate puts the rays leaving the box. The run
is `own_fields`, as for the box alone, with footprints at the stop and on the front of each lens.
The image is blurred by the focusing lens's spherical aberration (about 63 um RMS), so the Huygens
PSF is sampled over 0.5 mm and the MTF to 100 cycles/mm.
