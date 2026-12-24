# Zemax analyses: evaluation plane with the stop behind it

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run 8 (2026-12-05).

## The design

A new design (round 11), made in RayCrafter as `evaluation_plane_stop_behind.raycrafter`, with real
Thorlabs lenses in the layout of the unit test's paraxial `objective_like` system:

| z (mm) | Element |
|---|---|
| 50 | AC254-200-A (f = 200 mm), a 0.55 um beam |
| 250.32 | **the evaluation plane**, at RayCrafter's nearest focus |
| 300 | a 3 mm iris, **the stop** (Zemax: `FloatByStopSize`, semi-diameter 1.5 mm) |
| 400 | AC254-080-A (f = 80 mm), then the image |

Fields 0 and 0.25 degrees, with the fields filling the stop. The light that leaves the plane
spreads to the iris, so the iris, not the first lens, sets the pupil. A design cut off at the plane
would take the first lens rim as its stop; RayCrafter aims by the whole design instead.

**Why this one:** `evaluation_plane` with `truncated: false`. Zemax cannot delete the surfaces
behind the plane (the stop would go with them), so only the whole system is run, with a dummy
surface at z = 250.32 mm (after surface 3, 193.82 mm behind it) and the analyses taken there.

## What is run

`as_exported` (the file exactly as exported, at its own fields) and
`as_exported_evaluation_plane_whole_design`: the chief ray and 331 rays traced to the dummy surface,
and its Wavefront Map, FFT MTF and FFT PSF (the analyses with a `Surface` setting). The spot comes
from the rays. Zemax's field curvature, distortion, Spot Diagram, fans and Huygens PSF have no
`Surface` setting, so they are not given at the plane here.

## Look at first

Whether the wavefront and FFT PSF at a surface in front of the stop are meaningful to Zemax (where
it centres its reference sphere at a surface that is not the image is not documented; 4f_scan_system
checks it). If its RMS wavefront at the plane is far from RayCrafter's, check the Wavefront Map's
reference first. Run 8: Zemax's map at the plane leaves out the defocus to the paraxial focus
(on axis 0.0044 waves, while its own rays there give 0.0295 and RayCrafter 0.0294), so the
wavefront, Strehl and MTF rows at the plane are not scored (see 4f_scan_system). The stop behind the plane shows most in the MTF: aimed as a cut-off design would
be (the 8 mm beam), the cone at the plane is two thirds as wide as the stopped one, and so is its MTF cutoff.

## Tolerances

As for the image-plane checks (`evaluation_tools/pages/tolerances.py`).

## Huygens MTF ([evaluation #260](https://github.com/raycrafter-optical-design/evaluation/issues/260), [raycrafter #567](https://github.com/raycrafter-optical-design/raycrafter/issues/567))

Zemax's Huygens MTF is the reference for RayCrafter's (it follows the reference sphere, raycrafter
#558). It is asked for on a 512 x 512 pupil and a 2 mm image window (512 x 4 um): light
outside the window raises the curve by about 0.4 / (cutoff x window), here under 0.0025.

RayCrafter (pin 7d02fc04), tangential then sagittal at three frequencies (cycles/mm), and its cutoff:

| field | | | | cutoff |
|---|---|---|---|---|
| 0 | 9.9: 0.750, 0.750 | 24.7: 0.258, 0.258 | 49.5: 0.055, 0.055 | 98.9 |
| 0.25 | 9.9: 0.753, 0.783 | 24.8: 0.439, 0.393 | 49.7: 0.240, 0.171 | 99.7 |

**Pass:** RayCrafter within 0.01 of Zemax's Huygens MTF at every frequency of every field, and the
cutoff within 1 %.

**Result, Zemax's run of 2026-12-24: passed** (OpticStudio's own output, no failed step, no warning).

| field | largest MTF difference | cutoff, Zemax and RayCrafter |
|---|---|---|
| 0 | 0.0019 | 98.91, 98.77 (0.14 %) |
| 0.25 | 0.0067 | 98.89, 99.55 (0.66 %) |

## Physical Optics Propagation, to say which reference sphere is right ([evaluation #275](https://github.com/raycrafter-optical-design/evaluation/issues/275), [evaluation #160](https://github.com/raycrafter-optical-design/evaluation/issues/160))

Not part of the reference run: `pop` is added to the run that exists, with `--only pop evaluation_plane_stop_behind`
(`Zemax_reference_output/pop/`). Zemax puts this exit pupil 204.8 mm beyond the image, where its Huygens MTF may use
a reversed reference sphere ([evaluation #84](https://github.com/raycrafter-optical-design/evaluation/issues/84)); POP carries the wave itself and uses neither shortcut.

Why the settings differ from the first POP runs (SMOD4.5, fold_SMOD45, asphere_ACL2520U, which could not referee: 36
pixels across the pupil, and an image pixel too coarse for the cutoff): 2048 points, and the start array set by hand to
14 entrance-pupil diameters (OpticStudio's own is 28) after it has worked out its own, so about 146 pixels across the
pupil. Near the focus POP's grid is the far field of the start array, so the narrower array makes the image pixel
coarser (about twice OpticStudio's own); its Nyquist frequency must stay above the 99 cycles/mm cutoff. The image grid is
written whole (about 24 MB a field): averaging blocks of pixels would lower the MTF. Fields 1 and 2 (0 and
0.25 degrees). The surface range is OpticStudio's: the entrance pupil to the image. `pop_run.json` records the array
widths (OpticStudio's and the one set), and `python -m evaluation_tools.pop_comparison` says whether the result can
referee (pixels across the pupil, the image pixel against the cutoff, the MTF past it).

Prediction: POP's MTF at 0.25 degrees tangential within about 0.003 of RayCrafter with equal-amplitude rays and the
reversed reference sphere (0.0027 from Zemax's Huygens MTF). If POP cannot referee again, nothing changes: the guard of
#278 is extended to an exit pupil beyond the image only if POP confirms.

**Run 2026-12-24 (OpticStudio 24.1.3, no failed step; `pop/pop_run.json`: 2048 points, 14 pupil diameters (169.7 mm), OpticStudio's own 486.3 mm).** Fields 0 and 0.25 degrees, the image grid written whole (two `.csv.gz`, about 20 MB each; committed like the earlier POP grids).
`python -m evaluation_tools.pop_comparison designs/from_raycrafter/evaluation_plane_stop_behind` (`raycrafter_analysis/pop/pop_mtf.json`) says **POP can referee here:** 146 pixels across the pupil
(the first POP runs had 36), the beam a round top hat (power 1.0004 and 0.988 of the circle's), the image pixel 0.49 and 0.26 um (Nyquist 1027 and 1888 cycles/mm against the rays' cutoff of 99), the MTF beyond the
cutoff 1.7e-4 and 1.4e-3, edge energy 0.2 and 0.3 %. Worst differences from POP up to about 99 cycles/mm:

| field, azimuth | RayCrafter | Zemax FFT | Zemax Huygens | closest |
|---|---|---|---|---|
| 0 degrees | 0.0037 | 0.0086 | 0.0038 | RayCrafter |
| 0.25 degrees, tangential | 0.0073 | 0.0044 | 0.0133 | Zemax FFT |
| 0.25 degrees, sagittal | 0.0017 | 0.0028 | 0.0028 | RayCrafter |

The prediction **missed**: POP is not within 0.003 of RayCrafter with equal-amplitude rays and the reversed reference sphere (one-off check with `evaluation_tools.from_raycrafter.strehl_evidence`'s two switches on `Bench.mtf`):
0.0045 at 0 degrees, 0.0112 at 0.25 degrees tangential, 0.0016 sagittal; that variant is 0.0027 from Zemax's Huygens MTF, as predicted. RayCrafter as it is, with its own sphere, is nearer POP than the reversed one
(0.0037 against 0.0054 on the axis; 0.0073 against 0.0102 tangential at 0.25 degrees). So POP does not show that Zemax's Huygens MTF has the reversed sphere here: it is the furthest from POP at the one place
it could show it (0.0133 tangential at 0.25 degrees, above S = 0.005), but Zemax's FFT MTF is the furthest on the axis (0.0086), and no method is within 0.005 of POP everywhere. The guard of #278 is **not extended** to an exit pupil
beyond the image (the operator's rule: only if POP confirms). The row of this design (MTF, scored against the Huygens MTF: 0.0019 and 0.0067) is unchanged; RayCrafter is no further from POP than Zemax's Huygens MTF is, except the 0.0073 against the FFT's 0.0044
tangentially at 0.25 degrees (evaluation #275).
