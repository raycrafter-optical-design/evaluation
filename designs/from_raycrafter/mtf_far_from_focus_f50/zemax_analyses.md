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
