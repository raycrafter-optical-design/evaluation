# Zemax analyses: the diffraction MTF far from focus, f/50

The pair of `../mtf_far_from_focus_f10/` (raycrafter #558), read, run and judged as described there:
the same lens and image plane under a 2 mm beam (f/50). The defocus is about 0.6 waves, so the MTF keeps
its structure out to the cutoff and RayCrafter's 101 frequencies (0.34 cycles/mm apart) sample the
whole curve; the f/10 design has only three points below 6 cycles/mm. Pupil sampling: FFT 256 x 256,
Huygens 128 x 128; the Huygens MTF's image window is 2.0 mm (256 x 8 um), a step of 0.49 cycles/mm.

## Expected

RayCrafter (pin, the same on dev b33f3158) and the model of the f/10 design (within 0.0005 of
RayCrafter on the h/f axis):

| cycles/mm | 2.04 | 4.08 | 6.13 | 8.17 | 10.21 | 12.25 | 14.30 | 16.34 | 18.38 |
|---|---|---|---|---|---|---|---|---|---|
| h/f (RayCrafter now) | 0.854 | 0.640 | 0.435 | 0.275 | 0.168 | 0.102 | 0.066 | 0.049 | 0.044 |
| h/R (the issue) | 0.840 | 0.609 | 0.396 | 0.240 | 0.140 | 0.083 | 0.055 | 0.045 | 0.044 |

The largest difference is 0.038 at 6.47 cycles/mm; the cutoff is 34.0 cycles/mm on the h/f axis and
31.8 on the h/R axis (Zemax's curves go to 34).

**Pass:** as for the pair: Zemax's Huygens MTF within 0.01 of one row, at every frequency of the table.

## Result: Zemax's run of 2026-12-23 (OpticStudio 24.1.3; no failed step, no warning)

**The issue is right** by the rule above: Zemax's Huygens MTF is within 0.0098 of the h/R row at
every frequency of the table (0.849, 0.619, 0.406, 0.249, 0.148, 0.090, 0.061, 0.050, 0.050), and
0.029 from the h/f row. It ends at 31.7 cycles/mm, h/R's cutoff (31.8), not h/f's (34.0). Zemax's
FFT MTF follows h/f (within 0.003; cutoff 33.8), so it shares RayCrafter's approximation.

The comparison (`compare_zemax`) scores the MTF rows against Zemax's FFT MTF, so they match
(0.0022); against the Huygens MTF RayCrafter is 0.029 away. The Strehl ratio row is Partial
(0.0103): Zemax's Huygens PSF gives 0.329, its Wavefront Map 0.3218, RayCrafter 0.3187, and the
exact value for this pure defocus (W020 = 0.557 waves, sinc squared) is 0.3167 ([evaluation #243](https://github.com/raycrafter-optical-design/evaluation/issues/243)).

## Huygens MTF ([evaluation #260](https://github.com/raycrafter-optical-design/evaluation/issues/260), [raycrafter #567](https://github.com/raycrafter-optical-design/raycrafter/issues/567))

Zemax's Huygens MTF is the reference for RayCrafter's (it follows the reference sphere, raycrafter
#558). It is asked for on a 512 x 512 pupil and a 5.1 mm image window (512 x 10 um): light
outside the window raises the curve by about 0.4 / (cutoff x window), here under 0.0025.

RayCrafter (pin 7d02fc04), tangential then sagittal at three frequencies (cycles/mm), and its cutoff:

| field | | | | cutoff |
|---|---|---|---|---|
| 0 | 3.4: 0.687, 0.687 | 8.5: 0.220, 0.220 | 17: 0.044, 0.044 | 31.8 |

**Pass:** RayCrafter within 0.01 of Zemax's Huygens MTF at every frequency of every field, and the
cutoff within 1 %.

**Result, Zemax's run of 2026-12-24 (01:30): passed** (OpticStudio's own output, no failed step, no warning). This Auto run is the
reference (`Zemax_reference_output/`): it was set aside for the test below and restored on 2026-12-24 by the operator's decision.

| field | largest MTF difference | cutoff, Zemax and RayCrafter |
|---|---|---|
| 0 | 0.0026 | 31.75, 31.78 (0.07 %) |

## Test run: Zemax's Huygens integral forced to planar ([evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288))

A diagnostic test, not the reference: it is kept as #288 evidence in `superseded/2026-12-24_huygens_integral_test/Zemax_reference_output/`, and the settings are back to
the Auto run above (no `huygens_integral`). The test had `sampling.huygens_integral` set to `ForcePlanar` (set through Zemax,
read back, status checked). Zemax's Huygens Strehl
under Auto is 0.3294 (the exact value for this pure defocus is 0.3167, [evaluation #243](https://github.com/raycrafter-optical-design/evaluation/issues/243)).

Prediction: **0.2732** with the planar integral. If it stays at 0.3294, Auto already is planar here and the planar
integral does not explain #243.

**Test run 2026-12-24 19:18 (no failed step, no warning; `system.json` reads the integral back as Planar).** Zemax's on-axis Huygens
Strehl ratio is **0.273**: the **0.2732** predicted for the planar integral (0.3294 under Auto).
So Zemax's Auto was not planar here but spherical ([evaluation #288](https://github.com/raycrafter-optical-design/evaluation/issues/288)). The Huygens MTF moved with it: its cutoff is now
34.0 cycles/mm (it was 31.7, the h/R value, under Auto), as the FFT MTF's (33.8), against RayCrafter's 31.8, and it is 0.0219 from RayCrafter's
(it was 0.0026). Zemax's FFT and Huygens MTFs are then 0.039 apart (at 8.2 cycles/mm: 0.272 and 0.233); scored against this test, the MTF rows
would read unsure and the cutoff would Fail (6.464 %), and RayCrafter's Strehl ratio, 0.3187, would be 0.0457 from 0.273. None of this is scored:
the test forces an integral Zemax does *not* use under Auto here, so the page compares RayCrafter with the Auto run (MTF and cutoff Match,
Strehl ratio Partial 0.0103). Auto's 0.329, 0.012 above the exact 0.3167 (#243), is therefore not from a planar integral.
