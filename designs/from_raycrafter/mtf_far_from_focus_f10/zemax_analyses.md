# Zemax analyses: the diffraction MTF far from focus, f/10

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-23 (see "Result" at the end). Its pair is `../mtf_far_from_focus_f50/`.
`python -m evaluation_tools.from_raycrafter.defocus_mtf_designs` rebuilds both projects.

## The design

An ideal lens, f = 100 mm (Zemax's Paraxial surface), the stop, under a collimated 10 mm beam on the
axis at 587.6 nm (f/10); the image plane 107 mm behind the lens, 7 mm beyond the focus: about 15
waves of defocus, a blur about 0.7 mm across. The stop is on the lens, so Zemax's exit pupil is
there, 107 mm from the image plane.

## What is tested ([raycrafter #558](https://github.com/raycrafter-optical-design/raycrafter/issues/558))

RayCrafter scales its diffraction MTF's frequency axis by the rays' direction cosines, which span
h/f = 0.05; for a pupil whose reference sphere is centred on the image plane it should be h/R =
5/107 = 0.0467, so RayCrafter's axis would be stretched by 1.07. Zemax's Huygens MTF (from the
Huygens PSF on the image plane, no assumption about the pupil) is the physics; its FFT MTF is
asked for too, to see which axis Zemax itself uses there. The pupil is sampled finely for the 15
waves (FFT 1024 x 1024, Huygens 256 x 256); the Huygens MTF's image window is 4.1 mm (256 x 16
um), so its frequency step is 0.24 cycles/mm.

## Expected

RayCrafter (pin, the same on dev b33f3158) gives its MTF at 1.70, 3.40 and 5.10 cycles/mm (101
frequencies to its cutoff, 170 cycles/mm): **0.0893, 0.0146, 0.0008** (tangential and sagittal
equal). A model of the pupil (the exact defocus phase, laid over itself) reproduces those numbers
to 0.0016 with the h/f axis; with the h/R axis it gives what Zemax's Huygens MTF should show if the
issue is right:

| cycles/mm | 0.50 | 1.00 | 1.25 | 1.50 | 1.70 | 2.00 | 2.50 | 3.00 | 3.40 | 5.10 |
|---|---|---|---|---|---|---|---|---|---|---|
| h/f (RayCrafter now) | 0.872 | 0.559 | 0.379 | 0.208 | 0.091 | 0.041 | 0.129 | 0.087 | 0.016 | 0.002 |
| h/R (the issue) | 0.854 | 0.509 | 0.317 | 0.144 | 0.032 | 0.082 | 0.125 | 0.050 | 0.022 | 0.026 |

The first minimum is at 1.89 cycles/mm on the h/f axis and 1.77 on the h/R axis; the cutoff, 170
against 159 cycles/mm.

**Pass** (after `compare_zemax`; `raycrafter_analysis/zemax_comparison.json`, the field's `mtf`,
`huygens` for the Huygens MTF; Zemax's curve, in steps of 0.244 cycles/mm, read at the table's
frequencies by linear interpolation): **the issue is right** if Zemax's Huygens MTF is within 0.01 of
the h/R row at every frequency of the table (RayCrafter then differs from it by 0.058 at 1.70 cycles/mm: the MTF row fails, as it should until
#558 is fixed); **RayCrafter is right** if Zemax's Huygens MTF is within 0.01 of the h/f row at every frequency (RayCrafter's
own points within 0.02). Zemax's FFT MTF says which axis Zemax's own fast method uses; if it follows h/f
while the Huygens MTF follows h/R, the FFT MTF shares RayCrafter's approximation there.

## Result: Zemax's run of 2026-12-23 (OpticStudio 24.1.3; no failed step, no warning)

**Neither row** of the table: Zemax's Huygens MTF (in steps of 0.02 cycles/mm, not 0.24) is
0.038 from the h/f row (at 2.5 cycles/mm) and 0.054 from the h/R row, read at the table's
frequencies: 0.869, 0.548, 0.366, 0.198, 0.086, 0.033, 0.101, 0.049, 0.012, 0.015. Its first
minimum is at 1.91 cycles/mm (h/f), its second at 3.31 (the FFT MTF's is at 3.49; h/R would give
3.26), and its minima are shallow. Zemax's FFT MTF follows h/f, within 0.0022 of that row. So
this design does not settle raycrafter #558; the f/50 pair does.

The comparison (`compare_zemax`) scores the MTF rows against Zemax's FFT MTF, so they match
(0.0006); against the Huygens MTF RayCrafter's three points are 0.014 away. Every other row
matches. Strehl ratio: Zemax's Huygens PSF 0.000, RayCrafter 0.00024 (exact, for 13.9 waves of
defocus: 3.5e-05).

## Huygens MTF ([evaluation #260](https://github.com/raycrafter-optical-design/evaluation/issues/260), [raycrafter #567](https://github.com/raycrafter-optical-design/raycrafter/issues/567))

Zemax's Huygens MTF is the reference for RayCrafter's (it follows the reference sphere, raycrafter
#558). It is asked for on a 512 x 512 pupil and a 4.1 mm image window (512 x 8 um): light
outside the window raises the curve by about 0.4 / (cutoff x window), here under 0.0025.

RayCrafter (pin 7d02fc04), tangential then sagittal at three frequencies (cycles/mm), and its cutoff:

| field | | | | cutoff |
|---|---|---|---|---|
| 0 | 1.7: 0.084, 0.084 | 3.4: 0.013, 0.013 | 5.1: 0.001, 0.001 | 158.9 |

**Pass:** RayCrafter within 0.01 of Zemax's Huygens MTF at every frequency of every field, and the
cutoff within 1 %.

**Result, Zemax's run of 2026-12-24: not passed** (OpticStudio's own output, no failed step, no warning).

| field | largest MTF difference | cutoff, Zemax and RayCrafter |
|---|---|---|
| 0 | 0.0144 | not reached: Zemax's curve stops at 6 cycles/mm |

Zemax's curve is 0.017 from the exact one (up to 6 cycles/mm), against 0.054 with the coarser grid of
2026-12-23; RayCrafter's points are within 0.003 of it. So the difference left is Zemax's sampling.

## Settings asked for in the investigate round ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256))

Zemax's Geometric MTF is asked for ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256), [evaluation #253](https://github.com/raycrafter-optical-design/evaluation/issues/253)): 20 cycles/mm, a 1024 x 1024 pupil, multiplied by the diffraction
limit; Zemax should step every 0.2 cycles/mm, and its rays there are a uniform disk. The setting names (`SampleSize`,
`MultiplyByDiffractionLimit`) are those the 100mm_TL_biconvex run used.

Prediction (exact, 2 J1(x)/x times the f/10 diffraction limit): 0.9746 at 0.2, 0.502 at 1.0, **0.025 at 1.8**, 0.0906 at 2.0,
**0.0018 at 3.2** cycles/mm (3.2 is on the second null, 3.190); RayCrafter is within 0.001 of that. If Zemax gives about
0.05 or more at 1.8 or 3.2, or reads low at 0.2, its Geometric MTF fills nulls in general and the "zemax" cause is confirmed
for #256 and #253; if within 0.005 everywhere, the fill is specific to those spots.

**Run 2026-12-24 17:54 (no failed step).** Zemax's Geometric MTF (1024 x 1024 pupil, step 0.2 cycles/mm), exact value in brackets: 0.9687 at 0.2 (0.9746), 0.5016 at 1.0 (0.502), **0.0254 at 1.8** (0.025), 0.0880 at 2.0 (0.0906), **0.0207 at 3.2** (0.0018).
Zemax is within 0.003 of the exact curve at most frequencies but off by up to 0.019 (at 3.2, and 0.018 at 1.6, the other way) and reads 0.006 low at 0.2: neither "0.05 or more" (a fill in general) nor "within 0.005 everywhere"
(the fill specific to those spots) from [evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256): it fills the nulls, to 0.019. RayCrafter's row, new, is Partial at 0.0191 (0 degrees; it had no Zemax Geometric MTF to meet before); worked out at Zemax's frequencies since [evaluation #253](https://github.com/raycrafter-optical-design/evaluation/issues/253), 0.0198 at 3.2 cycles/mm, where RayCrafter is within 0.001 of the exact curve.
