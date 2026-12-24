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
