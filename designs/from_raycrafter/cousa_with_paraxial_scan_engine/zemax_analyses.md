# Zemax analyses: Cousa behind a paraxial scan engine

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

Ideal (paraxial) lenses of f = +50 mm and f = +100 mm, 150 mm apart (a telescope that magnifies 2
times), in front of Pacific Optica's Cousa (EFL 20 mm, NA 0.5), for a 5 mm Gaussian beam (fill
factor 1) at 920 nm scanned over -7.5, 0 and +7.5 degrees. The box takes a 10 mm beam, half its
aperture (NA 0.25 in image space).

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
| 0 deg | 0.466 um | 0.9632 | 0.0308 waves | 0 | 0.8260 (cutoff 543 c/mm) |
| 7.5 deg | 0.261 um | 0.9950 | 0.0113 waves | -1.3118 mm | 0.8418 |

MTF is tangential. Effective focal length -10.005 mm, image-space F/# 2.00.

## How to run it, and what counts as a pass

On the Zemax PC, in `evaluation_tools/from_zemax` (RUN_ZEMAX.md, "A bench with a vendor's black box"):

```
uv run make_zemax_reference.py cousa_with_paraxial_scan_engine --list      # what it will do; no Zemax needed
uv run make_zemax_reference.py cousa_with_paraxial_scan_engine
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
- `as_exported/system.json` has the box as surface 5 (type "Black Box Lens", comment
  `Cousa_BlackBox.ZBB`) behind the lenses, with the stop, EPD 5 mm and the Gaussian apodization
  of the export;
- `as_exported/fields.csv` has the effective focal length near -10.005 mm, entrance pupil 5 mm and
  image-space F/# near 2.00;
- then `compare_zemax` and `build_summary` give every row of the page Match, or a Partial or Fail
  that is explained on the page. A Fail against the surrogate is a finding about RayCrafter's Cousa
  surrogate in this beam, not a fault of the run.

## Where to read it in the output

- What Zemax read, and the surfaces it traced (the box is surface 5): `as_exported/system.json`,
  `as_exported/prescription.txt`, `as_exported/surfaces.csv`.
- The file Zemax was given, as Zemax saved it: `as_exported/saved_by_zemax.zmx`.
- Rays, spots, wavefront, Strehl and MTF: `as_exported/field_*_deg/`, `rms_spot_vs_field.txt`,
  `strehl_vs_field_curves.csv`, `fields.csv`.

## Relative illumination ([evaluation #194](https://github.com/raycrafter-optical-design/evaluation/issues/194))

Added to the run that exists: `uv run make_zemax_reference.py cousa_with_paraxial_scan_engine --only relative_illumination`
(`Zemax_reference_output/relative_illumination/`; `zemax_relative_illumination.py`). Run on 2026-12-25; the result is at the
end. It is not scored.

**Question.** Zemax's Image Simulation of the chessboard is flat to the corner here (every white square at the same grey level,
of 29, so to about 3 %), with its relative illumination switched on. RayCrafter's (since raycrafter #582) falls to 0.987 at the
corner square, 6.6 degrees: cos^4 for a flat chart, less what the distortion gives back. Which rule does Zemax follow?

**Predictions at 7.5 degrees, relative to the axis**, from Zemax's own committed rays:

| Rule | 7.5 deg |
|---|---|
| **A.** The solid angle the beam fills at the image (`rays_at_image.csv`: the area of its direction cosines) | **1.008** |
| **B.** The light through, over the image area it covers (chief rays of `field_scan.csv`), as RayCrafter | **0.982** |
| **C.** cos^4 alone | 0.966 |

A and B are equal for real lenses. They differ here because the scan engine's two lenses are ideal (Paraxial) surfaces,
which map tangents of angles and do not keep the light's solid angle times area. A is the likelier: on `twinkle_collection`
Zemax's printed relative illumination is exactly 1 / (its Effective F/#)^2, a solid angle at the image.

**A usable run:** `status` empty or "Okay" and nothing in `failed` in `relative_illumination_run.json`, and the curves at 100 and
200 rays across within 0.005 of each other at the angles read. The 50-ray curve is only the density known to run: Zemax's count of
rays makes it uneven by about 0.01 (twinkle_collection), too coarse to judge by. If Zemax refuses 200, that one fails alone; then
read the 100 curve, averaged over a degree. Zemax scales its curve to its largest value: divide by its value on the axis (`Rel. Ill`
against `Y Field` in `ray_density_200_curves.csv`). The beam is Gaussian in the file (apodization factor 1), which the numbers above
leave out: it moves them by 0.001 at most.

**Within 0.008 of A:** Zemax's flat picture is its own rule applied to ideal lenses, not a fault of RayCrafter's: #194's remainder
here is `Explained`. **Within 0.008 of B:** Zemax agrees with RayCrafter, and its flat picture is only its 29 grey levels: also
explained. **Near C, or anything else:** neither rule; #194 stays `Explore further` with the curve as evidence.

**Result, Zemax's run of 2026-12-25: A.** No failed step, status "Okay" (empty). Zemax's relative illumination *rises*
to 1.008 at 7.5 degrees (A 1.008, B 0.982), and is 1.006 at the corner square, 6.6 degrees (B 0.986). So Zemax's flat picture is its
own solid-angle rule applied to ideal lenses, and RayCrafter's 0.987 is the light per image area: a difference of definition that
real lenses do not show (`FTH100-1064`: the two agree within 0.0008 up to 16 degrees).

**The three densities say nothing about convergence.** Zemax held 50, 100 and 200 (read back), yet the three curves are
identical to the last digit, as on `FTH100-1064`, where the pupil is cut at 20 degrees and
a finer grid must change them: the analysis does
not use the setting as it is given here. The rule "100 and 200 within 0.005" is therefore met but is no evidence. What stands
in for it: the curve is smooth (second differences under 1e-5) and equals A, worked out from Zemax's rays alone.
