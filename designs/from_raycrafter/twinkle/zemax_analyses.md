# Zemax analyses: RayCrafter's instrument Twinkle

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. **Zemax was run on 2026-12-28, after this was written, and refused the file** ("The first run", below). It was exported again and run on 2026-12-29 ("Measured", at the end). A person runs
`evaluation_tools/from_zemax/run_zemax_session.py` (`RUN_ZEMAX.md` beside it); nothing is set by hand in OpticStudio.

## The design

The excitation path of the open-source two-photon microscope Twinkle, as RayCrafter's Instruments menu gives it, every input at its
default ([raycrafter #606](https://github.com/raycrafter-optical-design/raycrafter/issues/606)). Credit: Schottdorf, M., Rich, P. D., Diamanti, E. M., Lin, A.,
Tafazoli, S., Nieh, E. H. & Thiberge, S. Y., "TWINKLE: An open-source two-photon microscope for teaching and research", PLoS ONE 20(2), e0318924 (2025),
[doi 10.1371/journal.pone.0318924](https://doi.org/10.1371/journal.pone.0318924), CC BY 4.0.

A 2.4 mm Gaussian beam at 920 nm meets the two scanners, the scan lens, the tube lens with its mirrors, a tilted dichroic, and a Nikon 16x/0.8 W
objective from its patent, focused in water. 5 x 5 scan points, each a configuration; both scanners are at rest in configuration 13.

Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.instrument_designs`; `export_zmx` writes the `.zmx`.

## What is tested

Two scanners, folds and a plate at 45° in one path; an objective of high aperture; and a glass outside the range of its formula.

## Expected (RayCrafter 1e829f79, written before any run)

| Configuration | Scanners (°) | Chief ray x, y (mm) | RMS spot (µm) | RMS wavefront (waves) | Strehl | Light through |
|---|---|---|---|---|---|---|
| 1 | -8.00, -8.00 | +0.45054, +0.44781 | 1.083 | 0.1785 | 0.5068 | 0.899 |
| 2 | -8.00, -4.00 | +0.45213, +0.22520 | 0.720 | 0.1209 | 0.6395 | 1.000 |
| 3 | -8.00, +0.00 | +0.45263, +0.00051 | 0.416 | 0.0704 | 0.8332 | 1.000 |
| 4 | -8.00, +4.00 | +0.45216, -0.22414 | 0.599 | 0.1012 | 0.7061 | 1.000 |
| 5 | -8.00, +8.00 | +0.45062, -0.44667 | 0.942 | 0.1642 | 0.5458 | 0.901 |
| 6 | -4.00, -8.00 | +0.22648, +0.45208 | 1.128 | 0.1543 | 0.4713 | 0.982 |
| 7 | -4.00, -4.00 | +0.22725, +0.22728 | 0.565 | 0.0891 | 0.7671 | 1.000 |
| 8 | -4.00, +0.00 | +0.22749, +0.00049 | 0.210 | 0.0282 | 0.9700 | 1.000 |
| 9 | -4.00, +4.00 | +0.22726, -0.22624 | 0.432 | 0.0668 | 0.8514 | 1.000 |
| 10 | -4.00, +8.00 | +0.22652, -0.45095 | 0.975 | 0.1458 | 0.5199 | 0.992 |
| 11 | +0.00, -8.00 | -0.00000, +0.45351 | 1.104 | 0.1455 | 0.4964 | 0.978 |
| 12 | +0.00, -4.00 | +0.00000, +0.22796 | 0.501 | 0.0769 | 0.8157 | 1.000 |
| 13 | +0.00, +0.00 | +0.00000, +0.00048 | 0.152 | 0.0145 | 0.9918 | 1.000 |
| 14 | +0.00, +4.00 | +0.00000, -0.22693 | 0.371 | 0.0546 | 0.8968 | 1.000 |
| 15 | +0.00, +8.00 | +0.00000, -0.45238 | 0.950 | 0.1366 | 0.5457 | 0.991 |
| 16 | +4.00, -8.00 | -0.22649, +0.45208 | 1.128 | 0.1544 | 0.4714 | 0.982 |
| 17 | +4.00, -4.00 | -0.22725, +0.22728 | 0.565 | 0.0891 | 0.7668 | 1.000 |
| 18 | +4.00, +0.00 | -0.22749, +0.00049 | 0.210 | 0.0283 | 0.9698 | 1.000 |
| 19 | +4.00, +4.00 | -0.22726, -0.22624 | 0.432 | 0.0668 | 0.8511 | 1.000 |
| 20 | +4.00, +8.00 | -0.22652, -0.45095 | 0.975 | 0.1458 | 0.5197 | 0.992 |
| 21 | +8.00, -8.00 | -0.45055, +0.44780 | 1.080 | 0.1784 | 0.5072 | 0.898 |
| 22 | +8.00, -4.00 | -0.45213, +0.22520 | 0.722 | 0.1211 | 0.6385 | 1.000 |
| 23 | +8.00, +0.00 | -0.45263, +0.00051 | 0.418 | 0.0707 | 0.8319 | 1.000 |
| 24 | +8.00, +4.00 | -0.45216, -0.22413 | 0.600 | 0.1014 | 0.7050 | 1.000 |
| 25 | +8.00, +8.00 | -0.45062, -0.44667 | 0.939 | 0.1635 | 0.5467 | 0.899 |

The image is 3.0198 mm behind the objective. Strehl through focus, scanners at rest: 0.9918 at the image, 0.8319 at +2 µm (farther from the
objective), 0.8375 at -2 µm. Behind five mirrors the light goes towards -z in the file, so Zemax's `defocus_+0.002_mm` is the one 2 µm *nearer* the objective;
`instrument_check.py` allows for it.

## E-FKH1: a glass or a fault?

The objective's glass E-FKH1 (Hikari) has a dispersion formula for 0.4 to 0.7 µm, and the light is at 0.92 µm. RayCrafter carries the formula on, and has
1.491958 there. Zemax may do the same (then nothing differs), carry on otherwise, or refuse.

- **It refuses:** the run stops, names the glass, and analyses nothing. That is a result to hand over, not a fault of the export.
- **Its index differs at 0.92 µm but agrees at 0.5876 and 0.7 µm** (`glass_indices.csv`): it extrapolates otherwise. The focus moves by about 3.1 µm for
  each 1e-4 of index, and the Strehl ratio at the image falls from 0.99 to 0.66 at 1e-4; the chief ray of a corner moves by 0.6 µm.
- **Is that all?** `instrument_check.py` then traces the file with Zemax's own indices. If that gives Zemax's chief rays, Strehl ratios and focus, the glass
  explains the whole difference. If not, something else is wrong.
- **Its index agrees and the rest differs:** a fault, and not the glass's.

The rows that differ stay a Fail on the page either way, with the cause named. No limit is widened for the glass.

## Asked for

- `as_exported`, in every configuration: the ordinary run (chief ray, spot, wavefront, Huygens PSF, MTF). Huygens pixels are 0.05 µm.
  The Huygens MTF is asked for beside the FFT one, whose frequency scale is wrong behind two scanners (evaluation #303).
- `index_wavelengths_um`: the index of every glass at 0.5876, 0.7 and 0.92 µm.
- `huygens_defocus`, scanners at rest: the PSF at the image and either side of it, which says where Zemax has the focus; summed over the exit
  pupil's sphere (`auto`) and over a plane (`planar`).

**The beam.** RayCrafter writes the 2.4 mm (1/e²) Gaussian as a 3.6 mm entrance pupil with Zemax's Gaussian apodization, factor 2.25:
intensity exp(-2 x 2.25 r²) at r of the pupil's radius, so 1/e² at 1.2 mm. `as_exported.apodization` makes the run check that Zemax read
that type and factor, and warn if not.

**Not compared:** the light lost and the polarisation. The file has no coatings. RayCrafter's two-photon numbers are not
compared either: Zemax has none.

## Pass

`instrument_check.py` compares Zemax with `predictions.json`: chief rays within 0.1 µm, Strehl ratios within 0.01 (the site's own limit), the
focus within 0.2 µm, indices within 1e-6. We expect far less for the chief rays and the indices, and up to about 0.005 for the Strehl
ratios: that is how far the plain trace below is from RayCrafter. Zemax gives the highest of its pixels, which lies up to 0.003 under the
peak between them. The page's other rows have the site's usual limits.

## Checked without Zemax

The exported file was traced by `zmx_plain_trace.py`, which uses neither RayCrafter nor Optiland, and the Strehl ratios summed from its rays. Its
chief rays, Strehl ratios and focus pass the same limits; the largest Strehl difference in the seven designs is 0.004. It takes RayCrafter's
indices, so it says nothing about the glasses, and it is not a Zemax result.

## The first run (2026-12-28): refused

Zemax stopped before any analysis: "Wavelength 0.92000000 is not within valid range of dispersion formula for glass E-FKH1!" This is the first of the outcomes
foreseen above. It was called "not a fault of the export" there; we count it as one: a file that Zemax will not open is of no use to a user. No
prediction was tested.

## The second export (RayCrafter 77055fa0, 2026-12-29), written before its run

E-FKH1 is now a model glass (`GLAS ___BLANK`, n_d 1.497833, V_d 82.88), with its name in the comment. Nothing else in the file changed.
**The predictions above stay**: RayCrafter gives every one of them again, to the last digit, and the plain trace of the new file passes too.

- **Zemax's index of the model glass at 0.92 µm should be 1.491958**, within 1e-6 (`system.json`, surfaces 56 and 61). If not, the export's
  index is wrong, and `instrument_check.py` says whether that explains the rest, as above.
- At 0.5876 and 0.7 µm a model glass need not be E-FKH1: it was fitted at the design's wavelength. `glass_indices.csv` tests nothing there.
- 25 configurations, and no warning.

## Measured (Zemax OpticStudio 24.1.3, 2026-12-29)

Zemax opens the file. No warning, no failed step, 25 configurations. **Every prediction is met** (`instrument_check.py`, `scan_positions_check.py`):

| | Predicted | Zemax | Limit |
|---|---|---|---|
| Index of E-FKH1 at 0.92 µm | 1.4919579 | 1.4919580 | 1e-6 |
| Index, the medium that differs most (the water) | 1.3266789 | 1.3266790 | 1e-6 |
| Where the light lands, the scan position that differs most | | 9.5e-8 mm away | 1e-4 mm |
| Strehl ratio, scanners at rest | 0.9918 | 0.9917 | 0.01 |
| Strehl ratio, the scan position that differs most (4) | 0.7061 | 0.7079 | 0.01 |
| Focus from the image, scanners at rest | -0.019 µm | -0.015 µm | 0.2 µm |

- **Rays:** at all 25 scan positions the same ones are stopped, and the others are within 2.4e-7 mm.
- **Strehl ratio:** up to 0.0018 apart, or 0.0021 with RayCrafter's read on Zemax's pixels. The cause of that is not known; it is less than a match allows.
- **RMS wavefront away from rest:** Zemax's is up to 0.004 waves higher where no ray is stopped, and up to 0.083 where some are. It measures from its exit
  pupil, 0.14 to 0.18 mm from the image, and counts the stopped rays (evaluation #72). A plain trace of the file that does both gives Zemax's number
  within 0.0003 in all 25.
- **RMS spot:** where rays are stopped Zemax's operand counts them too, so it is larger there; elsewhere the two agree within 0.0002 µm.
