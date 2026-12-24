# Zemax analyses: Olympus XLUMPLFLN 20XW (US 6,501,603, embodiment 4) at infinity, object in water

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run 2026-12-24 (the settings of the investigate round, at the end).

## The design

`objective_olympus_xlumplfln20xw.raycrafter` is RayCrafter's Other catalogue part `OLYMPUS-XLUMPLFLN20XW-US6501603-EMB4` ("Olympus 20x 0.94W", from
US 6,501,603 B2, embodiment 4, lens-vault `raw_data/patent_objectives/`; RayCrafter #318), placed as it comes,
front vertex at z = 100 mm. The object is 2.05 mm in front of it (the patent's working distance),
in the patent's model water (n_d 1.333, V_d 55.79: the source medium, a custom
model glass), at heights 0.0, 0.33, 0.66 mm (the catalogue file's own fields), 520 nm. The stop is the
part's own back aperture, Ø 17.1 mm at the rear vertex; the fields fill it (Float By Stop
Size in the file, ray aiming real). The light leaves collimated, so RayCrafter ticks "Afocal Image
Space"; the image plane is 10 mm behind the rear vertex, where it does not matter.

Glasses (SCHOTT OHARA on the GCAT line): Schott LITHOSIL-Q; Ohara S-YGH51, S-FPL51Y, S-BSL7 and the legacy Ohara SSL2, FPL53, BPM4, PBM2Y. SSL2, FPL53, BPM4 and PBM2Y are legacy Ohara names: if this PC's catalogues lack one, the run stops at once for this design with "Zemax has no data for", and the other designs still run. Send that message.

Made with RayCrafter's `Bench` at the pinned commit: `add_lens("OLYMPUS-XLUMPLFLN20XW-US6501603-EMB4", 100, vendor="Other")`,
`set_finite_object()`, `set_source_medium(refractive_index=1.333, abbe_number=55.79, line="d")`,
`set_source_z(97.95)`, the three fields at 520 nm, `set_fields_fill_stop(True)`, `set_image_z(rear vertex + 10)`.

## What is tested (2p_tissue_phantom #3, RayCrafter #318)

The standard reference set of a patent objective used for collection: prescription and glass
indices, chief and marginal rays, spot and RMS spot against field, footprints, field curvature
and distortion on the leaving angles, Strehl ratio and RMS wavefront against field, all with the
object in water and the image at infinity.

**Expected (RayCrafter, pinned commit):** EFL 8.9998 mm; the on-axis beam leaves Ø 17.1 mm
(object-space NA 0.950 in water; the patent states 0.94).
At the printed WD the on-axis RMS wavefront is about 0.18 waves (best focus is 0.8 µm nearer); RayCrafter and Zemax should agree on it, not on zero. Off-axis rays are cut by the lens apertures (RayCrafter #318's derived clear apertures), so
`surfaces.csv` should show vignetting at the outer fields.

## What is run

One system, `as_exported`: `objective_olympus_xlumplfln20xw.zmx` exactly as RayCrafter exported it, at its own fields, with
the same analyses as the other afocal designs (`keplerian_telescope_no_eye/zemax_analyses.md`):
`system.json`, `prescription.txt`, `glass_indices.csv`, `fields.csv`, `rays_at_image.csv`,
`surfaces.csv`, field curvature and distortion (f-tan, f-theta, grid), RMS spot, RMS wavefront and
Strehl ratio against field, RMS spot against focus, Seidel, and per field the spot, ray and OPD
fans, wavefront map with Zernikes, FFT MTF and Huygens PSF. Run `--list` to see it.

## Look at first

`afocal_image_space` in `system.json` must be true; the object surface's glass must be the model
water above (surface 0 in `glass_indices.csv`). The run refuses to start unless the file fits
`zmx_export.json`.

## Footprint diagram ([raycrafter #238](https://github.com/raycrafter-optical-design/raycrafter/issues/238))

At surface 1 (the front face, in the water: on these designs the front lens limits off-axis
collection) and surface 26 (the rear lens face, just before the back aperture), all
fields, the primary wavelength: `as_exported/footprint_surface_<n>.txt` and the rim rays traced to
each (`footprint_rim_rays_surface_<n>.csv`), compared with RayCrafter's `Bench.footprint_diagram`
(element 0, surfaces 0 and 25).

## Sampling

On-axis and off-axis wavefronts are under a wave (RayCrafter), so the sampling of
`objective_at_infinity_AC254-050-A` is kept: FFT 256 x 256, Huygens 128 x 128. Zeros for the MTF
and Huygens image ask Zemax for its own range, as its units change when the image space is afocal.

## Left out, and why

- **Chromatic analyses:** one wavelength (520 nm, the catalogue file's).
- **A cover glass:** the patent design has none.
- **Coatings and transmission:** the export has no coatings.

## Settings asked for in the investigate round ([evaluation #287](https://github.com/raycrafter-optical-design/evaluation/issues/287))

The Huygens PSF is asked for on a 256 x 256 pupil (was 128 x 128), the image settings unchanged ([evaluation #287](https://github.com/raycrafter-optical-design/evaluation/issues/287)). [evaluation #287](https://github.com/raycrafter-optical-design/evaluation/issues/287) also
suggests 1024 x 1024, but a run has one value; 256 is the sharper test, as the rule's two predictions differ most there.

Prediction (on axis): **0.2444 at S_256**, 0.2366 at S_1024, converged 0.2341. If S_256 gives about 0.236 instead, Zemax's
Huygens is converged there, the rule (its 1/63 pupil grid with the outer half spacing left out) is wrong and the
investigation reopens. RayCrafter's 0.23408 stands either way.

**Run 2026-12-24 17:59.** Three as_exported RMSField steps failed ("Computation aborted; invalid results!"), as in every earlier run of this design. Zemax's on-axis Huygens Strehl ratio on a 256 x 256 pupil is **0.244**, against 0.254 at 128 x 128 and the **0.2444** predicted
by the rule (its 1/63 pupil grid with the outer half spacing left out; a test the rule was not fitted to); 0.236 would have meant Zemax's Huygens was converged and the rule wrong. RayCrafter's 0.2341 stands, now 0.0099 below Zemax's (was 0.0199) ([evaluation #287](https://github.com/raycrafter-optical-design/evaluation/issues/287)). The row stays Partial.

## RMS by a rectangular array, not Gaussian quadrature ([evaluation #294](https://github.com/raycrafter-optical-design/evaluation/issues/294))

`sampling.rms_method` is `RectArray` (was Zemax's Gaussian quadrature, `GaussQuad`) for every RMS analysis. Quadrature
traces the whole pupil including the stopped rays, and above Hy 0.35 some rays miss surface 2 (`ErrorCode` 2): the
operand is then exactly 0 and the three `RMSField` steps abort ("Computation aborted; invalid results!").

Expected: the `RMSField` files hold a curve from 0 to 0.66 mm with no abort message and `run.json` has no failed step;
the RMS spot is near the Spot Diagram's 72 / 56 / 80 urad at 0 / 0.33 / 0.66 mm, with no jump to 0.6 mrad near
0.23 mm; the on-axis RMS wavefront is about 0.18 waves (0.1818). If it still aborts, the failure is in aiming the
rays that cannot be traced, not in the quadrature: the three names go under `sampling.skip`, with #294 as the reason.

**Not yet run with these settings.**

## RMS against field: skipped (#294, 2026-12-24)

`rms_method: RectArray` (the #294 proposal) made Zemax hang in `as_exported/rms_spot_vs_field` on objective_olympus_lumplfln40xw (Rob's run of 2026-12-24, stopped after about 45 minutes). The three RMSField steps (`rms_spot_vs_field`, `rms_wavefront_vs_field`, `strehl_vs_field`) are therefore skipped, #294's fallback: Zemax's Gaussian quadrature aborts on this file because rays beyond Hy ≈ 0.35 miss surface 2, and the rectangular array does not finish. RMS against field can be scored from Zemax's field scan up to 0.231 mm (Hy 0.35), as for FTH100-1064 (follow-up, #294). Skipping steps does not supersede the run.
