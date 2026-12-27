# Zemax analyses: Thorlabs LSM54-1050 (black box, forward direction)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs one
command (`evaluation_tools/from_zemax/RUN_ZEMAX.md`, "The LSM54-1050").

## The design

Thorlabs' forward black-box file of the LSM54-1050 ([product page](https://www.thorlabs.com/item/LSM54-1050)),
`LSM54-1050-Zemax-ZAR---Forward-Black-Box.zar`, unchanged. It is not in git: it goes in `vendor/`. The
file (`STN012327-S02.zmx`) is laid out as the LSM54-850's: a 6 mm entrance pupil on a flat stop (the scan mirror's
place), 13.1 mm to the end of the thread, 4.7 mm of thread, the box (48.3 mm), then 63.788 mm of air to the image. Fields are
0, 10.25 and 14.5 degrees, wavelengths 0.95, 1.05 and 1.15 um (primary 1.05), with a Gaussian beam (`GFAC 1 1`).

**Which side is which.** Parallel light goes in at the threaded end and comes to a focus beyond the
wide end. The forward file (stop, thread, box, image), the vendor's reverse file (object 63.85 mm from the box,
then the box, mounting plane and thread) and the drawing (the cone of light, 64 mm long, is at the wide end)
all say so.

## What it is for

As for the LSM54-850: a surrogate fitted to rays through the box must give what Zemax gives through
the box itself (evaluation #33). The analyses are the same as that lens's, at this lens's wavelength: the MTF goes
to 105 cycles/mm, about its cutoff, and the pixels of the Huygens PSF are 1.2 um.

## How far it is sampled

To 24 degrees, a beam radius of 6 mm, and 17 wavelengths from 0.75 to 1.20 um.

- **Field.** The aim is to have the lens's own fall-off inside the range. The file stops at 14.5
  degrees, the corner of a +-10.25 degree scan. The LSM54-850 has the same pupil and scan range, the same lengths
  in its file, and a housing that differs by less than 1 mm. In Zemax's rays through it, all of a 6 mm beam gets through to
  17 degrees, 90 % at 18.5, 73 % at 19.5 and 57 % at 20.5. Its rim cuts nearly as a hole of 14.4 mm radius 37 mm behind
  the stop would, and such a hole passes none at 25. So 24 degrees should hold nearly all of the fall-off. The LSM54-850's own 21 degrees holds half of it.
- **Beam.** The file's 3 mm radius and 3 mm more, as for the other boxes: the wings of a Gaussian beam, and a beam that
  walks between two scan mirrors.
- **Wavelength.** From 0.75 um, as the other LSM lenses, to just past the file's 1.15. It includes the
  file's three and the seven always sampled. One is added at 1.00 and one at 1.10 um, where the steps would be wide.

## Expected, written before the run

| | Expected | Why |
|---|---|---|
| Surfaces | as above; image 129.888 mm behind the stop | the vendor's file |
| Focal length at 1.05 um | 53.9 mm (within 0.15) | the image is 13.639 mm in radius, the LSM54-850's 13.643 at 53.907 mm |
| Chief ray at 14.5 degrees | 13.61 mm (within 0.02) | the same comparison |
| Working f-number | 8.98 (within 0.03) | focal length over 6 mm |
| Own 6 mm beam, to 14.5 degrees | all passes | the vendor's stated range |
| Own beam starts to be cut | 17.5 degrees (within 1) | the LSM54-850's rays |
| Own beam at 20 to 21 degrees | 45 to 75 % passes | the same, a degree either way |

### What the run of 2026-12-27 gave

All five steps worked, with no failed step. The drop-off is worked out from the fit, evenly over a 6 mm beam at 1.05 um; Zemax's own
grid at 20 degrees (786 of 1253 rays, 62.7 %) and the fit there (62.7 %) agree.

| | Expected | Zemax | |
|---|---|---|---|
| Image behind the stop | 129.888 mm | 129.8884 mm | met |
| Focal length at 1.05 um | 53.9 mm (within 0.15) | 53.9868 mm | met |
| Chief ray at 14.5 degrees | 13.61 mm (within 0.02) | 13.6316 mm | **missed**, by 0.0016 mm |
| Working f-number | 8.98 (within 0.03) | 8.9925 | met |
| Own 6 mm beam, to 14.5 degrees | all passes | all passes | met |
| Own beam starts to be cut | 17.5 degrees (within 1) | 17.0 degrees; 97 % passes at 17.5 | met |
| Own beam at 20 to 21 degrees | 45 to 75 % passes | 63 % at 20, 46 % at 21 | met |
| Own beam in the last degree | under 90 % passes | 15 % at 23, 4 % at 24 | met |

**The chief ray.** The prediction came from the image sizes in the two vendor files, each of which is at that file's own
wavelength and includes the blur. The focal length is 0.15 % longer at 1.05 um than the LSM54-850's at 0.85 um, and the
chief ray 0.10 % higher. Nothing is wrong with the lens.

**It is the LSM54-850.** On the rays both runs have (0 and 14.5 degrees, the ten wavelengths in both), Zemax's directions through the two boxes are
equal to the last digit, and the positions too once the image plane is moved: 0.12375 mm nearer the lens in this file. So
Thorlabs' two files have the same optics, focused for another wavelength. Whether the lenses sold differ in more than
their coating, the files do not say.

**A correction.** The shares given above for the LSM54-850 (90 % at 18.5 degrees, 73 % at 19.5, 57 % at 20.5) are a little high: the samples'
angles were taken as evenly spread in the tangent, but they are evenly spread in the angle. From its fit they are 86, 71 and 54 %. The
range chosen would have been the same.

## What counts as a pass

1. **The session:** all five steps say `worked`, and `run.json` has no failed step.
2. **The range:** less than 90 % of the 6 mm beam passes in the last degree sampled. If more does, the
   fall-off is not inside: sample further. If a row above is outside its range, that is a finding to explain, not a failure.
3. **The fit:** `fit_blackbox.py` ends with `FIT PASS`: 0.1 um at the image and 0.01 waves in the path (evaluation #33), over
   the whole range, at wavelengths left out, on the file's own fields and on `wide_fields`. If it fails only near
   the edge, the rays beyond a smaller field are left out and it is fitted again; that needs no Zemax.
4. **RayCrafter:** every scored row matches at the tolerances the other boxes have. None is changed for this lens.

`wide_fields` are at 17 degrees, before the fall-off, and 20 degrees, well into it. `sample_blackbox.py` traces them.

## The housing may cut the light sooner than the file

The drawing gives a clear aperture of 35.4 mm across at the wide end: a ring just behind the last lens. The box's own
aperture there is 43 mm. In the LSM54-850's file, whose housing is of the same family, rays of the 6 mm beam leave as
far as 19.0 mm from the axis, and from about 16 degrees some are outside 17.7 mm. If this lens is alike, the real part
starts to cut the beam about a degree before the file does. The surrogate is of the file.
