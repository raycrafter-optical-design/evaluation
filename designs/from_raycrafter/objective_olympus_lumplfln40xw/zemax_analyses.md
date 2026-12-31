# Zemax analyses: Olympus LUMPLFLN40XW (JP H08-292374, example 1) at infinity, object in water

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

`objective_olympus_lumplfln40xw.raycrafter` is RayCrafter's Other catalogue part `OLYMPUS-LUMPLFLN40XW-JPH08292374-EX1` ("Olympus 40x 0.8W Ex1", from
JP H08-292374 A, example 1, lens-vault `raw_data/patent_objectives/`; RayCrafter #318), placed as it comes,
front vertex at z = 100 mm. The object is 3.3 mm in front of it (the patent's working distance),
in the patent's model water (n_d 1.33304, V_d 55.79: the source medium, a custom
model glass), at heights 0.0, 0.165, 0.33 mm (the catalogue file's own fields), 520 nm. The stop is the
part's own back aperture, Ø 7.2 mm at the rear vertex; the fields fill it (Float By Stop
Size in the file, ray aiming real). The light leaves collimated, so RayCrafter ticks "Afocal Image
Space"; the image plane is 10 mm behind the rear vertex, where it does not matter.

Glasses (OHARA on the GCAT line): Ohara S-BSL7, S-YGH52, S-FPL51, S-FPL53, S-TIM8, S-TIL25 and the legacy Ohara SSL2, BSL21. SSL2 and BSL21 are legacy Ohara names: if this PC's catalogues lack one, the run stops at once for this design with "Zemax has no data for", and the other designs still run. Send that message.

Made with RayCrafter's `Bench` at the pinned commit: `add_lens("OLYMPUS-LUMPLFLN40XW-JPH08292374-EX1", 100, vendor="Other")`,
`set_finite_object()`, `set_source_medium(refractive_index=1.33304, abbe_number=55.79, line="d")`,
`set_source_z(96.70)`, the three fields at 520 nm, `set_fields_fill_stop(True)`, `set_image_z(rear vertex + 10)`.

## What is tested (2p_tissue_phantom #3, RayCrafter #318)

The standard reference set of a patent objective used for collection: prescription and glass
indices, chief and marginal rays, spot and RMS spot against field, footprints, field curvature
and distortion on the leaving angles, Strehl ratio and RMS wavefront against field, all with the
object in water and the image at infinity.

**Expected (RayCrafter, pinned commit):** EFL 4.4969 mm; the on-axis beam leaves Ø 7.2 mm
(object-space NA 0.801 in water; the patent states 0.8).
On axis RayCrafter gives about 0.05 waves RMS. Off-axis rays are cut by the lens apertures (RayCrafter #318's derived clear apertures), so
`surfaces.csv` should show vignetting at the outer fields.

## What is run

One system, `as_exported`: `objective_olympus_lumplfln40xw.zmx` exactly as RayCrafter exported it, at its own fields, with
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
collection) and surface 19 (the rear lens face, just before the back aperture), all
fields, the primary wavelength: `as_exported/footprint_surface_<n>.txt` and the rim rays traced to
each (`footprint_rim_rays_surface_<n>.csv`), compared with RayCrafter's `Bench.footprint_diagram`
(element 0, surfaces 0 and 18).

## Sampling

On-axis and off-axis wavefronts are under a wave (RayCrafter), so the sampling of
`objective_at_infinity_AC254-050-A` is kept: FFT 256 x 256, Huygens 128 x 128. Zeros for the MTF
and Huygens image ask Zemax for its own range, as its units change when the image space is afocal.

## Left out, and why

- **Chromatic analyses:** one wavelength (520 nm, the catalogue file's).
- **A cover glass:** the patent design has none.
- **Coatings and transmission:** the export has no coatings.

## RMS by a rectangular array, not Gaussian quadrature ([evaluation #294](https://github.com/raycrafter-optical-design/evaluation/issues/294))

`sampling.rms_method` is `RectArray` (was `GaussQuad`), as for `objective_olympus_xlumplfln20xw`: Zemax's quadrature
traces rays this file's hemispherical second surface cannot take (60 rays with `ErrorCode` 2 in the earlier run), so
the `RMSField` steps aborted. Expected: they now give a curve over the whole field with no abort message and no failed
step in `run.json`; if one still aborts, the three names go under `sampling.skip` with #294 as the reason.

**Not yet run with these settings.**

## RMS against field: skipped (#294, 2026-12-24)

`rms_method: RectArray` (the #294 proposal) made Zemax hang in `as_exported/rms_spot_vs_field` on objective_olympus_lumplfln40xw (Rob's run of 2026-12-24, stopped after about 45 minutes). The three RMSField steps (`rms_spot_vs_field`, `rms_wavefront_vs_field`, `strehl_vs_field`) are therefore skipped, #294's fallback: Zemax's Gaussian quadrature aborts on this file because rays beyond Hy ≈ 0.35 miss surface 2, and the rectangular array does not finish. RMS against field can be scored from Zemax's field scan up to 0.231 mm (Hy 0.35), as for FTH100-1064 (follow-up, #294). Skipping steps does not supersede the run.

## RMS against field: it was slow, not hung (#294, run of 2026-12-24 to 2026-12-30)

A `RectArray` run started on 2026-12-24 was left to go on, and finished on 2026-12-30 with no failed step and no abort message (`run.log`). Each of the three RMSField steps took about 3.5 hours, and RMS spot against focus nearly five days. That run is the reference. Its RMS wavefront against field is 0.0479, 0.0854 and 0.2743 waves at 0, 0.165 and 0.33 mm, as RayCrafter's at those fields. `sampling.rms_method` is `RectArray` again, as this run used, so the design is not pending. All four steps are under `sampling.skip`, because of the time they would take a later run.
