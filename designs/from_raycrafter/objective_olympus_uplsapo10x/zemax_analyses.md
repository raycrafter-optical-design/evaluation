# Zemax analyses: Olympus UPLSAPO10X (US 7,158,310, embodiment 4) at infinity, dry, with its cover glass

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

`objective_olympus_uplsapo10x.raycrafter` is RayCrafter's Other catalogue part
`OLYMPUS-UPLSAPO10X-US7158310-EMB4` ("Olympus 10x 0.4 Emb4", Olympus US 7,158,310 B2 embodiment 4,
lens-vault `raw_data/patent_objectives/olympus_uplsapo10x/`; the product match is inferred, not
confirmed), placed as it comes, front vertex at z = 100 mm. **It is dry**: the object is in **air**.

The patent's design includes a 0.17 mm cover glass (n_d 1.521, V_d 56.02), and its working distance,
3.8 mm, is the air gap from the glass's front face to the first vertex. The part's file has no cover
glass, so the bench adds it as a flat window (a custom model glass, 25 mm across) 3.8 mm in front of the
first vertex, with the object point on the window's front face (a micrometre in front of it, so
that the object is strictly in front of the first element). The design is corrected for this glass. Object heights are 0.0, 0.6625 and 1.325 mm (the patent's field number
26.5 divided by the 10x and by two: the last fills the field) at 520 nm, object-space NA 0.4. The
stop is the part's own back aperture, O14.4 mm at the rear vertex; the fields fill it (Float By Stop
Size in the file, ray aiming real). The light leaves collimated, so RayCrafter ticks "Afocal Image
Space"; the image plane is 10 mm behind the rear vertex, where it does not matter.

Wavelength: 520 nm, as for the water objectives (the catalogue file's, and the one the phantom
work uses). Glasses (GCAT OHARA SUMITA SCHOTT): Ohara S-NBH52, S-FPL51, S-FPL53, S-FSL5, Sumita
K-GFK70 and Schott N-KZFS2. Some of these names may be missing from this PC's catalogues: if the run
stops at once with "Zemax has no data for", send that message.

Made with RayCrafter's `Bench`: `add_lens("OLYMPUS-UPLSAPO10X-US7158310-EMB4", 100, vendor="Other")`,
`add_window(front_z_mm=96.03, diameter_mm=25, thickness_mm=0.17, refractive_index=1.521,
abbe_number=56.02)`, `set_finite_object()`, the source a micrometre before the window, the three
fields at 520 nm, NA 0.4, `set_stop(1)`, `set_fields_fill_stop(True)`, `set_image_z(rear vertex + 10)`.

## What is tested (2p_tissue_phantom #2, RayCrafter #318)

The standard reference set, as for the three water objectives, for a **dry** objective: the dry
reference beside the water ones. Prescription and glass indices, chief and marginal rays, spots and
RMS spot against field, footprints, field curvature and distortion on the leaving angles, Strehl
ratio and RMS wavefront against field, with the object in air behind a cover glass and the image at
infinity.

**Expected (RayCrafter, pinned commit):** EFL about 17.99 mm; the on-axis beam leaves O14.4 mm
(object-space NA 0.4); about 0.04 waves RMS on axis at the stated working distance (2p_tissue_phantom's
check). Off-axis rays are cut by the derived clear apertures.

## What is run

One system, `as_exported`: `objective_olympus_uplsapo10x.zmx` exactly as RayCrafter exported it, at its
own fields, with the same analyses as the other afocal designs
(`keplerian_telescope_no_eye/zemax_analyses.md`). Run `--list` to see it.

## Look at first

`afocal_image_space` in `system.json` must be true; surface 1's glass is the model glass
(n_d 1.521, V_d 56.02) and surface 0 is air. The run refuses to start unless the file fits
`zmx_export.json`.

## Footprint diagram ([raycrafter #238](https://github.com/raycrafter-optical-design/raycrafter/issues/238))

At surface 1 (the cover glass's front face), surface 3 (the first lens face) and surface 17 (the
rear lens face, just before the back aperture), all fields, the primary wavelength:
`as_exported/footprint_surface_<n>.txt` and the rim rays traced to each
(`footprint_rim_rays_surface_<n>.csv`), compared with RayCrafter's `Bench.footprint_diagram`
(element 0, surface 0; element 1, surfaces 0 and 14).

## Sampling

As the 40x water objective: FFT 256 x 256, Huygens 128 x 128. Zeros for the MTF and Huygens image
ask Zemax for its own range, as its units change when the image space is afocal.

## Left out, and why

- **Chromatic analyses:** one wavelength (520 nm).
- **The cover glass's exact glass:** a model glass of the patent's n_d and V_d.
- **Coatings and transmission:** the export has no coatings.
