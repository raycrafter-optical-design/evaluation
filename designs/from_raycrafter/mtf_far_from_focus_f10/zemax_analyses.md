# Zemax analyses: the diffraction MTF far from focus, f/10

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run. Its pair is `../mtf_far_from_focus_f50/`.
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
