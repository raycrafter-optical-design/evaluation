# Zemax analyses: a paraboloid with an r^4 term as the image surface

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it); this design is picked up
by `--pending`. Nothing is set by hand in OpticStudio, and the script needed no new step.

## The design

A Thorlabs AC254-100-A achromat in air under a 10 mm collimated beam of 587.6 nm light at 0, 5 and 10 degrees. The image
surface's vertex is 97 mm behind the lens. It has R = -40 mm, a conic constant of -1 and an r^4 term of -2e-6 per mm^3
(r^2 term 0): sag = -r^2 / 80 - 2e-6 r^4.
Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.liquid_and_curved_image_designs`;
`export_zmx` writes the `.zmx`.

## What is tested ([raycrafter #195](https://github.com/raycrafter-optical-design/raycrafter/issues/195))

The export of a conic and aspheric image surface, written as an `EVENASPH`. RayCrafter's comparison of the prescription
reads the image's radius only, so the conic and the r^4 term are shown by where the chief rays land.

## Expected (RayCrafter, pin 5f36829)

| Field | Chief ray height, y | Sag there, z | RMS spot radius (20 rings) |
|---|---|---|---|
| 0 degrees | 0.000000 mm | 0.000000 mm | 4.7081 µm |
| 5 degrees | 8.656909 mm | -0.948008 mm | 13.3425 µm |
| 10 degrees | 16.946449 mm | -3.754724 mm | 50.1003 µm |

At 10 degrees a term that did not reach the file shows as y = 16.973174 mm (no r^4 term), 16.918085 mm (no conic) or
17.599664 mm (a flat image).

## Pass

The file opens without an error, the chief ray's height is within 1e-5 mm, and the RMS spot radius is within 0.5 %, for
each field.

## Settings asked for in the investigate round ([evaluation #264](https://github.com/raycrafter-optical-design/evaluation/issues/264))

Zemax's Huygens MTF is asked for ([evaluation #264](https://github.com/raycrafter-optical-design/evaluation/issues/264), [raycrafter #570](https://github.com/raycrafter-optical-design/raycrafter/issues/570)), on a 512 x 512 pupil and a
512 x 512 image of 2.5 um pixels: a 1.28 mm window (9 times the 10 degree spot's diameter, frequency step 0.78 cycles/mm,
Nyquist 200 cycles/mm). `mtf_max_per_mm` is 180 (0 left Zemax its own default, which was also 180).

Prediction: with raycrafter #570 pinned, RayCrafter is within about 0.006 of Zemax's Huygens MTF at 0, 5 and 10 degrees;
as it is now (pin 1e2e4e03) about 0.02 off in the tangential at 10 degrees and 0.003 at 5. If Zemax's Huygens MTF agrees
with RayCrafter as it is now, the tangent-plane finding is wrong for this design: reopen it.

**Run 2026-12-24 17:25 (no failed step).** Zemax's Huygens MTF against RayCrafter at the pin (84d04087): 0.002 at 0 degrees, as predicted
(within about 0.006). At 5 and 10 degrees it is 0.363 and 0.362 from RayCrafter (tangential), and 0.363 and 0.393 from Zemax's own FFT MTF:
Zemax's two MTFs disagree, so the row reads unsure. The prediction failed: Zemax's Huygens MTF agrees neither with RayCrafter as it is now
nor as it was (0.02 off the FFT MTF at 10 degrees), so neither "tangent-plane finding right" nor "wrong" follows ([evaluation #264](https://github.com/raycrafter-optical-design/evaluation/issues/264), open). RayCrafter's MTF is
0.0011 and 0.0058 (5 degrees) and 0.010 and 0.0146 (10 degrees) from Zemax's FFT MTF.

## Geometric MTF on the curved image ([raycrafter #570](https://github.com/raycrafter-optical-design/raycrafter/issues/570), [evaluation #264](https://github.com/raycrafter-optical-design/evaluation/issues/264))

Zemax's Geometric MTF is asked for (`sampling.geometric_mtf`: to 180 cycles/mm, a 1024 x 1024 pupil of rays, multiplied
by the diffraction limit), at 0, 5 and 10 degrees. No curved design had one. The image's tilt at the 10 degree chief
ray is about 25 degrees (slope -0.463, cosine 0.908), so a Geometric MTF measured along the surface rather than across
the axis would have its tangential frequencies scaled by about 9 %.

Question: does Zemax count the rays' positions on the plane across the axis (RayCrafter's spot positions are those),
or on the surface's tangent plane? There is no prediction number: the tangential curve at 10 degrees, compared with
RayCrafter's, tells (a 9 % shift in frequency, not a difference in depth). It needs no new step.

**Run 2026-12-24 19:16 (no failed step).** Zemax's Geometric MTF (to 180 cycles/mm, multiplied by the diffraction limit) is saved at 0, 5 and 10 degrees.
RayCrafter's is 0.0015 from it on the axis, and 0.0146 (tangential) and 0.0058 (sagittal) at 5 degrees; at 10 degrees 0.0841 and 0.0386 (to 48.6 cycles/mm,
where RayCrafter's curve stops). **Zemax counts the rays' positions across the axis (the image surface's local x, y), not along its tangent plane:** the geometric MTF of
Zemax's own rays at 10 degrees (`rays_at_image.csv`, Y and Z in the surface's frame) on the plane across the axis follows Zemax's tangential curve (0.006 rms, 0.026 at worst, where the curve is near a null), and on the
tangent plane follows RayCrafter's (0.004 at worst) and is 0.084 from Zemax's. RayCrafter's tangential curve at 10 degrees is Zemax's at 0.908 times the frequency
(the surface's tilt there is 25 degrees, cosine 0.9076; Zemax(f) = RayCrafter(0.908 f), 0.0265 at worst, against 0.084 unscaled). The sagittal is not scaled, and its 0.0386 is at the first null (Zemax 0.057 where RayCrafter and the same rays give 0.095 at 10 cycles/mm).
So the handover had it the other way round: RayCrafter's geometric MTF is on the tangent plane (as its diffraction MTF is since raycrafter #570),
Zemax's Geometric MTF is not, although its FFT MTF is (raycrafter #570; its Huygens MTF off axis, 0.363 away from its FFT MTF, is still unexplained: evaluation #264). The row Fails (0.084); the check is the one-off
reconstruction described here, not a stored comparison.

## Test: the paraboloid replaced by its tangent plane ([evaluation #264](https://github.com/raycrafter-optical-design/evaluation/issues/264))

**A test, not a reference.** It is added to the run that exists, in a folder of its own
(`Zemax_reference_output/tangent_plane_image/`), and changes nothing else: the reference stays the run of 2026-12-24
19:16, and nothing in the new folder is scored. Not picked up by `--pending` (it would set the reference aside); run it
by name, in `evaluation_tools/from_zemax`:

```
uv run make_zemax_reference.py conic_image_paraboloid_r4 --only tangent_plane_image --list
uv run make_zemax_reference.py conic_image_paraboloid_r4 --only tangent_plane_image
```

**Question.** Zemax's off-axis Huygens MTF here is 0.363 / 0.393 from its own FFT MTF at 5 / 10 degrees, where the chief
ray meets the paraboloid 7.6 / 15 degrees off its normal. Is that about the image being tilted to the chief ray, or about it
being curved?

**What is done** (`zemax_tangent_plane.py`; settings `tangent_plane_image`). For each of fields 2 and 3 (5 and 10 degrees),
from the file afresh, through Zemax: the gap in front of the image (97 mm) is shortened by the sag at P, a coordinate break
is put in front of the image and the image made a flat Standard surface. Zemax's status is read after each of the three
changes and must be Okay, with the chief ray and four rays at half the pupil traced to the image.

| Field | P: y (decentre) | P: sag (gap change) | Slope dz/dy | Tilt about x | Normal (y, z) | Chief ray to normal |
|---|---|---|---|---|---|---|
| 5 deg | 8.656909 mm | -0.948008 mm | -0.221613 | -12.4955 deg | 0.216363, 0.976313 | 7.56 deg |
| 10 deg | 16.946449 mm | -3.754724 mm | -0.462595 | -24.8250 deg | 0.419849, 0.907594 | 14.95 deg |

P is Zemax's own chief ray on the paraboloid (`as_exported/fields.csv`; RayCrafter's lands within 1e-13 mm). The tilt is
negative in Zemax's convention: a tilt of +45 degrees about x turns the local z axis to (0, -0.707, 0.707) (`fold_one_up`'s
`surfaces.csv`). Then Zemax's FFT MTF, Huygens MTF (512 x 512 pupil and image, 2.5 um) and Huygens PSF of that field are
taken there, with the settings of the reference run. Also, as a control, the same three on the paraboloid at 0 degrees.

**Predictions** (written before the run).

- The step: the image's global matrix puts its vertex at P and its axis along the normal above; the chief ray meets the
  plane at its vertex (within 1e-6 mm), 7.56 / 14.95 degrees off its normal (`tangent_plane.json`).
- The control: the same numbers as `as_exported/field_+0_deg/` (same file, same settings).
- Zemax's FFT MTF on the plane: that on the paraboloid at the same field, within about 0.002. The chief ray, the reference
  sphere and the surface's tilt at P are the same, and over the spot (13 to 50 um) plane and paraboloid differ by under
  0.1 um. So RayCrafter (its MTF on the tangent plane since raycrafter #570) is again 0.0011 / 0.0058 (5 degrees) and
  0.010 / 0.0146 (10 degrees, tangential / sagittal) from it.
- Zemax's Huygens MTF on the plane, at 10 cycles/mm (Zemax's FFT MTF on the paraboloid; RayCrafter):

  | Field | If it is the tilt | If it is the curvature |
  |---|---|---|
  | 5 deg | T about 0.643, S about 0.820 (as on the paraboloid): 0.36 from the FFT MTF | T about 0.856, S about 0.731 (RayCrafter 0.856, 0.734) |
  | 10 deg | about 0.39 from the FFT MTF at worst, as on the paraboloid | within about 0.02 of the FFT MTF (T 0.079, S 0.067) |

- Zemax's Huygens PSF on the plane: as on the paraboloid, so at 5 degrees its transform again follows the FFT MTF.

**Pass rule.** The step passes if `tangent_plane_image_run.log` names no failed step and `tangent_plane.json` holds the
numbers above. Then, worst |Huygens MTF - FFT MTF| on the plane (either direction, to 180 cycles/mm):

- over 0.1 at 5 and 10 degrees: the anomaly is Zemax's Huygens MTF on an image tilted to the chief ray, curved or not.
- under 0.02 at both: it is how Zemax's Huygens MTF handles a curved image.
- anything else, or an FFT MTF on the plane more than 0.01 from that on the paraboloid: unsure.

The rule on `main` stands either way: on a curved image met off its normal, the MTF rows score against Zemax's FFT MTF.

**Run 2026-12-25 11:00 (no failed step): it is the curvature, not the tilt.** The step did what was asked: the plane's
vertex, axis and chief ray are as predicted (7.56 / 14.96 degrees off the normal), Zemax's status gave no message after any
change, and the control at 0 degrees repeats the reference run digit for digit. Zemax's FFT MTF on the plane is that on the
paraboloid (to 1e-5).

| Field | Worst Huygens - FFT, on the paraboloid (T / S) | on its tangent plane (T / S) | Huygens MTF at 10 cycles/mm, paraboloid (T / S) | on the plane | FFT MTF on both |
|---|---|---|---|---|---|
| 5 deg | 0.363 / 0.233 | 0.0025 / 0.0089 | 0.643 / 0.820 | 0.858 / 0.737 | 0.856 / 0.731 |
| 10 deg | 0.395 / 0.299 | 0.0073 / 0.0199 | 0.084 / 0.199 | 0.083 / 0.058 | 0.080 / 0.070 |

Both fields are under 0.02, so by the pass rule the anomaly is how Zemax's Huygens MTF handles a curved image met off its
normal. The margin at 10 degrees is thin (0.0199 sagittal, near the first null), but it was 0.299 there and the
tilt predicted about 0.39. It is not left over from the anomaly: RayCrafter's MTF, laid out as a Huygens MTF is, is
within 0.007 of Zemax's Huygens MTF on the plane, so Zemax's FFT MTF is the one apart. A spherical image was not run, so
this is shown for this surface (conic, with a fourth-order term) only. On the plane Zemax's Huygens MTF is 0.0023 / 0.0031 (5 degrees) and 0.0063 / 0.0043 (10 degrees) from
RayCrafter's; Zemax's FFT MTF is 0.0011 / 0.0058 and 0.010 / 0.0146 from it. What Zemax's Huygens MTF does on the curved surface is not known.
