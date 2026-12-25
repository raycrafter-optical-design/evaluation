# Zemax analyses: scan lens D of the tolerance analysis

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-25 (10:42): see "Result of the run". The project is written by
`evaluation_tools/from_raycrafter/tolerancing_designs.py` (`write_scan_lens_d`), as RayCrafter's
`tests/scan_lenses.py` builds `DESIGN_D`.

## The design

Scan lens D of [raycrafter #252](https://github.com/raycrafter-optical-design/raycrafter/issues/252):
five Thorlabs lenses (ACN254-040-A, ACT508-400-C, AC300-100-B flipped, AC508-150-B flipped,
LA5215), the scanner (the source plane, which is the stop) 18 mm in front of the first, a 5.5 mm
beam at 0, 5.5 and 11 degrees and 920 nm, the image where RayCrafter's autofocus puts the axis's
focus. RayCrafter: f = 75.08 mm, f/13.65; RMS wavefront 0.0054, 0.0089 and 0.0107 waves (Strehl
ratio 0.999, 0.997 and 0.996).

**Why this one:** the design RayCrafter's tolerance analysis was first tried on, with five lenses
whose errors cost very different amounts; a well-corrected lens, so small changes of the
wavefront show.

## What is run

`as_exported`: the standard set on `tolerancing_scan_lens_D.zmx` exactly as RayCrafter exported it,
at its own fields (as `250mm_TL_achro_obj_at_infinity/zemax_analyses.md` lists them). The run
refuses to start unless the file fits `zmx_export.json`. Then `tolerancing` (below), in the same
run.

## Suggested tolerances

The site's own (`pages/tolerances.py`), as for every design made in RayCrafter.

## Tolerancing builds, one error at a time

([raycrafter #257](https://github.com/raycrafter-optical-design/raycrafter/issues/257), stage A; `tolerancing`, added to a run with `--only tolerancing` or with the first run.) Each file in `tolerancing/` is this design's export with one build error of RayCrafter's tolerance set written in, at + and - its tolerance (`tolerancing/errors.json`; written by `evaluation_tools/from_raycrafter/tolerancing_designs.py` from Zemax's conventions, not by RayCrafter). On each, Zemax checks the status is Okay, runs Quick Focus on the RMS wavefront, adds a field at the farthest diagonal (RayCrafter's diagonals are at the largest angle to the axis, so a little past the largest field in x and y angle), reads the chief rays, and reads the RMS wavefront from the centroid (RWCE) at RayCrafter's 13 field points (`fields_deg` in the settings) with the image moved 0.04 mm at a time over 0.4 mm either way.

**Predictions** (RayCrafter's `evaluate_errors`, refocus alone; all 13 fields in `tolerancing/raycrafter_predictions.json`): the refocus, the RMS wavefront on the axis and the largest over the fields, at the refocused plane.

| File | Error | Refocus (mm) | RMS on axis (waves) | Largest RMS (waves) |
|---|---|---|---|---|
| `tolerancing_scan_lens_D.zmx` | none (the design) | -0.01540 | 0.00346 | 0.00971 |
| `tolerancing/lens1_decentre_y_plus.zmx` | ACN254-040-A: decentre_y_mm +0.05 | -0.00221 | 0.00508 | 0.02012 |
| `tolerancing/lens1_decentre_y_minus.zmx` | ACN254-040-A: decentre_y_mm -0.05 | -0.00221 | 0.00508 | 0.02012 |
| `tolerancing/lens1_tilt_x_plus.zmx` | ACN254-040-A: tilt_x_deg +0.05 | +0.01094 | 0.00733 | 0.01697 |
| `tolerancing/lens1_tilt_x_minus.zmx` | ACN254-040-A: tilt_x_deg -0.05 | +0.01094 | 0.00733 | 0.01697 |
| `tolerancing/lens1_wedge_x_plus.zmx` | ACN254-040-A: wedge_x_deg +0.05 | +0.01895 | 0.00894 | 0.01846 |
| `tolerancing/lens1_wedge_x_minus.zmx` | ACN254-040-A: wedge_x_deg -0.05 | +0.01895 | 0.00894 | 0.01846 |
| `tolerancing/lens1_gap_plus.zmx` | ACN254-040-A: gap_mm +0.05 | -0.17254 | 0.00547 | 0.01286 |
| `tolerancing/lens1_gap_minus.zmx` | ACN254-040-A: gap_mm -0.05 | +0.15676 | 0.00340 | 0.00883 |
| `tolerancing/lens1_centre_thickness_plus.zmx` | ACN254-040-A: centre_thickness_mm +0.2 | -0.37970 | 0.00950 | 0.01601 |
| `tolerancing/lens1_centre_thickness_minus.zmx` | ACN254-040-A: centre_thickness_mm -0.2 | +0.37492 | 0.00395 | 0.00888 |
| `tolerancing/lens1_focal_length_plus.zmx` | ACN254-040-A: focal_length_percent +1 | -1.27726 | 0.02939 | 0.03308 |
| `tolerancing/lens1_focal_length_minus.zmx` | ACN254-040-A: focal_length_percent -1 | +1.31800 | 0.02062 | 0.02062 |
| `tolerancing/lens2_decentre_y_plus.zmx` | ACT508-400-C: decentre_y_mm +0.05 | -0.01304 | 0.00365 | 0.01137 |
| `tolerancing/lens2_decentre_y_minus.zmx` | ACT508-400-C: decentre_y_mm -0.05 | -0.01304 | 0.00365 | 0.01137 |
| `tolerancing/lens2_tilt_x_plus.zmx` | ACT508-400-C: tilt_x_deg +0.05 | -0.00774 | 0.00423 | 0.01141 |
| `tolerancing/lens2_tilt_x_minus.zmx` | ACT508-400-C: tilt_x_deg -0.05 | -0.00774 | 0.00423 | 0.01141 |
| `tolerancing/lens2_wedge_x_plus.zmx` | ACT508-400-C: wedge_x_deg +0.05 | -0.00356 | 0.00487 | 0.01467 |
| `tolerancing/lens2_wedge_x_minus.zmx` | ACT508-400-C: wedge_x_deg -0.05 | -0.00356 | 0.00487 | 0.01467 |
| `tolerancing/lens2_gap_plus.zmx` | ACT508-400-C: gap_mm +0.05 | -0.13211 | 0.00626 | 0.01347 |
| `tolerancing/lens2_gap_minus.zmx` | ACT508-400-C: gap_mm -0.05 | +0.11817 | 0.00332 | 0.00879 |
| `tolerancing/lens2_centre_thickness_plus.zmx` | ACT508-400-C: centre_thickness_mm +0.2 | -0.28038 | 0.01681 | 0.02129 |
| `tolerancing/lens2_centre_thickness_minus.zmx` | ACT508-400-C: centre_thickness_mm -0.2 | +0.28316 | 0.00840 | 0.01095 |
| `tolerancing/lens2_focal_length_plus.zmx` | ACT508-400-C: focal_length_percent +1 | +0.15040 | 0.00352 | 0.01008 |
| `tolerancing/lens2_focal_length_minus.zmx` | ACT508-400-C: focal_length_percent -1 | -0.18575 | 0.00332 | 0.00950 |
| `tolerancing/lens3_decentre_y_plus.zmx` | AC300-100-B: decentre_y_mm +0.05 | +0.00131 | 0.00564 | 0.02271 |
| `tolerancing/lens3_decentre_y_minus.zmx` | AC300-100-B: decentre_y_mm -0.05 | +0.00131 | 0.00564 | 0.02271 |
| `tolerancing/lens3_tilt_x_plus.zmx` | AC300-100-B: tilt_x_deg +0.05 | +0.00000 | 0.00541 | 0.01311 |
| `tolerancing/lens3_tilt_x_minus.zmx` | AC300-100-B: tilt_x_deg -0.05 | +0.00000 | 0.00541 | 0.01311 |
| `tolerancing/lens3_wedge_x_plus.zmx` | AC300-100-B: wedge_x_deg +0.05 | -0.00562 | 0.00455 | 0.01408 |
| `tolerancing/lens3_wedge_x_minus.zmx` | AC300-100-B: wedge_x_deg -0.05 | -0.00562 | 0.00455 | 0.01408 |
| `tolerancing/lens3_gap_plus.zmx` | AC300-100-B: gap_mm +0.05 | -0.02785 | 0.00350 | 0.00961 |
| `tolerancing/lens3_gap_minus.zmx` | AC300-100-B: gap_mm -0.05 | -0.00309 | 0.00342 | 0.00983 |
| `tolerancing/lens3_centre_thickness_plus.zmx` | AC300-100-B: centre_thickness_mm +0.2 | -0.31082 | 0.01596 | 0.02071 |
| `tolerancing/lens3_centre_thickness_minus.zmx` | AC300-100-B: centre_thickness_mm -0.2 | +0.31313 | 0.00777 | 0.01064 |
| `tolerancing/lens3_focal_length_plus.zmx` | AC300-100-B: focal_length_percent +1 | +1.12436 | 0.03966 | 0.03966 |
| `tolerancing/lens3_focal_length_minus.zmx` | AC300-100-B: focal_length_percent -1 | -1.11663 | 0.05261 | 0.05269 |
| `tolerancing/lens4_decentre_y_plus.zmx` | AC508-150-B: decentre_y_mm +0.05 | -0.00631 | 0.00443 | 0.01130 |
| `tolerancing/lens4_decentre_y_minus.zmx` | AC508-150-B: decentre_y_mm -0.05 | -0.00631 | 0.00443 | 0.01130 |
| `tolerancing/lens4_tilt_x_plus.zmx` | AC508-150-B: tilt_x_deg +0.05 | -0.01425 | 0.00355 | 0.01116 |
| `tolerancing/lens4_tilt_x_minus.zmx` | AC508-150-B: tilt_x_deg -0.05 | -0.01425 | 0.00355 | 0.01116 |
| `tolerancing/lens4_wedge_x_plus.zmx` | AC508-150-B: wedge_x_deg +0.05 | +0.00000 | 0.00543 | 0.01198 |
| `tolerancing/lens4_wedge_x_minus.zmx` | AC508-150-B: wedge_x_deg -0.05 | +0.00000 | 0.00543 | 0.01198 |
| `tolerancing/lens4_gap_plus.zmx` | AC508-150-B: gap_mm +0.05 | -0.01872 | 0.00349 | 0.00965 |
| `tolerancing/lens4_gap_minus.zmx` | AC508-150-B: gap_mm -0.05 | -0.01212 | 0.00343 | 0.00978 |
| `tolerancing/lens4_centre_thickness_plus.zmx` | AC508-150-B: centre_thickness_mm +0.2 | -0.02050 | 0.00353 | 0.00957 |
| `tolerancing/lens4_centre_thickness_minus.zmx` | AC508-150-B: centre_thickness_mm -0.2 | -0.01060 | 0.00339 | 0.00988 |
| `tolerancing/lens4_focal_length_plus.zmx` | AC508-150-B: focal_length_percent +1 | +0.86087 | 0.01037 | 0.01221 |
| `tolerancing/lens4_focal_length_minus.zmx` | AC508-150-B: focal_length_percent -1 | -0.86747 | 0.01912 | 0.02394 |
| `tolerancing/lens5_decentre_y_plus.zmx` | LA5215: decentre_y_mm +0.05 | -0.00547 | 0.00454 | 0.01190 |
| `tolerancing/lens5_decentre_y_minus.zmx` | LA5215: decentre_y_mm -0.05 | -0.00547 | 0.00454 | 0.01190 |
| `tolerancing/lens5_tilt_x_plus.zmx` | LA5215: tilt_x_deg +0.05 | -0.00926 | 0.00404 | 0.01192 |
| `tolerancing/lens5_tilt_x_minus.zmx` | LA5215: tilt_x_deg -0.05 | -0.00926 | 0.00404 | 0.01192 |
| `tolerancing/lens5_wedge_x_plus.zmx` | LA5215: wedge_x_deg +0.05 | -0.01454 | 0.00353 | 0.00984 |
| `tolerancing/lens5_wedge_x_minus.zmx` | LA5215: wedge_x_deg -0.05 | -0.01454 | 0.00353 | 0.00984 |
| `tolerancing/lens5_centre_thickness_plus.zmx` | LA5215: centre_thickness_mm +0.1 | -0.08534 | 0.00346 | 0.00971 |
| `tolerancing/lens5_centre_thickness_minus.zmx` | LA5215: centre_thickness_mm -0.1 | +0.05455 | 0.00346 | 0.00971 |
| `tolerancing/lens5_focal_length_plus.zmx` | LA5215: focal_length_percent +1 | +0.86339 | 0.01951 | 0.02298 |
| `tolerancing/lens5_focal_length_minus.zmx` | LA5215: focal_length_percent -1 | -0.86452 | 0.01093 | 0.01271 |

**Pass** (`pages/tolerancing_section.py`, the site's own tolerances): each field's RMS wavefront, Zemax's read off its curve at RayCrafter's refocused plane, a Match on `RMS_WAVEFRONT` (within 1e-3 waves); the refocus, where the largest of Zemax's curves is least, a Match on `BEST_FOCUS` (within the larger of 1e-4 mm and a hundredth of the depth of focus: 0.87 um on the achromat). RayCrafter stops refocusing within 1e-3 mm, so the refocus compared is its own run on to 1e-5 mm (`refocus_fine_mm` in the predictions). A dry run with RayCrafter's own RMS wavefront through focus in place of Zemax's (each build's image moved and traced again, about where Quick Focus would put it) matches on every row: within 4e-7 waves, and the refocus within 1.2e-4 mm (7e-4 mm with RayCrafter's refocus as it stops). On the design's own file, every point at the largest angle to the axis must have its chief ray as high on the image as the file's largest field (to 1e-6 of it), or the rows are one Fail: the points are not RayCrafter's.

**Other outcomes:** the design's own file off, but its builds' changes from it right: the standard set's wavefront, not the builds. One kind of error off on every lens: that error is written differently in the two (its convention in `perturbed_designs.with_errors`, or RayCrafter's `perturbation`). The RMS right but the refocus off: the refocus criterion (RayCrafter's minimax of the 13 fields), not the builds. A file Zemax calls not Okay is a failed step: a fault in the request.

## Result of the run (2026-12-25, 10:42, OpticStudio 24.1.3)

No step failed and `run.json` has no warning. **Pass, on all 59 files**, each Okay as loaded
and after refocusing. The largest differences, over the 13 fields and every build of a kind:

| Error | Files | RMS wavefront per field (waves) | Refocus (mm) |
|---|---|---|---|
| none (the design) | 1 | 3.0e-8 | 1.4e-6 |
| decentre | 10 | 1.4e-7 | 1.9e-5 |
| tilt | 10 | 1.2e-7 | 4.1e-5 |
| wedge | 10 | 1.6e-7 | 1.9e-5 |
| gap | 8 | 6.3e-8 | 1.8e-5 |
| centre thickness | 10 | 9.0e-8 | 2.5e-5 |
| focal length | 10 | 8.5e-8 | 5.2e-5 |

The refocus is against RayCrafter's own run on to 1e-5 mm; as RayCrafter stops, it is up to 3.5e-4 mm
from Zemax's. The field check holds to 5e-16. Every row of the standard set matches too.
