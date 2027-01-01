# Zemax analyses: Pacific Optica Avocado objective (two black boxes)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs one
command (`evaluation_tools/from_zemax/RUN_ZEMAX.md`, "The Avocado").

## The design

Pacific Optica's archive, `Avocado_20261231_BB_confidential.zar`, unchanged, with the STEP file of its
outside. They are not public downloads and not in git: both go in `vendor/`. The archive's SHA-256 is
`e7c954be08b8a0d8bc358259c1d74709347f4f2f86cb35f821c74eb96bff9d37`.

| Surface | What | Length behind it, mm |
|---|---|---|
| 1 | flat, in front of the objective | 0 |
| 2 | black box: the lenses in front of the stop | 23.977 |
| 3 | the stop, 17.062 in semi-diameter | 0 |
| 4 | black box: the lenses behind the stop | 75.867 |
| 5 | end of the objective; the working distance | 9.686 (air) |
| 6 | N-BK7 coverslip | 0.17 |
| 7 | SEAWATER, standing for tissue | 0.300 |
| 8 | image, in SEAWATER | |

The beam is whatever fills the stop (Float By Stop Size), with real ray aiming. Fields: 0, 1.73, 2.45,
3.2 and 4 degrees. Two configurations, named "920nm" and "1050nm", differ in which wavelengths count
(0.91 to 0.93, or 1.04 to 1.06 um) and in the depth in tissue (0.3004 or 0.3013 mm). The primary
wavelength is 0.92 um in both.

Pacific Optica states NA 0.6, a 10 mm working distance, and a two-photon spot of 4.4 um (axial) by 0.65 um
(lateral), full width at half maximum. The file agrees on the distance: 9.686 mm of air, the coverslip
and the tissue are 10.16 mm together. The spot's wavelength and how full the beam was are not stated, so
it is a check by eye of RayCrafter's two-photon spot, not a row with a verdict.

## The one change to the file

SEAWATER becomes RayCrafter's water, as for the Cousa (`../Cousa/zemax_analyses.md`), by script
(`replaced_glass`). The model glass is within 6.5e-7 of that water at 0.91 to 0.93 um, but 2e-4 off at
1.04 to 1.06 um: nothing at those wavelengths is compared behind the coverslip in this run.

## What it is for

**One surrogate for the whole objective** (`boxes_as_one`). The Cousa has one box with its stop in
front; here the stop is between two. For the sampling only, in memory, the stop is moved to surface 1
and ray aiming switched off; the script checks that the lens still sends the same rays to the same
places. The stop inside has no aperture in the file, so it then limits nothing. Where each ray crosses it
is recorded, so that its edge can be applied exactly afterwards.

**The reference run** (`own_fields`) is of the maker's file with its stop where it is, at 0.92 um, and
with the numbers and rays of both configurations.

## How far it is sampled

| | | Why |
|---|---|---|
| Beam radius | the file's own (about 10 mm) and 3 mm more | overfilled, or off centre |
| Angle | 14 degrees | wide on purpose, so that it need not be sampled again |
| Wavelengths | 0.40 to 0.78 and 0.80 to 1.30 um | two-photon light, and fluorescence going back, as the Cousa |
| Rays | 4 times the usual number | the wider angle |

The objective's range is the Cousa's, 0.80 to 1.30 um (Rob, 2027-01-01). If the boxes refuse the shortest, the script starts at the
shortest they take, and says so. Rays that the lens stops before 14 degrees are a result, not a fault.

## Expected, written before the run

Worked out from the ray heights saved in the maker's file, which hold for its widest field only.

| | Expected | Why |
|---|---|---|
| Effective focal length in air | 16.8 mm (within 0.3) | the image is 1.173 mm off the axis at 4 degrees |
| NA | 0.60 (within 0.02) | the slope of the outermost ray between surfaces 5 and 6; the maker says 0.6 |
| Beam diameter at surface 1 | 20.2 mm (within 0.8) | 2 x focal length x NA |
| Length of the two boxes | 99.844 mm (within 0.001) | the file's own two lengths |
| RMS wavefront on axis, 0.92 um | under 0.07 waves | a diffraction-limited design; not known for this file |

## What counts as a pass

1. **The session:** all five steps say `worked`, and `run.json` has no failed step.
2. **The fit:** `fit_blackbox.py` ends with `FIT PASS`, 0.1 um at the image and 0.01 waves in the path
   (evaluation #33). If it fails only near the edge, the rays beyond a smaller angle are left out and it
   is fitted again; that needs no Zemax.
3. **The fit against the reference run**, with the stop's edge applied: ray heights within 1e-4 mm,
   directions within 1e-6, RMS wavefront within 0.01 waves.

A row above that is outside its range is a finding to explain, not a failure.

## Found (run of 2027-01-01)

All five steps worked. Zemax refused 0.40 um, so the samples start at 0.405 um. The expectations held:
focal length 16.860 mm, beam 20.0 mm, boxes 99.844 mm. The fit passed (order 11; worst ray of the reference run
2.2e-7 mm). The boxes stop light at the stop's edge by themselves, so no edge had to be added.
The comparison with RayCrafter is on the page.

## Left out, and why

- **1.05 um in its own focus:** the file's primary wavelength is 0.92 um in both configurations, so Zemax
  gives the second one's numbers at 0.92 um. The surrogate itself is checked at 1.04 to 1.06 um
  against rays traced with the samples. The whole system at 1.05 um would be a second design.
- **The correction collar:** the Cousa has one, for 0 to 1 mm of glass. If the Avocado has one, it is
  assumed to be the same (Rob, 2027-01-01); this file holds one setting, for 0.17 mm of glass.
- **Transmission** is only probed: Zemax may not model the loss in a black box.
