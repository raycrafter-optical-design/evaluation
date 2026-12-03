# Zemax analyses: Gaussian beam overfilling its edge

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

A Thorlabs LA1509 singlet (f = 100 mm) at 550 nm under a 14 mm beam cut from a Gaussian twice as wide (fill factor 2, written `GFAC 0.25 1`: it shows which number Zemax takes as the factor). On axis, at the image distance of the export (RayCrafter's best focus).

## What is tested ([raycrafter #140](https://github.com/raycrafter-optical-design/raycrafter/issues/140))

RayCrafter writes a Gaussian beam profile as Zemax's Gaussian pupil apodization, `GFAC G 1`
with G = 1 / F^2 for a fill factor F; the syntax is inferred, not copied from a Zemax file.
Does Zemax read it so, and then give RayCrafter's Strehl and MTF?

## Expected (RayCrafter)

| Strehl | MTF 10 c/mm (limit) | MTF 20 c/mm (limit) | MTF 40 c/mm (limit) |
|---|---|---|---|
| 0.4807 | 0.9302 (0.9605) | 0.8199 (0.9186) | 0.5557 (0.8288) |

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
