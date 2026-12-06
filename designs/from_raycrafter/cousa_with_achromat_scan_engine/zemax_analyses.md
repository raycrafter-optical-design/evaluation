# Zemax analyses: Cousa behind an achromat scan engine

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

Two Thorlabs AC508-100-B (a Plossl pair, the first turned round, 1 mm apart), 234 mm of air,
and an ACT508-200-B turned round, in front of Pacific Optica's Cousa (EFL 20 mm, NA 0.5), as a
5 mm Gaussian beam (fill factor 1) at 920 nm, scanned over -7.5, 0 and +7.5 degrees. The Plossl
pair and the tube lens magnify the beam 4 times, so the box is filled, at 1/4 of the scan angle.

The -7.5 degree beam is the +7.5 degree beam for round parts, and RayCrafter's `.zmx` export
writes each pair of absolute angles once, so Zemax has fields 0 and 7.5 degrees; the comparison
puts RayCrafter's +7.5 degree beam beside Zemax's, and says so.

## What is tested

A RayCrafter bench with a vendor's black box in it (a scan engine, then the Cousa) is exported
and traced by Zemax with the vendor's own file. RayCrafter cannot write a black box to a `.zmx`, so
the exported file has three flat surfaces in the box's place, and `make_zemax_reference.py`
replaces them by the vendor's input plane (the back aperture, 10 mm clear radius), black-box
surface and output plane before Zemax loads the file (`black_box_splice.py`). The box is
RayCrafter's packaged Cousa surrogate in RayCrafter's numbers and the vendor's real box in
Zemax's: the question is how well the surrogate behaves behind these lenses (the Cousa design
alone is evaluation's `designs/blackbox/Cousa`). The image plane is where the bench has it,
about 20.4 mm behind the box's output plane, not at Zemax's best focus.

## Expected (RayCrafter)

| Field | RMS spot radius | Strehl | RMS wavefront | Chief ray at image, y | MTF 100 c/mm (limit) |
|---|---|---|---|---|---|
| 0 deg | 4.546 um | 0.2123 | 0.4305 waves | 0 | 0.5290 (cutoff 1073 c/mm) |
| 7.5 deg | 5.173 um | 0.1161 | 0.5233 waves | -0.6622 mm | 0.4562 |

MTF is tangential. Effective focal length -5.06 mm, image-space F/# 1.01.

## How to run it, and what counts as a pass

On the Zemax PC, in `evaluation_tools/from_zemax` (RUN_ZEMAX.md, "A bench with a vendor's black box"):

```
uv run make_zemax_reference.py cousa_with_achromat_scan_engine --list      # what it will do; no Zemax needed
uv run make_zemax_reference.py cousa_with_achromat_scan_engine
```

or both new benches in one go, `uv run make_zemax_reference.py --pending`. The script needs the
Cousa download in `designs/blackbox/Cousa/vendor/` (the same files the Cousa design uses, SHA-256
checked); it stops, saying where to download them, if they are not there. It splices the vendor's
three surfaces into the exported file in a temporary folder, so that Zemax traces the real box,
not the surrogate. It writes `Zemax_reference_output/` (and `run.json`, which records the vendor
files, the box Zemax traced and the SHA-256 of the file it was given).

A pass is a run in which:

- no step failed, and `run.json` has no warning (a warning means Zemax read the file as other than
  meant: the first row of the page);
- `as_exported/system.json` has the box as surface 12 (type "Black Box Lens", comment
  `Cousa_BlackBox.ZBB`) behind the lenses, with the stop, EPD 5 mm and the Gaussian apodization
  of the export;
- `as_exported/fields.csv` has the effective focal length near -5.06 mm, entrance pupil 5 mm and
  image-space F/# near 1.01;
- then `compare_zemax` and `build_summary` give every row of the page Match, or a Partial or Fail
  that is explained on the page. A Fail against the surrogate is a finding about RayCrafter's Cousa
  surrogate in this beam, not a fault of the run.

## Where to read it in the output

- What Zemax read, and the surfaces it traced (the box is surface 12): `as_exported/system.json`,
  `as_exported/prescription.txt`, `as_exported/surfaces.csv`.
- The file Zemax was given, as Zemax saved it: `as_exported/saved_by_zemax.zmx`.
- Rays, spots, wavefront, Strehl and MTF: `as_exported/field_*_deg/`, `rms_spot_vs_field.txt`,
  `strehl_vs_field_curves.csv`, `fields.csv`.
