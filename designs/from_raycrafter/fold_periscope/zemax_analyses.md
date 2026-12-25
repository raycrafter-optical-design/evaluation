# Zemax analyses: Periscope

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Two Thorlabs AC254-100-A with a 4 mm beam at 555 nm, 0 and 2 degrees, and two round 50 mm mirrors forming a periscope.

## What is tested ([raycrafter #159](https://github.com/raycrafter-optical-design/raycrafter/issues/159))

RayCrafter's ZMX export of a folded design (coordinate breaks, mirror and outline): Zemax must trace it to the same rays.

## FFT PSF and its Strehl ratio ([evaluation #84](https://github.com/raycrafter-optical-design/evaluation/issues/84))

Zemax's FFT PSF (built from the wavefront map, 256 x 256 pupil and image) is now also saved at each
beam, `field_*/fft_psf.txt`, beside the Huygens PSF, with its Strehl ratio in the text.
The control: its exit pupil position is negative, and its Huygens PSF agrees with RayCrafter without any flip.
**Pass:** the run has `fft_psf.txt` (and `_grid.csv`) at every field, with a Strehl ratio. Nothing
is compared by pass or fail: the question is whether Zemax's FFT Strehl agrees with RayCrafter's (and
with the Strehl of Zemax's own wavefront map) where Zemax's Huygens PSF does not.

## Huygens MTF ([evaluation #260](https://github.com/raycrafter-optical-design/evaluation/issues/260), [raycrafter #567](https://github.com/raycrafter-optical-design/raycrafter/issues/567))

Zemax's Huygens MTF is the reference for RayCrafter's (it follows the reference sphere, raycrafter
#558). It is asked for on a 512 x 512 pupil and a 2 mm image window (512 x 4 um): light
outside the window raises the curve by about 0.4 / (cutoff x window), here under 0.0025.

RayCrafter (pin 7d02fc04), tangential then sagittal at three frequencies (cycles/mm), and its cutoff:

| field | | | | cutoff |
|---|---|---|---|---|
| 0 | 8.5: 0.867, 0.867 | 21.3: 0.672, 0.672 | 42.5: 0.382, 0.382 | 84.7 |
| 2 | 8.7: 0.076, 0.394 | 21.7: 0.016, 0.049 | 43.3: 0.016, 0.022 | 80.9 |

**Pass:** RayCrafter within 0.01 of Zemax's Huygens MTF at every frequency of every field, and the
cutoff within 1 %.

**Result, Zemax's run of 2026-12-24: passed** (OpticStudio's own output, no failed step, no warning).

| field | largest MTF difference | cutoff, Zemax and RayCrafter |
|---|---|---|
| 0 | 0.0027 | 84.53, 84.57 (0.04 %) |
| 2 | 0.0063 | 80.98, 80.87 (0.13 %) |

## Physical Optics Propagation at 2 degrees ([raycrafter #581](https://github.com/raycrafter-optical-design/raycrafter/issues/581), [evaluation #266](https://github.com/raycrafter-optical-design/evaluation/issues/266))

Added to the run that exists: `uv run make_zemax_reference.py fold_periscope --only pop` (`Zemax_reference_output/pop/`). Run on
2026-12-25; the result is at the end. It is not scored.

**Question.** At 2 degrees the second doublet's rim, 182 mm from the image, cuts 29 % of the light. RayCrafter's MTF, and
Zemax's FFT and Huygens MTF, treat the pupil as cut sharply on the exit pupil, which leaves out the rim's own diffraction.
Only a propagation past the rim can show it. Does Zemax's POP?

**Settings.** Field 2 only. A Top Hat beam of 2.0 mm half-width (half Zemax's entrance pupil) from the entrance pupil, which
is the plane of surface 1's vertex (`entrance_pupil_position_mm` 0), so this is the start surface 1 the review asked for;
to the image. 2048 x 2048 points. POP always applies the surfaces' clear apertures. The start array is set to 6 pupil
diameters (24 mm: 341 points across the pupil), as Zemax's own choice (28 to 40 on the designs run
so far) would leave 51 to 73 points across it.
Expected at the image: a pixel near 2 um and a window near 4 mm (at least 1 mm is needed).

**Predictions** (the review's two models, built from Zemax's own rays):

| cycles/mm | 9.7 | 15.4 | 17.8 | 25.1 | 29.9 |
|---|---|---|---|---|---|
| T, the rim diffracts where it is | 0.137 | 0.066 | **0.016** | **0.038** | 0.033 |
| T, a sharp edge on the exit pupil | 0.124 | 0.084 | **0.042** | **0.016** | 0.014 |
| S, either model (within 0.003) | 0.340 | 0.120 | 0.084 | 0.053 | 0.046 |

A second model, written from scratch in the review of evaluation #317, gives every number within 0.001. Cutting the rim in
steps as coarse as POP's grid there (about 27 um) moves none by more than 0.0003, so these settings can tell the two rows apart.

**First, is the run usable?** All of: no failed step; the window at least 1 mm; the power in the image 0.71 (within 0.02) of
the beam's (pi x 2.0^2 mm^2), as the rim passes 0.711 of the light (1.00 means POP ignored the rim, and the run says
nothing); S within 0.01 of its row at all five frequencies.

**Then read T at 17.8 and 25.1 cycles/mm.** Both within 0.010 of the first row: the rim's diffraction is confirmed, and
raycrafter #581 stays a known problem with Zemax's evidence. Both within 0.010 of the second: the two-plane model is wrong,
RayCrafter's sharp edge is right, and #581 can be closed. Anything else decides nothing: ask again with 4096 points and
another array width before reading more into it.

On any machine, after the run (the MTF at each frequency, then the power, pixel and window):

```
uv run python -c "from evaluation_tools import pop_mtf as p; from pathlib import Path; f = Path('designs/from_raycrafter/fold_periscope/Zemax_reference_output/pop/field_2_irradiance.csv.gz'); print(*[(v, p.mtf_at(f, v)) for v in (9.7, 15.4, 17.8, 25.1, 29.9)], sep='\n'); g = p.grid_numbers(*p.read_irradiance(f)); print(g['power'] / 12.566371, g['pixel_um'], g['window_um'])"
```

**Result, Zemax's run of 2026-12-25: the rim diffracts where it is.** The run is usable: no failed step; window 1.22 x 1.24 mm
(smaller than the 4 mm expected, pixel 0.60 um); power 0.710 of the beam's; S within 0.005 of its row at all five.

| cycles/mm | 9.7 | 15.4 | 17.8 | 25.1 | 29.9 |
|---|---|---|---|---|---|
| T, Zemax's POP | 0.136 | 0.063 | **0.014** | **0.039** | 0.034 |
| S, Zemax's POP | 0.340 | 0.117 | 0.081 | 0.049 | 0.043 |

T is within 0.002 of the first row at 17.8 and 25.1 (0.028 and 0.023 from the second), so raycrafter #581 is confirmed and stays a
known problem. RayCrafter's MTF is up to 0.031 from POP's, Zemax's Huygens MTF 0.029, its FFT MTF 0.114
(`raycrafter_analysis/pop/pop_mtf.json`, on the page).
