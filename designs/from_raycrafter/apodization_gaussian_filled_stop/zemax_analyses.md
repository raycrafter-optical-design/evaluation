# Zemax analyses: Gaussian beam filling a stop

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

A Thorlabs LA1509 singlet (f = 100 mm) at 550 nm with an 11 mm stop in front, filled by a Gaussian beam (fill factor 1). On axis, at the image distance of the export (RayCrafter's best focus).

## What is tested ([raycrafter #140](https://github.com/raycrafter-optical-design/raycrafter/issues/140))

RayCrafter writes a Gaussian beam profile as Zemax's Gaussian pupil apodization, `GFAC G 1`
with G = 1 / F^2 for a fill factor F; the syntax is inferred, not copied from a Zemax file.
Does Zemax read it so, and then give RayCrafter's Strehl and MTF?

## Expected (RayCrafter)

| Strehl | MTF 10 c/mm (limit) | MTF 20 c/mm (limit) | MTF 40 c/mm (limit) |
|---|---|---|---|
| 0.9401 | 0.9680 (0.9737) | 0.9169 (0.9351) | 0.7797 (0.8255) |

MTF is tangential. Pass: Zemax reads the apodization as the settings name it, and its
Strehl and MTF are within a few per cent (the sampling differs).

## Where to read it in the output

- What Zemax read: `as_exported/system.json`, `apodization` and `apodization_factor`; the line
  Zemax itself writes: `as_exported/saved_by_zemax.zmx`.
- Strehl: `field_+0_deg/huygens_psf.txt`. MTF: `field_+0_deg/fft_mtf.txt`; with Zemax's
  diffraction limit (does it include the apodization, as RayCrafter's does?):
  `field_+0_deg/fft_mtf_with_limit.txt`.
- `as_exported_set_apodization/`: the same with the apodization set through Zemax itself, so that
  its numbers and its syntax are there however it read the export's line.

## New export (RayCrafter dev 54b0ced7, evaluation #225, WP8)

RayCrafter's Save ZMX now writes a marked source-plane surface 1, 20 mm in front of the stop
(raycrafter #555), so the stop and the lens are surfaces 2 and 3. The beam and apodization are
unchanged. A Zemax output is of one file, so the earlier run and its comparison are in
the git history, commit ce244c057 (`superseded/92b19748_d3357bf7/`), and the design had no verdict until Zemax was run on this export.
At the new pin, against that earlier run, every row matched (19 of 19).

## Result: Zemax run of 2026-12-23 (eb40f33ac), RayCrafter dev 54b0ced7

Zemax's first run of this export: all 19 rows Match, as against the earlier run. The export's surface 1 is the marked source plane (flat, 20 mm in front of the stop); the comparison now leaves it out of the prescription, as it does a stop at the source (`folds.is_marked_source_plane`).
