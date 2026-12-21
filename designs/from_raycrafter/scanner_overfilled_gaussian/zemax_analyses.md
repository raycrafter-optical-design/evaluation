# Zemax analyses: Gaussian beam overfilling a scanner

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

A 4 mm (1/e^2 diameter) Gaussian beam at 550 nm, its source plane 40 mm in front of a round scanner
of diameter 4 mm (a 45 degree fold turning the light to +y; the width its face shows the beam is 4 mm,
so RayCrafter's "Fill" is 100 % and the face cuts the beam at 13.5 % of its peak intensity). The scanner
scans -5, 0 and +5 degrees (optical, pivot on the face). A 4f relay of two ideal (paraxial) lenses,
f = 50 mm and 60 mm across, follows; the image is 250 mm behind the scanner, where the beams leave
collimated. Built by `python -m evaluation_tools.from_raycrafter.scanner_fill_designs`.

## What is tested ([raycrafter #375](https://github.com/raycrafter-optical-design/raycrafter/issues/375))

For a Gaussian beam on a scanner the typed width is the laser's 1/e^2 diameter and the scanner's
face does the cutting: RayCrafter launches rays out to the face, or to 1.5 beam radii (1 % of the
peak intensity) if that is nearer. The export writes the pupil to match: `ENPD 6` (1.5 x 4 mm) and
`GFAC 2.25 1` (G = 1/1.5^2, so the 1/e^2 width stays 4 mm), and the mirror as an elliptical
aperture (`ELAP 2.0 2.83`). Does Zemax stop the rays the face cuts, and trace the others as
RayCrafter does, in every configuration?

- `as_exported`: Zemax's standard set in the saved configuration (rest).
- `as_exported_configurations` (`also_each_configuration`): each configuration in turn.

## Expected (RayCrafter)

10 hexapolar rings of the 3 mm pupil (331 rays, rings 0.3 mm apart). The face is a 2.0 mm circle at
rest, so rings 1 to 6 (r up to 1.8 mm) get through and rings 7 to 10 (2.1 mm and more) are stopped: 127
rays through. Scanning by -5 and +5 degrees changes the face's width in one direction only (the
tilt's plane), to 2.085 and 1.911 mm in radius, the other staying 2.0 mm. Ring 7 (2.1 mm) is still
outside, by 0.015 mm at its nearest, so 127 rays get through in all three configurations
(RayCrafter's own count, `scanners.face_window`).

| Configuration | Scan (deg) | Chief ray x, y at the image (mm) |
|---|---|---|
| 1 | -5 | 0, -4.3744 |
| 2 | 0 | 0, 0 |
| 3 | +5 | 0, +4.3744 |

(Zemax's image frame may flip the sign of y, as for the other fold designs; the signs are compared as
they are.)

**Pass:** no `as_exported:` warning; Zemax's read of the file has ENPD 6 and a Gaussian
apodization of factor 2.25; 127 of the 331 rays through in every configuration; the chief rays
within 1e-4 mm of RayCrafter's and the rays that get through one by one likewise. A different count
(for example 331, if the aperture on the mirror were ignored) is the failure this design is for.
