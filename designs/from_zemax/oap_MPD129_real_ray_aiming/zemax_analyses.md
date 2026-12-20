# Zemax analyses: Thorlabs MPD129-G01 with real ray aiming (a probe)

What Zemax is asked for and why. Settings: `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md`). A probe, not a
lens: no `design.json`, no page (as `coordbrk_tilt_order`).

## The file

`MPD129-G01_real_ray_aiming.zmx` is Thorlabs' file (`../thorlabs_oap_MPD129-G01/`) with **one line
changed**: `RAIM 0 0 1 1 0 0 0 0 0 1` (aiming off) became `RAIM 0 2 1 1 0 0 0 0 0 1` (real; the form
Zemax itself wrote for `US08964096-2`'s `own_fields_ray_aiming_real/system.zmx`). Same UTF-16 bytes
otherwise. Hand-edited, never saved by Zemax, so it is in `designs/from_zemax/` as read by Zemax as
authored. Like the original it has one field; the run sets 0 and 1 deg (`own_fields.set_fields`).

## What is tested ([raycrafter #463](https://github.com/raycrafter-optical-design/raycrafter/issues/463), #406)

Zemax's real ray aiming aims each chief ray at the centre of the stop surface. Here the stop is the
decentred parabola (surface 2), whose local origin is the parent's vertex, 50.8 mm off the mirror
(`SCBD` y -50.8; the `CLAP` of radius 12.7 is moved to y +50.8 by `OBDC`). Which point does Zemax aim at?

## What is read (no new step; `own_fields` already writes it)

`Zemax_reference_output/own_fields/`, per field:
- `system.json`: `ray_aiming` must read `Real` (proof the file was read as edited).
- `surfaces.csv`, surface 2 (the stop): `chief_X`, `chief_Y` (the chief ray's local position there;
  aiming off gave 0 and 50.8 at 0 deg, 0 and 50.3642 at 1 deg), `rays` (rays traced without error,
  of 469; fewer than 469 means Zemax reported errors), `vignetted`, `y_min_mm`, `y_max_mm`.
  Surface 4 (image): `chief_X`, `chief_Y`.
- `rays_at_image.csv`: `ErrorCode` (non-zero: a ray aiming or trace error; the first row of a field
  is the chief ray) and `vignetteCode` of every ray: rays stopped = rows with `vignetteCode` != 0.
- `fields.csv`: `chief_y_mm` at the image, `rms_spot_centroid_mm`, `rms_spot_chief_mm`;
  `field_+1_deg/spot.txt` has the 1 deg RMS radius (aiming off: 144.804 um).
- `run.json` warnings and `run.log`: any aiming message.

## RayCrafter today (pin of the checkout, 2026-12-20)

Imports the file with the note "The file has Zemax's ray aiming on (real), which makes no difference
here: the stop is at the front, so the beams have the file's pupil as it is." Beams pivot **on the
mirror**, at the aperture centre (chief ray at the mirror y 0 at 0 and 1 deg; with aiming off it
pivots 25.4 mm beyond the mirror: -0.434 mm at 1 deg). 1 deg: chief at the image y = 0.886717 mm,
RMS radius about the centroid 140.257 um (12 rings; aiming-off file 139.143 um, chief 0.879308 mm,
equal to Zemax's operands for that file). 0 deg RMS 1e-14 um in both.

## Outcomes

| Zemax gives | Means | RayCrafter would then |
|---|---|---|
| A. no `ErrorCode`, `rays` 469, `vignetted` 0; stop `chief_Y` = 50.8 at both fields; image chief_y 0.8867 mm, RMS 140.26 um (to ~1 um) | Zemax aims at the aperture's centre, not the surface origin: RayCrafter's note is right | **Pass**: nothing changes; close #463 |
| B. no error, but stop `chief_Y` near 0 (the parent's vertex), most or all rays `vignetteCode` != 0 | Zemax aims at the surface origin; the beams miss the mirror | note "real ray aiming on a decentred stop aims at the surface origin; the beams miss the mirror", or refuse the file |
| C. `ErrorCode` != 0 on the chief ray (or `rays` far below 469) | Zemax cannot aim | refuse, with the reason, as for other untraceable files |
| D. as A but a beam wider than 11.43 mm radius (stop `x_max_mm` near 12.7) or another spot | real aiming sets the marginal ray to the stop's semi-diameter (the `CLAP`), not the ENPD | import must size the beam by the stop; record and report |
| E. chief at the aperture centre but 1 deg RMS or chief_y differ from A by more than 1 um | a different pivot or sampling | investigate before closing |

## Result (Zemax run of 2026-12-20)

**Outcome B: Zemax aims at the stop surface's origin, the parent's vertex, off the mirror.** On the
axis, the chief ray crosses surface 1 at y = -50.8 mm, and 406 of 469 rays are stopped at the
mirror (no `ErrorCode`). At 1 deg the chief ray reaches the image at -25.4 mm (0.88 mm with
aiming off), with an RMS spot of 133.6 um (`spot.txt`). RayCrafter does not copy this (Rob): the
beams pivot on the mirror, and the import says what Zemax does (raycrafter 22e4a0e, #463 closed).
