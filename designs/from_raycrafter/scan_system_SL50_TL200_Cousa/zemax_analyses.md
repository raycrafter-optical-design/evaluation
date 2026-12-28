# Zemax analyses: galvo pair, SL50-2P2, TL200-2P2 and Cousa

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-24 (23:17), and again on 2026-12-25 (10:42)
with the settings of #303: see the two results below.

## The design

Two ScannerMAX Saturn 5B-5mm galvo mirrors (the fast one, then the slow one, 8.7 mm apart along
the path, each turning the light by 90 degrees), then three vendors' black boxes: a Thorlabs
SL50-2P2 scan lens (f = 50 mm), a Thorlabs TL200-2P2 tube lens (f = 200 mm) **turned round**
(used from its focus side, so that the light leaves it collimated), and Pacific Optica's Cousa
objective (EFL 20 mm, NA 0.5). A 4.9 mm Gaussian beam (fill factor 1) at 920 nm; each galvo scans
-10 to +10 degrees (optical). The 11 scan positions (fast, slow) are (-10, -10 / 0 / +10),
(0, -10 / -5 / 0 / +5 / +10) and (+10, -10 / 0 / +10): the export writes each as a Zemax
configuration (the same as `xy_galvos_close_coupled`). The scan lens and tube lens magnify the
beam 4 times, to 19.6 mm across, so it fills the Cousa's back aperture (20 mm across: a stop of 10 mm
radius), at 1/4 of the scan angle.

## What is tested

A RayCrafter bench with three vendors' black boxes behind a scanner is exported and traced by
Zemax with the vendors' own files. RayCrafter cannot write a black box to a `.zmx`, so the exported
file has three flat surfaces in each box's place, and `make_zemax_reference.py` replaces each set
by the vendor's input plane, black-box surface and output plane before Zemax loads the file
(`black_box_splice.py`). The boxes are RayCrafter's packaged surrogates in RayCrafter's numbers and
the vendors' real boxes in Zemax's: how well do the surrogates behave one behind another, with the
tube lens turned round, and with the beam scanned by two galvos?

- **SL50-2P2**: the vendor's "Forward" file (`designs/blackbox/SL50-2P2/vendor/`). Its back
  aperture plane is 37.837 mm in front of the box, which puts it between the two galvos' mirrors
  on the bench (19.8 mm along the path, the mirrors at 15.4 and 24.1 mm): the gap from the second
  mirror to it is -4.349 mm in the file, as the Cousa's -1 mm in front of its box.
- **TL200-2P2, turned round**: RayCrafter's surrogate is of Thorlabs' "Reverse" file (collimated
  light in, focus behind), and a box turned round on the bench is its inverse. Zemax is given the
  "Forward" file of the same lens (`designs/blackbox/TL200-2P2/vendor/`, `TL200-2P2_BB.ZMX`, its
  box `TL200-2P2.ZBB`), which is that lens used from the focus side: its black-box surface is where
  the light enters (the placeholder has no gap before it: the vendor's object surface is moved
  onto it), and the box is 38.55 mm long in both files. The first row of the page for this box
  is therefore whether the inverse of the Reverse surrogate is the Forward box.
- **Cousa**: as in `cousa_with_*_scan_engine` (`designs/blackbox/Cousa/vendor/`), with its stop of
  10 mm radius on the back aperture plane.

The image plane is where the bench has it, 20.4 mm behind the Cousa, not at Zemax's best focus.

## Expected (RayCrafter before raycrafter #575 was fixed)

**Since 783099b8 the four corners have light:** the SL50-2P2 is fitted to 16.5 deg (was 13.8), and RayCrafter stops
the same 247 to 249 of 331 rays there as Zemax, but for one. What follows was written before the run.

| Scan position (fast, slow) | Light through | RMS wavefront | Strehl |
|---|---|---|---|
| (0, 0) | 88.8 % | 0.188 waves | 0.2265 |
| (0, -5), (0, +5) | 87.9 %, 87.4 % | 0.185, 0.186 waves | 0.233, 0.228 |
| (0, -10), (0, +10) | 84.6 %, 83.0 % | 0.183, 0.173 waves | 0.240, 0.280 |
| (-10, 0), (+10, 0) | 83.4 %, 83.6 % | 0.180, 0.180 waves | 0.257, 0.258 |
| (+-10, +-10), four corners | none | none | none |

The four corners are outside the SL50-2P2 surrogate's fitted field (sine of the angle 0.2385; the
corner beam is at 0.2420): RayCrafter stops every ray there. Zemax's box has no such limit written
in it, so those four positions may differ strongly (rays stopped; no numbers in RayCrafter to
compare). This is a finding about the surrogate, not a fault of the run: the fitted field is 1.2 times
the largest field of Thorlabs' file (11.5 degrees), a sampling margin, not a limit of the lens
(raycrafter #575). The page showed these four as one Fail row, "Scan positions: RayCrafter traces
light at every one", and compares the other rows at the seven positions with light.

Two smaller differences are known before the run. The beam's Gaussian wings reach beyond the
13 mm radius the TL200-2P2 surrogate was fitted to on its collimated side, so RayCrafter stops
1 to 13 % of the rays of the side positions there (raycrafter #575); they are outside the Cousa's
stop, so the light through is not changed. The galvo plates are polygons in RayCrafter and the
rectangles that hold them in the export: at (0, +5) and (0, +10) the rectangle passes 0.4 and 0.7 %
more of the light (Gaussian-weighted, 81 x 81 pupil points), the same at the other positions.

## How to run it, and what counts as a pass

On the Zemax PC, in `evaluation_tools/from_zemax` (RUN_ZEMAX.md, "Three vendors' black boxes behind a
scanner"):

```
uv run make_zemax_reference.py scan_system_SL50_TL200_Cousa --list      # what it will do; no Zemax needed
uv run make_zemax_reference.py scan_system_SL50_TL200_Cousa
```

(`--pending` does the same while nothing else is waiting.) The script needs the vendors' files in
the three black-box designs' `vendor/` folders (SL50-2P2's and TL200-2P2's archives, the Cousa
download; the Cousa's SHA-256 checked); it stops, saying where to download them, if one is not
there. It unpacks each archive with Zemax's own tool, which places the boxes `SL50-2P2.ZBB`,
`TL200-2P2.ZBB` (new: the Forward box) and `Cousa_BlackBox.ZBB` in Zemax's `BlackBoxes` folder
(one of the same name already there is kept, not replaced, and refused if it differs), splices the
vendors' surfaces into the exported file in a temporary folder, and gives *that* to Zemax. It
writes `Zemax_reference_output/` (and `run.json`, which records each vendor file, the boxes Zemax
traced and the SHA-256 of the file it was given).

A pass is a run in which:

- no step failed, and `run.json` has no warning (a warning means Zemax read the file as other than
  meant, or that it holds other than three black-box surfaces; both are the first row of the page).
  The step "as_exported black boxes: status and check rays" is Zemax's own verdict on the loaded
  file (its status, and a chief ray and four half-pupil rays reaching the image in the
  configuration the file is saved in, the scanners at rest);
- `as_exported/system.json` has three surfaces of type "Black Box Lens", `SL50-2P2.ZBB`,
  `TL200-2P2.ZBB` and `Cousa_BlackBox.ZBB`, in that order, and 11 configurations
  (`as_exported/configurations.csv`); each scanner's `PRAM` is read back in every configuration
  (a warning if it never changes);
- `as_exported/fields.csv` has the entrance pupil 7.35 mm (the export's stop is 1.5 times the
  beam, with Gaussian apodization of factor 2.25: the beam's 4.9 mm is its 1/e^2 width);
- then `compare_zemax` and `build_summary` give every row of the page Match, or a Partial or Fail
  that is explained on the page. A Fail against a surrogate is a finding about RayCrafter's
  surrogate in this system, not a fault of the run.

Expect a long run: 11 configurations, each analysed with the sampling of the Cousa benches (Huygens
256 x 256, FFT 512 x 512).

## Where to read it in the output

- What Zemax read, and the surfaces it traced (the boxes are surfaces 17, 20 and 23 of the 26): `as_exported/system.json`, `as_exported/prescription.txt`,
  `as_exported/surfaces.csv`.
- Each scan position's rays, spot, wavefront, Strehl and MTF: `as_exported/configurations.csv`,
  `as_exported/rays_at_image.csv` and `as_exported/configuration_<n>/`.

## Result of the run (2026-12-24, 23:17, OpticStudio 24.1.3)

The pass conditions above hold: the status of the loaded file is empty, all three black boxes
loaded (surfaces 17, 20 and 23 of 26: `SL50-2P2.ZBB`, `TL200-2P2.ZBB`, `Cousa_BlackBox.ZBB`), the
11 configurations ran, the entrance pupil is 7.35 mm. Three steps failed, the `as_exported`
`rms_spot_vs_field`, `rms_wavefront_vs_field` and `strehl_vs_field` (RMSField): "Computation
aborted; invalid results!", the cause of evaluation #294. 162 of the 331 rays on the axis carry
an `ErrorCode` (6 or 2), and RMSField aborts on every committed run that has such rays (the
black box FTH100-1064, the two Olympus objectives, and this design); the per-configuration RMS spot of
`configurations.csv` is 0.0 for the same reason, as in #294. The three steps are therefore in
`skip` (a longer skip list supersedes no run). Each configuration's own spot, wavefront map,
Huygens PSF and FFT MTF ran.

| Scan position (fast, slow) | Zemax: pupil points through (of 331) | Zemax Huygens Strehl | RayCrafter Strehl |
|---|---|---|---|
| (0, 0) | 127 | 0.201 | 0.226 |
| (0, -5), (0, +5) | 138, 138 | 0.203, 0.201 | 0.233, 0.228 |
| (0, -10), (0, +10) | 139, 130 | 0.214, 0.226 | 0.240, 0.280 |
| (-10, 0), (+10, 0) | 135, 135 | 0.232, 0.231 | 0.257, 0.258 |
| (+-10, +-10), four corners | 83, 82, 84, 82 | 0.358, 0.357, 0.357, 0.357 | none |

At the seven positions with light RayCrafter's chief ray at the image is within 1e-7 mm of
Zemax's, the rays that get through in both are within 8e-8 mm and 3e-7 in slope, so the Forward
TL200-2P2 box is the turned-round Reverse surrogate. The four corners are not dark in Zemax
(about 27 % of its pupil gets through, 42 % on the axis): the surrogate's fitted field is what
stopped them until the wider fit (raycrafter #575). Zemax's Huygens Strehl ratio differs from RayCrafter's by 0.025 to
0.054 (the largest at (0, +10)), and the MTF by up to 0.064 from Zemax's FFT MTF (evaluation #303). No Huygens MTF
was asked for.

## Settings asked for in the investigate round ([evaluation #303](https://github.com/raycrafter-optical-design/evaluation/issues/303))

On the axis Zemax's FFT MTF is the MTF of Zemax's own pupil (its rays' OPDs, the Gaussian cut at
0.680 of the stop) at 1.085 times the frequency (worst 0.0004 after that scale, 0.056 without),
and it also misses the transform of Zemax's own Huygens PSF by 0.064. Off the axis the FFT MTF is
0.015 to 0.064 from that transform at every scan position, with best scales of 0.97 to 1.13. The
question is whether the FFT's scale comes from its sampling, from `MaximumFrequency`, or from
Zemax's FFT on this pupil (162 of the 331 rays end with a ray error, not vignetted), and what a
converged Huygens MTF gives.

Asked for (settings only; the design is picked up by `--pending`):

- `sampling`: `mtf_max_per_mm` 1200 (was 1000), `huygens_mtf` on a 512 x 512 pupil and a 512 x 512
  image of 0.25 um pixels (a 128 um window, a frequency step of 7.8 cycles/mm, under the 10 of
  `huygens_trust`, Nyquist 2000 cycles/mm; the largest geometric spot of the 11 positions is
  23.5 um, so the window is over 5 times it), and `fft_psf` (its data spacing and ring radii show
  directly whether the FFT's image scale is 1.085 off).
- `mtf_reference`, field 1: Huygens MTF (512 x 512 pupil and image, 0.25 um) and the FFT MTF on a
  2048 x 2048 pupil, both to 1200 cycles/mm, in `mtf_reference/`.

The full run gives the Huygens MTF and FFT PSF at all 11 scan positions as well, which the
off-axis rows need. The `mtf_reference` step is part of the same run (it is in the settings); if
it fails, `uv run make_zemax_reference.py scan_system_SL50_TL200_Cousa --only mtf_reference` runs it alone.

**Predictions, on the axis** (MTF at 100 cycles/mm, and the cutoff; RayCrafter gives 0.646,
cutoff 1073.7):

| Zemax output | if | prediction |
|---|---|---|
| Huygens MTF, 512 pupil | it converges | 0.630, cutoff 1086 |
| | it stays like the committed Huygens PSF | 0.639, cutoff about 1074 |
| | either way | RayCrafter (0.646) within 0.009 to 0.017 of it |
| FFT MTF, 512 pupil, to 1200 (main run) | the scale comes with this pupil | 0.586, zero from about 1002 |
| | the scale follows `MaximumFrequency` | 0.678, ending at 1200 |
| FFT MTF, 2048 pupil, to 1200 (`mtf_reference`) | 512 was too coarse | towards 0.630, cutoff 1086 |
| | otherwise | as at 512 |
| FFT PSF, 512 | its image scale is 1.085 off | its rings 1.085 times too far out against the Huygens PSF's |
| | its scale is right | its rings where the Huygens PSF's are |

**Off the axis** (the 10 other positions): the Huygens MTF follows the transform of the committed
Huygens PSF there (within about 0.01), and so stays 0.015 to 0.064 from the FFT MTF. If it follows
the FFT MTF instead, the committed Huygens PSF is the odd one out off the axis.

**Pass rule.** The run is good if no step fails but the three in `skip`, `run.json` has no new
warning, and every position has `huygens_mtf_curves.csv` (and field 1 has `mtf_reference/`). The
Huygens MTF is then the reference where it is trusted. Its value on the axis says what is true:
0.630 (cutoff 1086) means RayCrafter is 0.017 high, about half of it RayCrafter's cut-pupil edge (a
RayCrafter known problem to file), and the row stays Partial; 0.639 means RayCrafter is within
0.009. The FFT outputs say where the FFT's scale comes from, as in the table. No verdict changes
until the run is compared.

## Result of the second run (2026-12-25, 10:42, OpticStudio 24.1.3)

No step failed, `run.json` has no warning, and every position has a Huygens MTF. The rays and the
FFT MTF on the axis are those of the first run (in the git history, commit ce244c057,
`superseded/2026-12-24_settings_changed/`).

| On the axis | MTF at 100 cycles/mm | Ends at (cycles/mm) | What it shows |
|---|---|---|---|
| Huygens MTF, 512 pupil | 0.6388 | about 1073 | as the first run's Huygens PSF (0.639), not the predicted 0.630 |
| FFT MTF, 512 pupil, to 1200 | 0.5858 | about 1000 | the scale does not follow `MaximumFrequency` |
| FFT MTF, 2048 pupil, to 1200 | 0.5867 | about 1000 | nor does it come from the sampling |
| FFT PSF, 512 | | | its rings are 1.089 times farther out than the Huygens PSF's |
| RayCrafter | 0.6463 | 1070 | 0.0084 from the Huygens MTF at worst (150 cycles/mm; the row scores 0.0083, on the plotted curve) |

So Zemax's FFT keeps its scale (1.084 at a 512 pupil, 1.082 at 2048) on this pupil whatever it is
asked; why is not known. Off the axis the Huygens MTF follows the first run's Huygens PSF (within
0.005 at every position) and stays 0.014 to 0.064 from the FFT MTF, as predicted. Both MTF rows go
from Fail to Zemax unsure. The Huygens MTF fits Zemax's rays cut at 0.6725 of the pupil (0.0036)
better than at the aperture's 0.680 (0.0098), so which of 0.630 and 0.639 is right is still open.
`mtf_reference` asks for the Huygens MTF with the same settings as the main run and gives the same
numbers: it is no test of convergence.

### What was left of the MTF difference (evaluation #303)

The comparison stopped the scanners before it took RayCrafter's MTF, which cut the Gaussian beam at
its 1/e^2 radius (0.667 of Zemax's pupil) and not at the Cousa's back aperture (0.680). Since
2026-12-25 the wavefront, Strehl ratio and MTF are taken from the bench as saved, at (0, 0). The
exact MTF of Zemax's own rays (its OPD fan, the Gaussian, the cut at 0.680; scalar light) is 0.629
at 100 cycles/mm:

| Worst difference on the axis | from Zemax's Huygens MTF | from the exact MTF |
|---|---|---|
| RayCrafter, scanners stopped | 0.0102 | 0.0168 |
| RayCrafter, bench as saved | 0.0058 | 0.0049 |
| Zemax's Huygens MTF | | 0.0095 |

At this NA (0.5) how the light is weighted across the pupil moves the exact curve by about 0.005.
