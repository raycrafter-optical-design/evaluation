# Zemax analyses: A periscope whose second mirror clips the beam

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-04 (Zemax run 5, no failed steps); **passed**, see "What counts as a pass". **Design added** for
[raycrafter #198](https://github.com/raycrafter-optical-design/raycrafter/issues/198).

## The design

Two Thorlabs AC254-100-A with a 4 mm beam at 555 nm, 0 and 2 degrees. Between them a periscope:
the round 50 mm mirror of `fold_periscope` (at z = 250 mm), then the elliptical mirror of
`fold_clipping_mirror` (20 mm, at z = 380 mm, 280 mm from the first lens as there), too small for
the 2 degree beam. RayCrafter gives the same Strehl ratio at 2 degrees as for
`fold_clipping_mirror` (0.2383) and lets 0.4748 of the light through, as there.

## What is tested ([raycrafter #198](https://github.com/raycrafter-optical-design/raycrafter/issues/198))

`fold_clipping_mirror` has one mirror. Zemax reports its exit pupil at +39 mm and its Huygens PSF
(Strehl 0.157) is the sum over the reference sphere of the opposite sign to the one its own
Wavefront Map (0.209) and FFT PSF (0.211) use, so that row is not comparable
([evaluation #84](https://github.com/raycrafter-optical-design/evaluation/issues/84)). Two
mirrors give a negative exit pupil position, where Zemax's Huygens PSF has the sign of its map
(`fold_periscope`: RayCrafter agrees to 0.003). RayCrafter's own sum over the reference sphere
gives 0.238 for the cut beam, 0.03 above Zemax's map and FFT PSF, which take the pupil index as
linear in the direction cosines (this beam departs from that by 0.0093, against 0.005). The run
asks which is right.

## What is run

The usual analyses of `fold_clipping_mirror`, as exported: Huygens PSF and FFT PSF at each field,
wavefront map, MTF, spot, ray fans and rays at the image.

## What counts as a pass

At 2 degrees (the clipped field):

- **Prediction (RayCrafter's sum is the Huygens answer):** Zemax's Huygens Strehl ratio is near
  0.238, within 0.02 (the Strehl ratio's Fail limit), and its exit pupil position is negative.
  Then RayCrafter's 0.238 stands, the 0.03 gap to the map and FFT PSF is theirs, and the row is
  scored (comparable). Zemax's wavefront map and FFT PSF should be near 0.21 (0.2094 and 0.2110
  with one mirror).
- **Otherwise:** a Huygens Strehl ratio near 0.21 (within 0.02 of Zemax's own map) means the
  Huygens sum of RayCrafter is 0.03 too high on a cut beam, and raycrafter #198 is open again.
- The unclipped field (0 degrees) and everything else compare as for `fold_periscope`: rays,
  RMS spot and fans to numerical noise, MTF and RMS wavefront of the clipped field Partial as for
  `fold_clipping_mirror` unless Zemax's FFT MTF is the cause.

### Result (2026-12-04)

At 2 degrees Zemax's Huygens Strehl ratio is 0.240 with its exit pupil position at -39.06 mm;
RayCrafter's is 0.2381 on Zemax's grid (difference 0.0019): the prediction holds, the row is
scored and is a Match. Zemax's wavefront map (0.2094) and FFT PSF (0.2110) are the same as with
one mirror (`fold_clipping_mirror`), so the 0.03 between them and RayCrafter's value is the
difference between the Huygens integral and the linear-index model, as predicted; raycrafter #198
is not reopened. Rays, RMS spot and fans agree to 1e-13 mm; the MTF (0.015) and the RMS wavefront
against Zemax's map (0.0011 waves) of the clipped field are Partial, as for `fold_clipping_mirror`.
The 3D layout pictures (`save_zemax_layouts.py`) have not been saved.

## Left out

Chromatic analyses (one wavelength) and coatings (none).

## Huygens MTF ([evaluation #260](https://github.com/raycrafter-optical-design/evaluation/issues/260), [raycrafter #567](https://github.com/raycrafter-optical-design/raycrafter/issues/567))

Zemax's Huygens MTF is the reference for RayCrafter's (it follows the reference sphere, raycrafter
#558). It is asked for on a 512 x 512 pupil and a 2 mm image window (512 x 4 um): light
outside the window raises the curve by about 0.4 / (cutoff x window), here under 0.0025.

RayCrafter (pin 7d02fc04), tangential then sagittal at three frequencies (cycles/mm), and its cutoff:

| field | | | | cutoff |
|---|---|---|---|---|
| 0 | 8.5: 0.867, 0.867 | 21.3: 0.672, 0.672 | 42.5: 0.382, 0.382 | 84.7 |
| 2 | 8.5: 0.335, 0.573 | 21.3: 0.042, 0.123 | 42.6: 0.000, 0.016 | 80 |

**Pass:** RayCrafter within 0.01 of Zemax's Huygens MTF at every frequency of every field, and the
cutoff within 1 %.

**Result, Zemax's run of 2026-12-24: passed** (OpticStudio's own output, no failed step, no warning).

| field | largest MTF difference | cutoff, Zemax and RayCrafter |
|---|---|---|
| 0 | 0.0028 | 84.53, 84.57 (0.05 %) |
| 2 | 0.0049 | 80.10, 79.89 (0.26 %) |
