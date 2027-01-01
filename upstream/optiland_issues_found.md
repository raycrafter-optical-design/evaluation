# optiland issues found while importing `20260930 SMOD4.5_54SL_250TL.ZMX`

- **optiland version:** 0.6.3 (installed from PyPI via `uv add optiland`, Python 3.15, macOS arm64, numpy backend)
- **Test system:** galvo scan system, 4.5 mm EPD, stop at the galvo.
  - Scan lens: AC508-075-B + LE1015-B, about 54 mm.
  - PBS255 cube.
  - Tube lens: 2 × ACT508-500-B, about 250 mm.
  - 45° fold mirror (`COORDBRK` / `MIRROR` / `COORDBRK`, then negative thicknesses).
  - Objective: Zemax `PARAXIAL` surface, f = 12.5 mm, at the back aperture.
  - Image plane at the back focal plane.
  - Fields 0–10° (angle, y only). Wavelengths 0.94, 0.85 (primary) and 1.10 µm.
- **Working code / workarounds:** `evaluation_tools/from_zemax/load_system.py` (on 0.7.0 no patch of Optiland is left there; `zemax_text.py` still writes a galvo configuration and its pickups into the text). SMOD4.5 analysis script: `evaluation_tools/from_zemax/analyze_smod45.py`.

- **Checked again 2026-12-25:** every `repro_*.py` here, on 0.7.1 (our pin, the latest release) and on `master` 2c59d383. Those marked released behave as fixed on 0.7.1; 3, 29, 30, 35, 44 and 53 are fixed on `master` only. All the others give the same result on both.

**Reference numbers from Zemax:**

- Image semi-diameter is 0.4751 mm, from `DIAM` on the last surface. That includes the marginal rays, so it's an upper bound for the chief ray.
- Expected chief-ray image height at 10° is f_obj · tan(10° · 54/250) ≈ 0.472 mm.

Each entry is tracked by an issue labelled [`Upstream`](https://github.com/raycrafter-optical-design/evaluation/issues?q=label%3AUpstream), which says what is patched and why, and what to do upstream; what to do at a new Optiland release is in [`FILING.md`](FILING.md) ("After filing"). Entry 13 needs no issue of its own (fixed on main, nothing patched).

**Status legend:**

- **CONFIRMED:** reproduced, cause located in source.
- **CONFIRMED (cause not located):** reproduced, root cause not yet found.
- **SUSPECTED:** read in source, not yet tested.

---

## 1. `ThinLensInteractionModel` reverses rays travelling in −z (after a mirror) — CONFIRMED; real rays fixed in 0.7.0, local patch removed

**Tracked in:** [#21](https://github.com/raycrafter-optical-design/evaluation/issues/21)

**Upstream:** commit [a9e544a2](https://github.com/optiland/optiland/commit/a9e544a2e058f1c1b64606e9ce90e6dc103efee1) (#1109, whose PR page is gone; fixed for real rays, released in 0.7.0), [#1210](https://github.com/optiland/optiland/issues/1210) (paraxial path; closed 2026-12-29).

**0.7.0 (2026-12-22):** [`repro_thin_lens_backward_rays.py`](repro_thin_lens_backward_rays.py) keeps N negative (prints `[-0.0797] [-0.9968]`), so `load_system.use_thin_lens_patch` is deleted. The paraxial path (#1210) was still open then.

**File:** `optiland/interactions/thin_lens_interaction_model.py`, `interact_real_rays`.

**Symptom:** In the folded system, the full-field chief ray reaches the paraxial objective (Zemax surface 21, optiland index 19) travelling +y globally. In the objective's local frame that is N < 0, because the surface follows the mirror and has negative thickness. Coming out of the thin lens, its direction is reversed: global M goes from +0.9993 to −0.992. Rays then "land" on the image plane by propagating backwards. The image height at 10° comes out as 2.71 mm instead of ≈0.47 mm.

**Repro:**

```python
from optiland.fileio import load_zemax_file

op = load_zemax_file("20260930 SMOD4.5_54SL_250TL.ZMX")  # UTF-16 loads fine
op.trace_generic(0, 1.0, 0, 0, 0.85)
s19, s20 = op.surfaces[19], op.surfaces[20]
print(float(s19.M[0]), float(s20.M[0]))  # stock: direction after lens points back
print(492.68 - float(s20.z[0]))  # stock: ~2.71 mm; expected ~0.47 mm
```

**Cause:** for the refractive case the code does

```python
f = self.f * be.copysign(be.ones_like(rays.N), rays.N)  # f flips sign when N<0
f1 = f * n1
f2 = f * n2
L = L * f1 - rays.x
M = M * f1 - rays.y
N = be.where(rays.N > 0, f2, -f2)  # for N<0: -f2 = -(-f*n2) = +f*n2  -> N>0
```

When N < 0, `f` becomes −f, so `f2` is negative. Then `N = -f2` is positive, and the ray is sent back. The sign of `f` also flips for the transverse terms, so the lens acts as diverging toward the "focus". Both sign flips are wrong. The ray should head toward the point `(f·L/|N|, f·M/|N|)` in the back focal plane on the side it is travelling to, and keep the sign of N.

**Fix used locally (verified on this system):**

```python
s = be.copysign(be.ones_like(rays.N), rays.N)
L, M = rays.L / be.abs(rays.N), rays.M / be.abs(rays.N)
L = L * self.f * n1 - rays.x
M = M * self.f * n1 - rays.y
N = s * self.f * n2
if self.f < 0:
    L, M, N = -L, -M, -N
```

**Verification:** with the patch, chief-ray image heights are:

| Hy | Field angle | Image height |
|---|---|---|
| 0.5 | 5° | 0.2377 mm |
| 0.65 | 6.5° | 0.3087 mm |
| 0.7 | 7° | 0.3323 mm |
| 1.0 | 10° | 0.4728 mm |

These are consistent with Zemax (0.475 mm semi-diameter) and with the unfolded model (0.4729 mm at 10°). For N > 0 the patched code gives the same result as the original.

**Still to do for an upstream fix:**

- The **reflective branch** (`is_reflective`) uses `f1 = f2 = -self.f * copysign(1, N)`, then a final `N = -N`. I have not tested it with N < 0 and it deserves the same scrutiny (SUSPECTED).
- Add a regression test: a planar fold mirror followed by a paraxial lens with negative thickness. Image height should equal the unfolded equivalent.
- The `rays.update()` / coating / BSDF ordering in my patch is simplified. It calls `rays.update()` and drops the coating/BSDF branches because this system has neither. An upstream fix should only change the sign logic and keep the rest of the method.

---

## 2. Paraxial engine is wrong for systems with a fold mirror (COORDBRK + MIRROR + negative thicknesses) — CONFIRMED (cause not located)

**Tracked in:** [#22](https://github.com/raycrafter-optical-design/evaluation/issues/22)

**Seen again** (`scan_and_tube_lens_20240508`, Zemax run 6): after its 45 degree fold Optiland 0.6.3 puts the exit pupil 94.83 mm from the image and 99.89 mm across; unfolded it gives Zemax's 5.74 and 8.21 mm. The design's first-order row fails (1553 %), its distortion analyses give no number, and the wrong reference sphere adds to its OPD rows.

**0.7.1 (2026-12-23), partly better:** behind a fold and an ideal lens the size of the focal length and of the exit pupil is right, so the first-order rows of `scan_and_tube_lens_20240508` and `SMOD4.5` match (they failed by 1553 % and 91 %); the sign after a fold is still turned over ([`repro_fold_paraxial.py`](repro_fold_paraxial.py)). #1210 is still open.

**Upstream:** [#1210](https://github.com/optiland/optiland/issues/1210), closed by the maintainer on 2026-12-29: on `master` a folded lens agrees with the unfolded one, the turned sign of f2 after one mirror is their documented convention, and the distortion left over is problem 55.

**Symptom:** paraxial quantities differ between the folded file and an optically identical unfolded version. The unfolded version replaces the flat mirror with a dummy plane and makes the thicknesses after it positive (`unfold_text()` in `load_system.py`). This holds with or without the issue-1 patch, because the paraxial tracer has its own path.

| Quantity | Folded | Unfolded | Real-ray check |
|---|---|---|---|
| XPL | +18.19 mm | −76.35 mm | — |
| XPD | −11.22 mm | −125.88 mm | — |
| Paraxial chief-ray height at image, 10° | −1.286 mm | −0.481 mm | real chief ray 0.4729 mm |
| EFL / FNO | −2.729 / −0.607 | −2.730 / −0.607 | (unaffected) |

**Downstream breakage, all in the folded model:**

- `Distortion` produces divide-by-zero / invalid-value warnings in `100 * (y_real - y_ideal) / y_ideal`.
- `GridDistortion(op)` crashes with `ValueError: zero-size array to reduction operation maximum which has no identity` at `analysis/grid_distortion.py:188` (`be.max(pct[finite])`). Every percentage is non-finite. On the unfolded model it runs: max distortion 1.73 %.
- Anything that uses the exit pupil (wavefront reference sphere, FFT PSF) gets a wrong reference in the folded model.

**Where to look:** `optiland/paraxial.py` and `optiland/paraxial_path.py`. The likely cause is how they treat the sign of thickness/refractive index after a reflection, and coordinate breaks. Zemax's convention is that after a mirror, thicknesses are negative and the index sign flips. The paraxial chief ray at the image is 2.7× too large, which hints at a sign error in the propagation after the mirror, compounded by the thin-lens sign issue in the paraxial (not real) trace of `PARAXIAL` surfaces.

**Repro:**

```python
from evaluation_tools.from_zemax.load_system import load

for unf in (False, True):
    op = load(unfolded=unf)
    print(unf, op.paraxial.XPL(), op.paraxial.XPD(), op.paraxial.chief_ray()[0][-1])
```

**Secondary robustness issue:** `GridDistortion._generate_data` should raise a clear error, or return NaN, when no finite distortion values exist, instead of failing inside `np.max`.

---

## 3. Paraxial (thin) lens is not aberration-free off-axis: big spurious RMS WFE, near-zero Strehl — CONFIRMED (cause located)

**Seen again** (`paraxial_excitation_chamber`, against OpticStudio 24.1.3): behind a paraxial lens, telecentric, the wavefront on axis agrees with Zemax to 2e-4 waves; at a 5 mm image height Optiland (0.6.3, `strategy="centroid"`) gives 3.56 waves RMS against Zemax's 0.146. The default strategy refuses the system (exit pupil at infinity), which is also upstream [#1110](https://github.com/optiland/optiland/issues/1110), closed 2026-11-10, after 0.6.3; not tried on `main` here.

**Tracked in:** [#12](https://github.com/raycrafter-optical-design/evaluation/issues/12)

**Seen again** (`scan_and_tube_lens_20240508`, Zemax run 6, ideal 12.5 mm objective at NA 0.58, behind a fold so issue 2 also applies): Optiland's OPD differs from Zemax's by 0.05 waves on axis and 12.7, 26.2, 40.4 and 86.1 waves at 1, 2, 3 and 6 deg; RMS wavefront 8.50 against 0.0665 waves and Strehl 0.0017 against 0.797 at 6 deg.

**Upstream:** [#1248](https://github.com/optiland/optiland/issues/1248) (ours), and [PR #1484](https://github.com/optiland/optiland/pull/1484) (ours), merged 2026-12-24, in no release yet. The maintainer accepted the approach: `V` from a paraxial trace, `a` from each ray's own slope. With the PR the repro gives 0 at every field, and Optiland's OPD is within 0.113 waves RMS of Zemax's at 10° on SMOD4.5 (46.2 on `master`), and 0.031 on axis (0.008 on `master`; the beam there is aberrated).

This is the issue that currently blocks the RMS-wavefront-vs-field and Strehl-vs-field requirements.

**Symptom on the real system:** RMS wavefront error grows almost linearly with field, which is not physical. The RMS geometric spot stays at 0.15–1.5 µm, close to the ~0.8 µm Airy radius at NA ≈ 0.64, so the real wavefront cannot be tens of waves.

| Field | RMS WFE (folded, 0.85 µm) | RMS WFE (unfolded) | FFTPSF Strehl |
|---|---|---|---|
| 0° | 0.026 waves | 0.026 waves | 0.974 |
| 5° | ~20 waves | ~21 waves | 0.002 |
| 10° | 43.8 waves | 43.8 waves | 0.0015 |

Unfolding does **not** fix this, so it is separate from issues 1 and 2.

**Minimal repro, stock optiland with no patch:** one ideal paraxial lens, f = 12.5 mm, EPD 4 mm, field 0 and 5°, λ = 0.85 µm:

```python
import numpy as np
from optiland import optic
from optiland.analysis import RmsWavefrontErrorVsField
from optiland.psf import FFTPSF


def build(stop_gap):
    op = optic.Optic()
    op.surfaces.add(index=0, thickness=np.inf)
    op.surfaces.add(index=1, thickness=stop_gap, is_stop=True)
    op.surfaces.add(index=2, surface_type="paraxial", f=12.5, thickness=12.5)
    op.surfaces.add(index=3)
    op.set_aperture(aperture_type="EPD", value=4.0)
    op.fields.set_type("angle")
    op.fields.add(y=0)
    op.fields.add(y=5)
    op.wavelengths.add(0.85, is_primary=True)
    return op


op = build(1e-6)  # stop at the lens
print(RmsWavefrontErrorVsField(op, num_fields=3, num_rays=32)._wavefront_error)
# -> [0, 0.526, 1.291] waves   (ideal lens: expected ~0 at all fields)
print(FFTPSF(op, field=(0, 1), wavelength=0.85, num_rays=128, grid_size=256).strehl_ratio())
# -> 0.159                      (expected ~1.0)

op = build(12.5)  # stop at front focal plane = image-space telecentric (like the real system)
RmsWavefrontErrorVsField(op, num_fields=3, num_rays=32)
# -> ValueError: No valid ray samples found for chief-ray wavefront.  (optiland/wavefront/strategy.py:252)
```

**Likely causes (to investigate):**

1. **OPD term of the thin lens.** `interact_real_rays` adds `opd += f - copysign(sqrt(x²+y²+f²), f)`. That is the phase of a perfect lens for an **on-axis** point only, written in terms of the ray height on the lens. For an off-axis bundle, a perfect lens must make every ray reach the image point `(f·tanθx, f·tanθy)` with equal optical path. That needs a term that depends on the incoming direction, not just the height.
   - Zemax's PARAXIAL surface with `PARM 2` (OPD mode) = 1 (as in this file: `PARM 2 1`) integrates the OPD so the lens is perfect for all fields.
   - A proposed fix is to compute the added OPD so that `OPD_in + n·|P_lens → P_image| = const`. Equivalently, add `−n·(L_out·x + M_out·y)/…`-type terms; check against Zemax's "OPD mode" definition. Also consider exposing the OPD mode as a parameter.
   - The Zemax importer currently ignores `PARM 2` (`fileio/zemax/surfaces.py`, `ParaxialSurfaceHandler.parse` only passes `radius`; `f` comes from `param_0` in `reader/converter.py:166`).
2. **Telecentric / infinite exit pupil.** The chief-ray wavefront strategy fails when the exit pupil is at or near infinity. The real system is close to image-space telecentric, because the galvo is imaged near the objective's front focal plane. The reference-sphere radius should switch to a plane-wave / large-radius treatment instead of returning no samples.
3. The near-linear growth of WFE with field on the real system suggests an uncompensated tilt between the actual wavefront and the reference sphere. That is consistent with 1 and 2 combined.

**Also on axis for a finite object** (found in RayCrafter): the added path is also wrong on axis when neither the object nor the image is at infinity and the lens is not used from its focal plane, e.g. 0.27 waves RMS at 2f-2f with object NA 0.05, with a spot of 1e-13 µm.

**Suggested test:** an ideal paraxial lens must give RMS WFE ≈ 0 and Strehl ≈ 1 at every field, for the stop at the lens, the stop at the front focal plane, and the stop elsewhere.

**Fix, verified in RayCrafter** (`raycrafter/core/ideal_lens_path.py`, which corrects traced rays and leaves Optiland alone): with the arriving slopes `dx/dz = a_x + V x`, `dy/dz = a_y + V y`, the path of that wave across the lens plane from its value at the middle is

```
W(a, V; x, y) = (V (x² + y²) + 2 (a_x x + a_y y))
                / (sqrt((a_x + V x)² + (a_y + V y)² + 1) + sqrt(a_x² + a_y² + 1))
```

and the lens should add `W(a, V - 1/f) - W(a, V)`. With a = 0 and V = 0 that is the present formula. `(a, V)` are fitted to the rays of each field. On this system RayCrafter's RMS wavefront then stays within 0.025 waves of Zemax from 0 to 10° (see the SMOD4.5 page).

---

## 4. Zemax surface comments (`COMM`) are dropped on import — CONFIRMED (minor)

**Tracked in:** [#11](https://github.com/raycrafter-optical-design/evaluation/issues/11)

**Upstream:** [#1249](https://github.com/optiland/optiland/issues/1249) (ours); *good first issue*, offered by another user 2026-11-27, no PR seen. Still dropped on main (2026-12-01).

**Symptom:** `op.info()` shows an empty *Comment* column. The file has comments on several surfaces: `X-galvo`, `AC508-075-B`, `LE1015-B`, `PBS255`, `ACT508-500-B`, `enterance to flip cube`, `underside of filp cube`, `Back aperture`.

**Where:** `optiland/fileio/zemax/reader/parser.py` (no `COMM` handler in the operand table around line 65) and `reader/converter.py` (comment not passed to `surfaces.add`). The `Surface` object needs a `comment` attribute if it doesn't already have one. The writer should round-trip it as well.

**Workaround used:** `zemax_surface_comments()` in `analyze_smod45.py` re-reads the `.ZMX` and re-attaches comments by index. It accounts for the two `COORDBRK` surfaces that optiland absorbs (Zemax 17 and 19), which shift the indices after them.

---

## 5. Zemax `SCBD` (surface tilt/decenter) is ignored on import — CONFIRMED; fixed in 0.7.0, local patch removed

**Tracked in:** [#23](https://github.com/raycrafter-optical-design/evaluation/issues/23)

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1247](https://github.com/optiland/optiland/issues/1247) (closed); fixed on main by [PR #1266](https://github.com/optiland/optiland/pull/1266), merged 2026-12-08.

**Found with:** `designs/from_zemax/twinkle_excitation` (the 45° dichroic plate, Zemax surfaces 34 and 35).

**Symptom:** the reader has no handler for the `SCBD` line, so a tilted surface is loaded untilted, with no warning. Downstream semi-diameters are wrong: surface 36 comes out 10.24 mm against Zemax's stored 11.03 mm. Zemax's own value matches once the tilt is applied.

**Workaround (removed 2026-12-22):** `zemax_text.expand_surface_tilts` rewrote each `SCBD` as an explicit `COORDBRK` surface before loading (mode 1 before the surface, mode 2 after it, taking over its thickness). With it all ten automatic semi-diameters on the excitation path agreed to 0.14% or better. On 0.7.0, Optiland reading the `SCBD` lines itself puts nine rays per file on the image at exactly the same points as the expansion did, in `twinkle_excitation` (both modes) and the three Thorlabs OAP files (mode 1, a decenter), so the expansion is deleted.

## 6. Zemax parameter pickups (`PPAR`) are ignored — CONFIRMED (matters when a value is edited)

**Tracked in:** [#23](https://github.com/raycrafter-optical-design/evaluation/issues/23)

**Upstream:** **released in 0.7.0 (2026-12-20), but not for coordinate breaks.** [#1254](https://github.com/optiland/optiland/issues/1254), closed (split out of #1247), by [PR #1388](https://github.com/optiland/optiland/pull/1388), which reads pickups into `optic.pickups`. Tried on `twinkle_excitation` on 2026-12-22: of its twelve `PPAR` lines (all on coordinate-break tilts and decenters) none is read; `optic.pickups` holds only the file's one radius pickup. With the galvo angle set to −10° in the text and no `apply_pickups`, the image moves by up to 50 mm. Our workaround stays. **Not a bug to report** (checked 2026-12-22): the 0.7.0 reader turns coordinate breaks into fixed surface positions, so a pickup between two of them has nothing to follow; it warns for each ("both surfaces are coordinate breaks, which become fixed surface positions; the value in the file is used as a fixed value", `fileio/zemax/reader/_pickups.py`), and the values in the file are loaded exactly. Keeping these pickups would need Optiland to keep coordinate breaks as editable surfaces, a design change, not a fix. We edit the galvo angle in the text before loading, which `apply_pickups` serves either way.

Values stored in the file are loaded as numbers, so an unedited file is right. A pickup (the galvo return tilt is −1 × the galvo tilt) is lost, so editing the galvo angle in Optiland leaves the return break at its old value. Workaround: `zemax_text.apply_pickups`. RayCrafter should keep pickups if it lets the user edit a design.

## 7. Multi-configuration data (`MNUM`/`PRAM`) is dropped silently — CONFIRMED

**Tracked in:** [#23](https://github.com/raycrafter-optical-design/evaluation/issues/23)

**Upstream:** [#1255](https://github.com/optiland/optiland/issues/1255), open (split out of #1247, which is closed).

Optiland loads configuration 1 only. The TWINKLE galvo angles (22 configurations in the excitation file, 18 in the scan lens) are all configuration data, so 21 of 22 are lost with no message. Workaround: `zemax_text.set_galvo_angle` writes any configuration's value into the file text and reloads. (The excitation file lists −4° twice and has no −3°; that is in the Zemax file, not an import problem.)

## 8. Paraxial engine refuses tilted or multi-fold systems, which blocks wavefront, PSF and Strehl — CONFIRMED

**Tracked in:** [#22](https://github.com/raycrafter-optical-design/evaluation/issues/22)

**Upstream:** [#865](https://github.com/optiland/optiland/issues/865) (roadmap, with our comment; open), [#1210](https://github.com/optiland/optiland/issues/1210) (closed 2026-12-29, for folds only).

**Found with:** `twinkle_excitation` and `twinkle_scan_lens` (tilted galvo mirror, several folds).

**Symptom:** `op.paraxial.f2()`, `Wavefront(...)` and `FFTPSF(...)` all raise `UnsupportedParaxialGeometryError` ("the system lies outside the scalar folded paraxial domain"). The message lists every surface as `NONCOLLINEAR_VERTEX_CHAIN` or `TILTED_REFRACTIVE_SURFACE`. Real-ray tracing works and agrees with Zemax, so only paraxial-dependent analyses are blocked. The tube lens alone (no tilt in its configuration 1) works, with on-axis Strehl 0.998.

**Impact:** the Zemax reference for the excitation path is a Huygens PSF scan (FWHM and focus shift against galvo angle), so it cannot be reproduced until a PSF can be computed without the paraxial engine. Pupil and reference-sphere data could come from real rays.

## 9. `Optic.draw` (2D layout) mangles folded or tilted systems — CONFIRMED

**Tracked in:** [#24](https://github.com/raycrafter-optical-design/evaluation/issues/24)

**Upstream:** not yet filed.

On the collection optics, `op.draw()` shows rays rising to 45 mm above the axis at z = 50 mm, nothing like the real layout. It appears to plot every surface in the global y–z plane. This evaluation draws its own projection from the global ray coordinates (`analyze_zmx.layout_figure`).

## 10. 3D viewer shows only the first leg of the excitation path — CONFIRMED (cause not located)

**Tracked in:** [#24](https://github.com/raycrafter-optical-design/evaluation/issues/24)

**Upstream:** not yet filed.

`OpticViewer3D` draws the rays up to the galvo mirror and then stops, and several elements appear in the wrong places. The same viewer is correct for the collection optics and the tube lens. The ray coordinates themselves are right (the projected layout from the same coordinates shows the full path), so the fault seems to be in the viewer. See the excitation page.

## 11. A missing `k` is printed to stdout, not given as a Python warning — CONFIRMED

**Tracked in:** [#14](https://github.com/raycrafter-optical-design/evaluation/issues/14) (with the record of what was filed).

**Upstream:** filed 2027-01-01 (ours): [optiland#1684](https://github.com/optiland/optiland/issues/1684) and our fix, [PR #1685](https://github.com/optiland/optiland/pull/1685), both open. Patches: [`patches/material_data_queries.master.patch`](patches/material_data_queries.master.patch) (on `master` 09eafd76) and [`.0.7.1.patch`](patches/material_data_queries.0.7.1.patch).

**Symptom:** `Material("CaF2").k(0.555)`, which every ray trace through the glass calls, `print`s `WARNING: No extinction coefficient data found for Malitson.yml. Assuming it is 0.` to standard output, not through `warnings`. That corrupts protocols using standard output, such as an MCP server on stdio.

**What is already public** (0.7.1; earlier drafts here said it was not): `spectral_range("n")` and `spectral_range("k")` give the wavelengths of the data, and `spectral_range("k")` is None where there is no extinction data. `coefficients` is empty where n is interpolated from a table and not where it follows a formula (checked on the 3106 material files that load). `min_wavelength` and `max_wavelength` of `Material` are lookup filters, not data ranges.

**Fix in the patch:** an `OptilandMaterialWarning`, once per material.

**Repro:** [`repro_material_data_queries.py`](repro_material_data_queries.py).

## 12. `FFTMTF`'s cutoff ignores an aperture that blocks the edge of the pupil — CONFIRMED

**Tracked in:** [#15](https://github.com/raycrafter-optical-design/evaluation/issues/15)

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1258](https://github.com/optiland/optiland/issues/1258) (found in RayCrafter, 2026-11-30), closed 2026-12-06 by another user's [PR #1274](https://github.com/optiland/optiland/pull/1274), merged.

**Symptom:** a 100 mm singlet with a 10 mm entrance pupil, of which an aperture on the lens passes only a central disc. `FFTMTF(optic).max_freq` is 158.4 cycles/mm whatever the aperture's radius (none, 5, 2.5 or 1 mm). A 5 mm pupil with no aperture gives 79.1, which is what the 2.5 mm radius should give.

**Cause:** `optiland.utils.working_FNO` leaves blocked marginal rays out, but when all four are blocked it averages over all of them ("Degenerate fallback"), so it returns the f-number of the full pupil.

**Related:** where the rays it needs cannot be traced at all (they miss a surface), `FFTMTF` raises `ValueError`: "Working F/# could not be calculated due to raytrace errors." or "No valid ray samples found for chief-ray wavefront."

```python
import numpy as np
from optiland.mtf import FFTMTF
from optiland.optic import Optic
from optiland.physical_apertures import RadialAperture


def lens(aperture_radius):
    optic = Optic()
    optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
    optic.surfaces.add(
        index=1,
        radius=102.4,
        thickness=3.58,
        material="N-BK7",
        is_stop=True,
        aperture=RadialAperture(r_max=aperture_radius),
    )
    optic.surfaces.add(index=2, radius=-102.4, thickness=98.806)
    optic.surfaces.add(index=3)
    optic.set_aperture("EPD", 10.0)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    optic.wavelengths.add(0.6328, is_primary=True)
    return optic


for radius in (5.0, 2.5, 1.0):
    print(radius, FFTMTF(lens(radius)).max_freq)  # 158.4 each time
```

## 13. Zemax `TOROIDAL` parameters are read one place late — CONFIRMED, fixed on main

**Tracked in:** [#55](https://github.com/raycrafter-optical-design/evaluation/issues/55) (the writer half: it writes `1 / radius` into `PARM 1`; repro [`repro_zemax_toroidal_parm1.py`](repro_zemax_toroidal_parm1.py)).

**Upstream:** **released in 0.7.0 (2026-12-20).** [PR #1181](https://github.com/optiland/optiland/pull/1181), merged 2026-11-20. Nothing to file.

**Symptom:** a toroidal surface with aspheric terms loads with the wrong shape and no warning. In the made-up cylinder lens below, the sag at y = 5 mm is 0.6376 mm; the Zemax definition gives 0.6976 mm. The paraxial focal length ignores the terms, so it does not show the error.

**Cause:** in Zemax, `PARM 1` is the radius of rotation and `PARM 2` onwards are the coefficients of y², y⁴, ... The 0.6.3 reader (`reader/converter.py`) takes the radius from `PARM 2` and the coefficients from `PARM 3`.

```python
import tempfile
from pathlib import Path

from optiland.fileio import load_zemax_file

# A cylinder lens (R = 20 mm) with a y^4 term of 1e-4 (PARM 3).
ZMX = """VERS 190513 80 123457
MODE SEQ
UNIT MM
ENPD 10
FTYP 0 0 1 1 0 0 0
XFLN 0
YFLN 0
WAVM 1 0.5876 1
PWAV 1
SURF 0
  CURV 0.0
  DISZ INFINITY
SURF 1
  STOP
  TYPE TOROIDAL
  CURV 0.05
  PARM 1 0
  PARM 2 0
  PARM 3 1e-4
  DISZ 4
  GLAS N-BK7
SURF 2
  CURV 0.0
  DISZ 36
SURF 3
  CURV 0.0
  DISZ 0
"""

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "toroid.zmx"
    path.write_text(ZMX)
    surface = load_zemax_file(str(path)).surfaces[1]
    print(float(surface.geometry.sag(0.0, 5.0)))
```

## 14. The Zemax writer omits the flag that fixes a semi-diameter — CONFIRMED in Zemax

**Tracked in:** [#18](https://github.com/raycrafter-optical-design/evaluation/issues/18)

**Upstream:** not yet filed.

**Symptom:** a surface with `semi_aperture` set, saved with `save_zemax_file`, opens in OpticStudio 2024 R1.03 with an **automatic** clear semi-diameter. On a Thorlabs LB1676 singlet, both lens surfaces were set to 12.7 mm; Zemax saved 2.5 and 2.47 mm, which follow the 5 mm beam.

```python
import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import save_zemax_file
from optiland.optic import Optic

optic = Optic()
optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
optic.surfaces.add(index=1, radius=102.4, thickness=3.58, material="N-BK7", is_stop=True)
optic.surfaces.add(index=2, radius=-102.4, thickness=98.806)
optic.surfaces.add(index=3)
optic.set_aperture("EPD", 5.0)
optic.fields.set_type("angle")
optic.fields.add(y=0.0)
optic.wavelengths.add(0.6328, is_primary=True)
optic.surfaces[1].semi_aperture = 12.7

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "singlet.zmx"
    save_zemax_file(optic, str(path))
    print([line for line in path.read_text().splitlines() if "DIAM" in line])
    # ['  DIAM 1.2699999999999999E+01']
```

**Cause:** `fileio/zemax/writer/encoder.py`, `_encode_diameter`, writes `DIAM <value>` alone (unchanged on main, checked 2026-12-01). Zemax writes `DIAM 12.7 1 0 0 1 ""` for a fixed semi-diameter, where the 1 after the value marks it as fixed.

**Zemax's own files:** [`zemax_evidence/`](zemax_evidence/).

**Audit note (2026-12-04):** on main this is deliberate, not simply a bug: `semi_aperture` is recomputed from paraxial rays, and a test on main (`test_automatic_semi_diameter_stays_unclipped`) says the writer must not export it as fixed, because that would clip on reload. An explicit `RadialAperture` is written as `CLAP 0 r`. So nothing is filed as a bug (evaluation #18); a feature request (a fixed `DIAM` next to a `CLAP`) is optional.

**Fix, verified in Zemax:** `DIAM 12.7 1 0 0 1 ""`, tried together with `MEMA 12.7 0 0 0 1 ""` (the mechanical semi-diameter). Zemax kept the value as fixed. Whether `MEMA` is needed was not tested. Easy enough to offer as a PR.

**A surface with only a physical aperture** gets `CLAP` and no `DIAM`. Zemax keeps the aperture, makes the clear semi-diameter automatic and sets the mechanical semi-diameter to the aperture's radius; the layout looked right.

**Related, reading:** `load_zemax_file` does not set `semi_aperture` from a fixed `DIAM`, so a fixed semi-diameter would not be written again.

## 15. The Zemax writer saves UTF-8, so Zemax garbles non-ASCII text — CONFIRMED

**Tracked in:** [#20](https://github.com/raycrafter-optical-design/evaluation/issues/20)

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1383](https://github.com/optiland/optiland/issues/1383) and [PR #1384](https://github.com/optiland/optiland/pull/1384) (ours), filed 2026-12-17 after a search found no existing report (issues, PRs and discussions). The PR was merged the same day and #1383 closed. It applied to `master` 97007f86.

**Symptom:** OpticStudio 2024 R1.03 reads a ZMX file without a byte order mark as a single-byte encoding. A UTF-8 file whose name began `Ø25.4` was saved again by Zemax with a name beginning `Ã`. The file tested was Thorlabs' text for LB1676 saved as UTF-8, not one written by Optiland; Optiland writes the same encoding:

```python
import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import save_zemax_file
from optiland.optic import Optic

optic = Optic(name="Ø25.4 lens")
optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
optic.surfaces.add(index=1, radius=102.4, thickness=3.58, material="N-BK7", is_stop=True)
optic.surfaces.add(index=2, radius=-102.4, thickness=98.806)
optic.surfaces.add(index=3)
optic.set_aperture("EPD", 5.0)
optic.fields.set_type("angle")
optic.fields.add(y=0.0)
optic.wavelengths.add(0.6328, is_primary=True)

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "singlet.zmx"
    save_zemax_file(optic, str(path))
    data = path.read_bytes()
    print(data[:2], "Ø".encode("utf-8") in data)  # no byte order mark, UTF-8 name
```

**Cause:** `fileio/zemax/writer/exporter.py`, `save_zemax_file`, opens the file with `encoding="utf-8"`, although its docstring says UTF-16 LE (unchanged on main, checked 2026-12-01).

**Fix:** write UTF-16 LE with a byte order mark, as OpticStudio does. A singlet written that way opened correctly, but its text was all ASCII. OpticStudio does read non-ASCII text from such files: Thorlabs' MPD129-G01 and MPD269-G01 files are UTF-16 with a byte order mark, and OpticStudio 24.1.3 prints their names (`Ø25.4 mm, ... 90° OAP`) intact in every analysis header. A UTF-16 file written by Optiland with non-ASCII text has not been opened in OpticStudio. [`patches/zemax_writer_utf16.master.patch`](patches/zemax_writer_utf16.master.patch) (with tests; against `master` 97007f86; Optiland's suite, run file by file, gives the same results with and without it, the only failures and native crashes being ones `master` has on this Mac too) and [`.0.6.3.patch`](patches/zemax_writer_utf16.0.6.3.patch).

## 16. A floating stop is read and written at the wrong size — CONFIRMED in Zemax, fixed on main

**Tracked in:** [#17](https://github.com/raycrafter-optical-design/evaluation/issues/17)

**Upstream:** **released in 0.7.0 (2026-12-20).** fixed on main. Nothing to file.

**Symptom:** with `float_by_stop_size`, the value is the stop's diameter. `save_zemax_file` writes it to the stop's `DIAM`, which is a **semi**-diameter, so the file's stop is twice as wide. `load_zemax_file` takes `DIAM` as the diameter, so the stop of a Zemax file comes out half as wide. The two mistakes cancel on a round trip through Optiland, which hides them.

Checked in OpticStudio 2024 R1.03: a file with a 6 mm floating stop, its `DIAM` written as 3, was traced by Zemax as a 6 mm stop (marginal ray at the image equal to Optiland's for that stop to 1e-14 mm, with the glass of issue 17 corrected).

```python
import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import save_zemax_file
from optiland.optic import Optic

optic = Optic()
optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
optic.surfaces.add(index=1, radius=102.4, thickness=3.58, material="N-BK7", is_stop=True)
optic.surfaces.add(index=2, radius=-102.4, thickness=98.806)
optic.surfaces.add(index=3)
optic.set_aperture("float_by_stop_size", 6.0)  # a stop 6 mm across
optic.fields.set_type("angle")
optic.fields.add(y=0.0)
optic.wavelengths.add(0.6328, is_primary=True)

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "stop.zmx"
    save_zemax_file(optic, str(path))
    print([line for line in path.read_text().splitlines() if "DIAM" in line])  # 6, not 3
```

## 17. The glass names SF5, SF10 and SF11 give the data of their N- successors — CONFIRMED against Zemax, fixed on main

**Tracked in:** [#16](https://github.com/raycrafter-optical-design/evaluation/issues/16)

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1261](https://github.com/optiland/optiland/issues/1261), fix in [PR #1262](https://github.com/optiland/optiland/pull/1262), merged into main 2026-12-01 (2dfdd340).

**Symptom:** `Material("SF5")`, also with `reference="schott"`, loads `N-SF5.yml`, a different glass from Schott's SF5. The same holds for SF10. Zemax files that name the old glasses (e.g. Thorlabs AC254-100-A) therefore trace slightly differently from Zemax. Index given minus the correct one:

| Wavelength (µm) | SF5 | SF10 |
|---|---|---|
| 0.4861 | +0.0000009 | −0.0000504 |
| 0.555 | −0.0000019 | +0.0000043 |
| 0.6328 | +0.0000231 | +0.0000503 |
| 1.064 | −0.0002441 | −0.0001021 |

Checked in OpticStudio 2024 R1.03 for SF5 at 0.555 and 0.6328 µm on five files: with `SF5.yml` in place of the data Optiland picks, the largest ray height at the image equals Zemax's to better than 1e-13 mm. As Optiland loads them it differs by up to 0.1 µm on these files. SF10 has not been checked in Zemax.

```python
from pathlib import Path

import numpy as np
import optiland
from optiland.materials import Material, MaterialFile

schott = Path(optiland.__file__).parent / "database" / "data-nk" / "glass" / "schott"
for name in ("SF5", "SF10"):
    correct = MaterialFile(str(schott / f"{name}.yml"))
    print(name, np.ravel(Material(name).n(1.064))[0], np.ravel(correct.n(1.064))[0])
```

**On main** (cd0a756, 2026-12-01) it is worse: the Zemax reader no longer substitutes N-SF5 (PR #942) but cannot find SF5 either, so a file with `GCAT SCHOTT`, `GLAS SF5` and no index data, such as Thorlabs' for AC254-100-A, raises `ValueError`.

```python
import tempfile
from pathlib import Path

from optiland.fileio import load_zemax_file

ZMX = """VERS 190513 80 123457
MODE SEQ
UNIT MM
ENPD 5
GCAT SCHOTT
FTYP 0 0 1 1 0 0 0
XFLN 0
YFLN 0
WAVM 1 0.5876 1
PWAV 1
SURF 0
  CURV 0.0
  DISZ INFINITY
SURF 1
  STOP
  CURV 0.02
  DISZ 4
  GLAS SF5
SURF 2
  CURV -0.01
  DISZ 40
SURF 3
  CURV 0.0
  DISZ 0
"""

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "sf5.zmx"
    path.write_text(ZMX)
    optic = load_zemax_file(str(path))
    print(optic.surfaces[1].material_post.n(0.5875618))
```

On main this raises `ValueError: Surface 1: glass SF5 is not in the GCAT catalogs ['schott'] and the file gives no nd/vd to model it from.` Expected: 1.67270 (with the fix: 1.672697).

**Cause:** `database/catalog_nk.csv` and `catalog-nk.yml` list the name SF5 for catalogue `SCHOTT` against `glass/schott/N-SF5.yml` (likewise SF10 and SF11). The correct files are shipped, listed under `SCHOTT-SF`, where `Material("SF5", reference="SCHOTT-SF")` finds them.

**Fix:** point the three `SCHOTT` rows at `SF5.yml`, `SF10.yml` and `SF11.yml`. Tested against main; see the PR. SF11 has not been compared with Zemax. The patch of the PR is in [`sf_glasses/`](sf_glasses/).

## 18. A ray that cannot be placed on an even asphere counts as transmitted — CONFIRMED, fixed on main

**Tracked in:** [#8](https://github.com/raycrafter-optical-design/evaluation/issues/8)

**Upstream:** **released in 0.7.0 (2026-12-20).** [PR #1192](https://github.com/optiland/optiland/pull/1192), merged 2026-11-17 (checked 2026-12-01). Nothing to file.

**Symptom:** a ray for which the Newton-Raphson solve does not converge keeps the last guess, refracts there, off the surface by up to hundreds of mm, and reaches the image. Seen for tilted rays on catalogue aspheres. Reproduction in the tracking issue.

**Workaround:** RayCrafter, `core/optic_builder.py`, `_CheckedEvenAsphere`.

## 19. The Zemax writer drops aspheric coefficients of 1e-16 or smaller — CONFIRMED

**Tracked in:** [#9](https://github.com/raycrafter-optical-design/evaluation/issues/9)

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1356](https://github.com/optiland/optiland/issues/1356) (ours) and [PR #1358](https://github.com/optiland/optiland/pull/1358) (ours), filed 2026-12-14 after a search found no existing report. The maintainer asked for a rebase onto `master` (his CI timeout fix #1367 came after our branch); done on 2026-12-17, and the PR was merged that evening (#1356 closed).

**Symptom:** `_encode_parameters` (`fileio/zemax/writer/encoder.py`) writes a `PARM` only if `abs(val) > 1e-16`. High-order coefficients are often smaller: on Thorlabs AL7560 the dropped terms add about 0.27 mm of sag at the rim. Reproduction and one-line fix in the tracking issue.

**Workaround:** RayCrafter, `core/zmx_export.py`, `write_aspheric_coefficients`. Not checked in Zemax.

## 20. The paraxial trace ignores an even asphere's r² term — CONFIRMED, fixed on main

**Tracked in:** [#10](https://github.com/raycrafter-optical-design/evaluation/issues/10)

**Upstream:** **released in 0.7.0 (2026-12-20).** [PR #1131](https://github.com/optiland/optiland/pull/1131), merged 2026-11-10 (checked 2026-12-01). Nothing to file.

**Symptom:** with R = 25.97 mm and an r² coefficient of 1e-3, `paraxial.f2()` stays 49.993 mm; on 0.7.1 it is 47.525 mm.

**Workaround:** none. RayCrafter still refuses an r² term on a curved base, but for a reason of its own: it takes 1 / radius as the vertex curvature itself.

## 21. The Zemax reader skips `SQAP` and the semi-diameter of non-stop surfaces — CONFIRMED, fixed on main

**Tracked in:** [#11](https://github.com/raycrafter-optical-design/evaluation/issues/11)

**Upstream:** **the clipping is released in 0.7.0 (2026-12-20); `COMM` is still dropped.** [#931](https://github.com/optiland/optiland/issues/931) / [PR #954](https://github.com/optiland/optiland/pull/954); [#928](https://github.com/optiland/optiland/issues/928) / PRs [#929](https://github.com/optiland/optiland/pull/929), [#1017](https://github.com/optiland/optiland/pull/1017). Merged (checked 2026-12-01). Nothing to file.

**Symptom:** rectangular apertures and `DIAM` are dropped without a warning, so rays are not blocked where Zemax blocks them. Reproduction in the tracking issue (with issue 4, `COMM`).

**Workaround:** RayCrafter, `core/zmx_import_surfaces.py`, `read_surface_extras`; from 0.7.0 only its `COMM` part is needed for this.

## 22. `Material(name)` takes about 4 ms on every call — CONFIRMED, fixed on main

**Tracked in:** [#13](https://github.com/raycrafter-optical-design/evaluation/issues/13)

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1250](https://github.com/optiland/optiland/issues/1250) (ours); [PR #1256](https://github.com/optiland/optiland/pull/1256) by another user, merged into main 2026-12-02 (32648e81): 0.14 ms per call there, against 2.9 ms on 0.6.3.

**Symptom:** every call searches the catalogue and re-reads the glass's YAML file; rebuilding a system from names is dominated by it.

**Workaround:** none left. RayCrafter makes its catalogue glasses without this lookup (`core/glass_catalogues.py`), and 0.7.1 takes 0.18 ms per call.

## 23. The Zemax writer names no `GCAT` for glasses given by name, and no `PARM 2` for `PARAXIAL` — CONFIRMED

**Tracked in:** [#19](https://github.com/raycrafter-optical-design/evaluation/issues/19)

**Upstream:** **released in 0.7.0 (2026-12-20).** `GCAT` fixed on main by [PR #942](https://github.com/optiland/optiland/pull/942) (not ours, merged 2026-10-14); `PARM 2`: [#1381](https://github.com/optiland/optiland/issues/1381) and [PR #1382](https://github.com/optiland/optiland/pull/1382) (ours), filed 2026-12-17 after a search found no existing report. The PR was merged the same day and #1381 closed, so both parts are now on `main`. It applied to `master` 97007f86.

**Symptom:** Zemax may not search the catalogue that holds an old glass name; without `PARM 2` (OPD mode) wavefront results differ. In OpticStudio 24.1.3, `ideal_lens_behind_aberrated_singlet` at 10° has the same RMS spot in modes 1 and 0 (0.152 mm) but an RMS wavefront of 15.99 and 29.22 waves. The four lens files designed in OpticStudio that we have carry `PARM 2 1`; OpticStudio has not been run on a file written by Optiland.

**Fix:** write `PARM_2: 1.0` in `ParaxialSurfaceHandler.format`. [`patches/zemax_writer_paraxial_opd_mode.master.patch`](patches/zemax_writer_paraxial_opd_mode.master.patch) (with a test; against `master` 97007f86) and [`.0.6.3.patch`](patches/zemax_writer_paraxial_opd_mode.0.6.3.patch).

**Repro:** [`repro_zemax_writer_gcat_paraxial_parm2.py`](repro_zemax_writer_gcat_paraxial_parm2.py).

**Workaround:** none left (`set_paraxial_opd_mode` was deleted with 0.7.0). `set_glass_catalogues` stays in RayCrafter's `core/zmx_export.py` because its glasses are a class of its own, whose catalogue Optiland's writer cannot know.

## 27. Distortion analyses treat fields given as heights in mm as angles in degrees — CONFIRMED in Zemax

**Tracked in:** [#44](https://github.com/raycrafter-optical-design/evaluation/issues/44)

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1293](https://github.com/optiland/optiland/issues/1293) (ours), and [PR #1295](https://github.com/optiland/optiland/pull/1295) (ours), filed 2026-12-08 after a search found no existing report. The PR was merged on 2026-12-09 and #1293 closed. Fields of type `real_image_height` are not covered: [#1306](https://github.com/optiland/optiland/issues/1306), closed by PR #1332, also in 0.7.0.

**Symptom:** with object-height fields, `GridDistortion` and `Distortion` default to `f-tan`, which computes `tan(H * radians(max_field))`. `max_field` is a length in mm there, so the ideal grid is bent: a perfect (paraxial) lens with an object height of 20 mm reports 2.04 % `f-tan` distortion, and `f-theta` reports 0. On two achromats imaging a point object (object heights 0 and 5 mm) `f-tan` gives 0.278 % and `f-theta` 0.151 %. OpticStudio 2024 R1.03 gives -0.1508 % at the corner of its grid, with a predicted image position of 1.85510 mm (near-axis magnification times the object height), so `f-theta` is right.

**Cause:** `optiland/analysis/distortion_strategies/model.py`: `RotationalDistortionModel` and `AffineDistortionModel` take `radians(max_field)` whatever the field type. Unchanged on `main`.

**Fix:** angle fields as before; heights are linear, except `f-theta` of a paraxial image height with the object at infinity, which is linear in the angle. [`patches/distortion_height_fields.master.patch`](patches/distortion_height_fields.master.patch) (with tests) and [`.0.6.3.patch`](patches/distortion_height_fields.0.6.3.patch). With it, on 0.6.3, `paraxial_excitation_chamber` matches Zemax in `f-tan`, `f-theta` (to 3e-5 %) and grid distortion. Real image heights are not changed: they need the object-space field of each point.

**Repro:** [`repro_grid_distortion_object_height.py`](repro_grid_distortion_object_height.py). Zemax numbers are in issue #44.

**Paraxial image heights too** (`paraxial_excitation_chamber`, OpticStudio 24.1.3, 0.6.3, object at infinity): with fields of 0 and 5 mm, Zemax's `f-tan` distortion is 0 and its `f-theta` 0.332 % at 5 mm; Optiland gives -0.254 % and 0, and a grid distortion of 0.127 % where Zemax gives 0.

(This entry was numbered 18, as was another; it is 27 now.)

## 24. `FieldCurvature` is wrong after a fold (it reads global axes) — CONFIRMED against Zemax

**Tracked in:** [#97](https://github.com/raycrafter-optical-design/evaluation/issues/97) (`FieldCurvature`: PR ready, diffs in `upstream/patches/`). `GridDistortion` needs no filing.

**Upstream:** **released in 0.7.0 (2026-12-20).** `FieldCurvature`: [#1298](https://github.com/optiland/optiland/issues/1298) and [PR #1299](https://github.com/optiland/optiland/pull/1299) (ours), filed 2026-12-08 and merged 2026-12-09; #1298 closed. The related fault of `GridDistortion` was fixed separately by the maintainer's PR #1217. [#1210](https://github.com/optiland/optiland/issues/1210) is about folded systems in general and does not name these two. #48 (closed) was another fault of `GridDistortion`.

**Symptom:** on a system folded by 90 degrees, with no warning, `GridDistortion` gives about 100 % (0.6.3) and `FieldCurvature` gives 0. On the TWINKLE scan lens (`field_sweep_flat_image`) Zemax's largest grid distortion is 2.0594 % and its focus shifts at 11 degrees are 0.913 and 1.745 mm; Optiland gives 100 % and 0. `Distortion` is right to 2e-10 %, as it uses y only, which the fold leaves alone.

**Cause:** both take the rays' global x, y, z and directions on the image surface as if it faced along global z. After the fold the image lies in global y and z, so `xr` is 0 everywhere. The same rays, taken into the image surface's own axes, give Zemax's focus shifts to 2e-5 mm (`compare_optiland.py`).

**Repro:** [`repro_field_curvature_after_fold.py`](repro_field_curvature_after_fold.py) (stock 0.6.3: unfolded -0.651 and -0.396, folded 0 and 0; with the patch the folded system gives the unfolded numbers to 6e-9). The fix (`FieldCurvature._image_surface_rays`, localising the rays with `image_surface.geometry.cs.localize`) is in [`patches/field_curvature_after_fold.master.patch`](patches/field_curvature_after_fold.master.patch) and `.0.6.3.patch`. On main with it the scan lens and tube lens rows *Field curvature, FieldCurvature as it comes* go from fail to match.

---

## 25. B270 is a four-decimal table, 1.1e-4 off Zemax's index — CONFIRMED against Zemax

**Tracked in:** [#80](https://github.com/raycrafter-optical-design/evaluation/issues/80)

**Upstream:** **released in 0.7.0 (2026-12-20).** [optiland#1370](https://github.com/optiland/optiland/issues/1370) (ours, 2026-12-15) and our [PR #1372](https://github.com/optiland/optiland/pull/1372), merged 2026-12-17 (#1370 closed) (Schott's 2012 catalogue formula; it also fixes the table holding 1.5203 beyond 0.656 µm, 8e-3 off at 1.06 µm). Reproduction: [`repro_material_b270_four_digit_table.py`](repro_material_b270_four_digit_table.py), run `python upstream/repro_material_b270_four_digit_table.py` (Optiland 0.6.3: -8.1e-5 at 0.5876 µm, -1.1e-4 at 0.546074 µm). RayCrafter ships Zemax's formula (raycrafter#216).

**Symptom:** at 0.546074 um, `Material("B270")` gives 1.525100 and Zemax (SCHOTT catalogue, OpticStudio 2024 R1.03) 1.525209. On the TWINKLE collection optics, where the aspheric condenser is B270, rays at the detector move by up to 0.011 mm and the focal length by 0.6% (2296.77 against 2310.18 mm).

**Cause:** Optiland's `glass/schott/misc/B270.yml` is the 1993 Schott data sheet, tabulated to four decimals, and interpolated. Zemax uses a dispersion formula. With Zemax's index put in by hand (an `IdealMaterial`), Optiland's rays agree with Zemax's to 3.4e-7 mm and its focal length to all digits. RayCrafter, built on Optiland, shows the same difference.

## 26. Seidel sums ignore the polynomial terms of an even asphere — CONFIRMED (cause located)

**Tracked in:** [#91](https://github.com/raycrafter-optical-design/evaluation/issues/91) (PR ready, diffs in `upstream/patches/`). RayCrafter's Seidel card is affected too (the text of its issue is in #91).

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1288](https://github.com/optiland/optiland/issues/1288), reported 2026-12-08 by another user, not by us. The maintainer confirmed it the same day and welcomed a PR. Our fix is [PR #1301](https://github.com/optiland/optiland/pull/1301), filed and merged 2026-12-09 (#1288 closed) (the reporter said on #1288 they would not send one). Their proposed term is algebraically the one in our patch, which applies to `main` 6fcbc8eb.

**Symptom:** TWINKLE collection optics, own fields: Zemax's S1 to S5 totals are 0.0683, -0.0053, 0.3262, 0.2030 and -2.0510; Optiland's `aberrations.seidels()` gives -0.0647, -0.0240, -0.0832, -0.2030 and 0.0411. On `US08964096-2` (one EVENASPH surface, PARM 2 = -1.01e-6) the sums fail by 0.52. On the TWINKLE scan and tube lenses (spherical surfaces, one fold) the sizes agree to 5e-7.

**Cause:** `optiland/aberrations/third_order.py`, `_get_conic_term`, uses only the conic constant K. To fourth order in r an r^4 coefficient A4 acts as a conic constant K + 8 A4 / C^3. With that, US08964096-2 agrees with Zemax to 1e-5 in size (the signs of all five are opposite: Zemax's convention against Optiland's) and twinkle_collection to 5e-4 (still a fail at the 1e-5 tolerance; there the floating apertures also differ). SMOD4.5's Seidel rows are not an asphere effect (paraxial engine after a fold, thin lens).

**Repro:** [`repro_seidel_ignores_asphere_terms.py`](repro_seidel_ignores_asphere_terms.py): the asphere gives the sphere's sums on 0.6.3 and main, and the conic's with the patch. On main, whose paraxial curvature includes an r^2 term (#1131), the patch also accounts for it: the term is A4 + (1 + K)(c^3 - c'^3) / 8, c the base and c' the paraxial curvature ([`patches/seidel_asphere_terms.master.patch`](patches/seidel_asphere_terms.master.patch), `.0.6.3.patch`).

## 28. The Zemax reader traces surfaces that are set to be ignored — CONFIRMED against Zemax

**Tracked in:** [#48](https://github.com/raycrafter-optical-design/evaluation/issues/48)

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1285](https://github.com/optiland/optiland/issues/1285) (ours), [PR #1286](https://github.com/optiland/optiland/pull/1286) (ours), filed 2026-12-07, **merged 2026-12-08** (520ea407). Related: [#1252](https://github.com/optiland/optiland/issues/1252). Same on `main` 55789634.

**Symptom:** a surface set to "Ignore This Surface" (the sixth number of its `HIDE` line is 1) is loaded as an ordinary one, with no warning. On `relay_custom_spha`, where four glass surfaces are ignored, Optiland's marginal ray is 15.85 mm from the axis at the image against Zemax's 7.49 mm. OpticStudio 24.1.3 reports exactly those four surfaces as ignored (`system.json` of the run).

**Our patch (removed 2026-12-22):** `load_system.load` took the flagged surfaces out, thickness and all (`zemax_text.drop_ignored_surfaces`). With it, 331 rays agreed with Zemax's to 1e-14 mm. On 0.7.0 the repro gives the same system with the flag as with the surfaces removed, so the patch is deleted.

**Repro and fix:** [`repro_zemax_ignored_surface.py`](repro_zemax_ignored_surface.py); [`patches/zemax_ignored_surface.master.patch`](patches/zemax_ignored_surface.master.patch), `.0.6.3.patch`.

## 29. Rays from an object at infinity are launched backwards when the entrance pupil is in front of the launch plane — CONFIRMED against Zemax, cause located

**Tracked in:** [#96](https://github.com/raycrafter-optical-design/evaluation/issues/96). Until 2026-12-24 this entry read "the afocal wavefront has the opposite sign", which was the symptom.

**Upstream:** [#1485](https://github.com/optiland/optiland/issues/1485) (ours, 2026-12-24). Our fix is [PR #1487](https://github.com/optiland/optiland/pull/1487), merged 2026-12-24, in no release yet. [#915](https://github.com/optiland/optiland/issues/915), fixed by [#916](https://github.com/optiland/optiland/pull/916), is the same problem for a finite object.

**Symptom:** `relay_custom_spha`, on axis: with `afocal=True` Optiland's OPD of Zemax's 331 rays is minus Zemax's (afocal image space) to 2e-7 waves, and its 37 Zernike coefficients likewise to 1e-7. Ray positions and slopes are right.

**Cause:** the rays start one entrance pupil diameter in front of the lens. With the stop beyond a focus, the entrance pupil can be further in front than that, and `ParaxialRayAimer` sends each ray back towards it, with N = -1. The ray is on the right line, but its optical path is negative. The sign of `PlanarReference` is right.

**Repro and fix:** [`repro_backward_launch.py`](repro_backward_launch.py) (0.7.1 and `master` a89fcbe0), [`repro_afocal_wavefront.py`](repro_afocal_wavefront.py); [`patches/backward_launch.master.patch`](patches/backward_launch.master.patch). With the patch the marginal ray's OPD is +26.5347 waves, as in Zemax.

## 30. The default wavefront is wrong where the exit pupil is at the image — CONFIRMED against Zemax, cause located

**Tracked in:** [#291](https://github.com/raycrafter-optical-design/evaluation/issues/291) (split from #96 on 2026-12-24).

**Upstream:** [#1486](https://github.com/optiland/optiland/issues/1486) (ours, 2026-12-24). The maintainer chose a plane reference with a warning. Our fix is [PR #1497](https://github.com/optiland/optiland/pull/1497), merged 2026-12-25, in no release yet; diff in `patches/exit_pupil_at_image.master.patch`. With it and PR #1487 the relay's marginal OPD is 26.5347 waves, as Zemax's. If every ray reaches the sphere nothing changes, so an exit pupil just outside the beam still gives a large OPD.

**Symptom:** the same system, whose stop is its image: `paraxial.XPL()` is 0, and the default chief-ray reference gives a marginal OPD of 28.93 waves where Zemax (24.1.3, whether or not the image space is afocal) gives 26.53. RMS wavefront 8.35 against 7.66 waves; Zernikes out by up to 0.80 waves. A reference sphere of radius zero means nothing; Zemax in effect refers to a plane.

**With entry 29 fixed** this becomes -28.93 waves: the backward launch hid that the sign is wrong here too. So the default stays a Fail until this is fixed as well.

**Cause:** at radius 0, `SphericalReference._relative_path_length` returns `h`, the path back to the point of the ray nearest the image point. With a small radius most rays miss the sphere, and the clamped discriminant still gives a number: thousands of waves with the exit pupil 1 to 10 mm from the image.

**Repro:** [`repro_exit_pupil_at_image.py`](repro_exit_pupil_at_image.py), [`repro_afocal_wavefront.py`](repro_afocal_wavefront.py).

## 31. A model glass is read with a slightly different dispersion, and written back with the wrong numbers — read CONFIRMED against Zemax, write CONFIRMED, cause located

**Tracked in:** [#47](https://github.com/raycrafter-optical-design/evaluation/issues/47) (the writer).

**Upstream:** filed 2026-12-28: [#1550](https://github.com/optiland/optiland/issues/1550) (ours) and our fix, [PR #1551](https://github.com/optiland/optiland/pull/1551), merged 2026-12-29, in no release yet. No duplicate was found (searched 2026-12-25: "model glass", "___BLANK", "zemax writer", "zmx export", "MODEL glass", "compute_abbe_number", open and closed issues, PRs and discussions). The diff: [`patches/zemax_writer_model_glass.master.patch`](patches/zemax_writer_model_glass.master.patch) (with tests, on `master` 1b3e4d43) and [`.0.7.1.patch`](patches/zemax_writer_model_glass.0.7.1.patch). Related: [#1282](https://github.com/optiland/optiland/issues/1282) (reading Vd = 0; its reporter found that OpticStudio takes it as a constant index).

**Symptom, reading:** `___BLANK` with nd 1.56, Vd 64.167336, dPgF -0.0009 (`paraxial_excitation_chamber`): Optiland's index is off Zemax's by -1.7e-6 at 587.6 nm, +2.4e-5 at 488 nm and +1.7e-4 at 920 nm. dPgF is not the reason: set to 0, Zemax's index moves by only 2e-6 at 488 nm and 1.5e-5 at 920 nm. At the design's 587 nm it moves rays at the image by 3.3 nm. This is Optiland's model of the dispersion, a difference rather than a bug.

**Symptom, writing** (0.7.1 and `master` 2c59d383): a glass without a catalog entry is saved as `GLAS MODEL` with its index at the **primary wavelength** as nd, a recomputed Vd and no dPgF (`writer/formatter.py`, `_format_glass`). `AbbeMaterial(1.56, 64.17)` saved with a 1.064 µm primary wavelength reads back with index 1.540063 instead of 1.549942, focal length 47.12 mm instead of 46.28. A material without dispersion gets Vd 99.99.

**Fix in the patch:** `GLAS ___BLANK 1 0 nd Vd dPgF`, as Zemax writes it, with the numbers the material was built from (others: d-line nd and Vd, 0 without dispersion). The reader still drops dPgF, which the patch leaves alone. No Zemax run was needed: Zemax's own saved files hold this line, e.g. `designs/from_raycrafter/immersion_diamond_window/Zemax_reference_output/as_exported/saved_by_zemax.zmx`. What Zemax makes of `MODEL` was not tried, and the report does not say.

**Repro:** [`repro_zemax_writer_model_glass.py`](repro_zemax_writer_model_glass.py).

## 32. The Zemax reader takes OpticStudio's placeholder nd/vd for the glass's own — CONFIRMED; fixed in 0.7.1 (optiland#1428, PR #1429)

**Tracked in:** [#95](https://github.com/raycrafter-optical-design/evaluation/issues/95).

**Upstream:** **released in 0.7.1 (2026-12-22).** Filed 2026-12-22 as [#1428](https://github.com/optiland/optiland/issues/1428), with our fix [PR #1429](https://github.com/optiland/optiland/pull/1429) (branch `fix/zemax-placeholder-nd-vd-1428` on our fork, on `master` c866836a; merged). Related upstream: #722 (the nd/vd round-trip rule), #942 (strict resolution from the file's GCAT), #952 (AGF catalogues, `agf_dirs`).

**Symptom:** `US02158507-1` and `US08964096-2` have `GCAT SCHOTT SUMITA` and name `BK7`, `K50`, `BASF2`, `LASFN8`. OpticStudio resolves a name in the GCAT catalogues in order. The nd and vd on a catalogue glass's GLAS line are placeholders (`1.5 4.0E+1`), but Optiland picks among the catalogues by closeness to them, so BK7 becomes Sumita's K-BK7 (1.51633) instead of Schott's (1.5168), 4.7e-4 lower (0.6.3 and main alike). `K50` (OpticStudio: SUMITA K-PBK50) is 7e-5 off in the database data; `LASFN8` (K-LaSFn8) is 3.3e-6 off, the same AGF-against-refractiveindex.info family as B270 (#80). (An earlier version of this entry said the file lists only SCHOTT; it lists `SCHOTT SUMITA`.)

**On main (cd0a7569)** the strict GCAT resolution (#942) turns a name that Optiland's database spells differently into a model glass of nd 1.5, vd 40 with only an `OptilandMaterialWarning`: K50 and BASF2 become 1.5 (index off by -0.023 and -0.16), the focal length of US02158507-1 is 17.25 against 24.10 mm, and the Optiland column goes from 1/5/8 to 1/0/13 (US08964096-2: 0/2/12 to 0/0/14, LASFN8 off by 0.33). Opt-in AGF reading (#952) would resolve these names exactly.

**Repro:** [`repro_zemax_glass_catalogue_choice.py`](repro_zemax_glass_catalogue_choice.py). Fix (2026-12-22, replaces an earlier draft with a tolerance): beside a glass name, 1.5 / 40 counts as no nd/vd, so GCAT order decides, and a glass in no catalogue is refused by name instead of modelled at 1.5. An explicit model glass is kept. [`patches/zemax_placeholder_nd_vd.master.patch`](patches/zemax_placeholder_nd_vd.master.patch) (with tests, on `master` c866836a), [`.0.7.0.patch`](patches/zemax_placeholder_nd_vd.0.7.0.patch).

**Released in 0.7.0 (2026-12-22), and worse for some names** (comment on #95). The strict GCAT lookup now refuses a name that is in none of the file's GCAT catalogues under Optiland's names, or, if the GLAS line carries OpticStudio's placeholder n_d 1.5, V_d 40, builds a model glass of n_d 1.5 with only a warning. With `GCAT SCHOTT OHARA HIKARI MISC INFRARED`: N-BK7 and BASF2 load as before; K50, SILICA and GERMANIUM (all found by 0.6.3) are refused with no numbers on the line and become n_d 1.50000 with the placeholder. That it refuses a glass it does not know is by design (optiland#942: as strict as Zemax; `agf_dirs` reads Zemax's own glass files), not a bug to report: Optiland's database names these glasses otherwise (`SiO2`, `Ge`) and files them as crystals, not under MISC or INFRARED. Only the placeholder is. RayCrafter (dev 4ecee36f on) writes its own n_d and V_d on each GLAS line of a glass it has before Optiland reads the file (`zmx_optiland_text.with_glass_numbers`). Here the Optiland column of US02158507-1 and US08964096-2 shows Optiland as released. Repro: [`repro_zemax_glass_lookup.py`](repro_zemax_glass_lookup.py).

**0.7.1 (2026-12-23):** `BK7` beside the placeholder is Schott's N-BK7 (1.5168), and K50, BASF2, LASFN8, SILICA and GERMANIUM are refused by name. So Optiland no longer reads US02158507-1 and US08964096-2 at all: each is one Fail row, the refusal (evaluation #225).

## 33. US08964096-2 (F/1.5 prime, stop in the middle): four separate causes, not one — CONFIRMED (overview)

**Upstream:** see the entries named; no issue of its own.

**Symptom:** Optiland's focal length, f-number and exit pupil match Zemax's to 4e-6 and the glass indices to 3e-6 (LASFN8 3.3e-6), yet its rays at the image are up to 0.155 mm from Zemax's, the RMS spot up to 83 % off and the RMS wavefront 1.7 waves (0/2/12 in the scoreboard). The causes, found by putting Zemax's value in one at a time (with all four, every ray agrees to <= 1.4e-7 mm):

1. **Field vignetting** (entry 36, [#92](https://github.com/raycrafter-optical-design/evaluation/issues/92)): VDX, VDY, VAN dropped, and the compression applied twice on 0.6.3. With Zemax's window rays at 23 degrees pass 331 of 331; as Optiland reads the file, 143.
2. **Ray-sphere root at overlapping rims** ([#87](https://github.com/raycrafter-optical-design/evaluation/issues/87)): 9 of 331 rays at 16 degrees are lost, costing 4 to 16 % of the RMS spot between 11.5 and 19.5 degrees.
3. **Thickness solve** (entry 37, [#93](https://github.com/raycrafter-optical-design/evaluation/issues/93)): the image distance carries `MAZH 0 0.7`, which OpticStudio re-solves: 37.184420 against the stored 37.184511 mm. This is the *Position of every surface* row (9.1e-5 mm).
4. **Glass data** (entry 32, [#95](https://github.com/raycrafter-optical-design/evaluation/issues/95), and [#80](https://github.com/raycrafter-optical-design/evaluation/issues/80)): LASFN8 3.3e-6.

Also: the *Seidel coefficients, sizes* row fails because of the r^4 term (entry 26, [#91](https://github.com/raycrafter-optical-design/evaluation/issues/91)).

## 34. `Material("SF3")` resolves to LASF35 (n_d 2.02, not 1.74), with only a warning — CONFIRMED

**Tracked in:** [#79](https://github.com/raycrafter-optical-design/evaluation/issues/79)

**Upstream:** not filed, and will not be (decided 2027-01-01): what is left is documented behaviour. No report found (searched 2026-12-25: "SF3", "LASF35", "fuzzy match", "match_policy", "nearest name glass"). Reproduction: [`repro_material_sf3_nearest_name.py`](repro_material_sf3_nearest_name.py), run `python upstream/repro_material_sf3_nearest_name.py`; same on 0.7.1 and `master` 09eafd76.

**Since 0.7.0 no Zemax file is affected** (optiland#942): the reader models SF3 from the file's n_d and V_d with a warning, or refuses the file. What is left is `Material("SF3")` typed by a user, which warns, as documented (`match_policy`).

**Symptom:** the database has no `SF3`, so `Material("SF3")` takes the nearest name, `LASF35`. The default `match_policy="warn"` emits an `OptilandMaterialWarning`; only `"strict"` raises. Code that reads glass names from a file shows the warning to nobody. RayCrafter now refuses unknown names (raycrafter#213, #216).

## 35. `RealImageHeightField` ignores robust ray aiming: the chief ray misses the requested height — CONFIRMED

**Tracked in:** [#81](https://github.com/raycrafter-optical-design/evaluation/issues/81)

**Upstream:** filed 2026-12-23: [#1451](https://github.com/optiland/optiland/issues/1451) (ours) and
[PR #1465](https://github.com/optiland/optiland/pull/1465) (ours), merged 2026-12-24, in no release yet. Reproduction: [`repro_real_image_height_robust_aiming.py`](repro_real_image_height_robust_aiming.py), run `python upstream/repro_real_image_height_robust_aiming.py`.

**Symptom:** the field angle is solved with a chief ray through the paraxial entrance pupil centre. With `set_aiming("robust")` the traced chief ray goes through the stop centre, so with pupil aberration a requested 6 mm lands at 6.0163 mm (singlet, stop 20 mm behind). RayCrafter re-solves the angle itself (raycrafter#204).

**Seen in a real design** (2026-12-23, Optiland 0.7.1): it is why `US005899585_Example01P` fails off axis, recorded until then as "cause not located". The file gives its fields as real image heights, with real ray aiming. The chief ray asked for at 21.6 mm lands at 21.6059 mm, and the worst ray is 8.5 µm from Zemax's; with the field moved until the chief ray lands at 21.6 mm (normalised field 0.999726), every ray agrees to 0.03 µm. On `master` 2c59d383 the repro gives 6.0000 mm for the 6 mm field.

## 36. The Zemax reader ignores the field vignetting decenter (VDX, VDY) and tilt (VAN); 0.6.3 also applies the compression twice — CONFIRMED against Zemax

**Tracked in:** [#92](https://github.com/raycrafter-optical-design/evaluation/issues/92) (PR against main, diff and tests ready).

**Upstream:** not filed. The double application is fixed on main by optiland PR #937, released in 0.7.0; the decenter is not (main still prints "Vignette decentering is not supported.", checked 2c59d383, 2026-12-25, where the patch still applies to the package).

**Symptom:** OpticStudio's field vignetting maps the normalized pupil as p' = VD + (1 - VC) p after rotating by VAN (the `VDXN`, `VDYN`, `VCXN`, `VCYN`, `VANN` lines). Optiland's reader keeps VC only (`Field.vx`, `vy`); 0.6.3 also scales by (1 - VC)^2. On US08964096-2, the 23 degree field passes the apertures with 331 of 331 rays through Zemax's window and 143 of 331 as Optiland reads the file.

**Repro:** [`repro_zemax_vignetting_decenter.py`](repro_zemax_vignetting_decenter.py): stop heights at Py = -1, 0, 1 of -3.2, 0, +3.2 mm on 0.6.3 and -4, 0, +4 on main, Zemax's -5, -1, +3 (main with the patch matches). Diff: [`patches/zemax_vignetting_decenter.master.patch`](patches/zemax_vignetting_decenter.master.patch) (against main only; VAN not handled).

## 37. The Zemax reader ignores thickness solves (MAZH): the stored thickness is used — CONFIRMED against Zemax

**Tracked in:** [#93](https://github.com/raycrafter-optical-design/evaluation/issues/93) (feature request; no PR: Optiland's paraxial solve is not `MAZH`'s real-ray solve).

**Upstream:** not filed. Related: #1252 (warn on skipped keywords).

**Symptom:** OpticStudio re-solves `MAZH 0 0.7` on loading (a real marginal-ray height solve at pupil zone 0.7). US08964096-2's image distance is stored as 37.18451148 and OpticStudio used 37.18442049 (global z of its image surface): 9.1e-5 mm. Traced with Zemax's LASFN8 index, the real zone 0.7 ray crosses the axis 9.09e-5 mm from the stored image (OpticStudio: 9.10e-5). Optiland keeps the stored value.

**Repro:** [`repro_zemax_thickness_solve.py`](repro_zemax_thickness_solve.py): a stored 100 mm with `MAZH 0 0.7`; the zone 0.7 ray meets the image at -0.148 mm instead of 0.

## 38. The Zemax reader ignores the file's ray aiming (RAIM) — CONFIRMED against Zemax

**Tracked in:** [#94](https://github.com/raycrafter-optical-design/evaluation/issues/94).

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1393](https://github.com/optiland/optiland/issues/1393) and [PR #1394](https://github.com/optiland/optiland/pull/1394) (ours), filed 2026-12-18 after a search found no existing report (related: #1252, warn on skipped keywords); merged. The PR applies to `master` 144468dc; with the floating-stop aiming fix (#1336) now on main, it also works for a floating stop.

**Symptom:** `RAIM 0 2 ...` (real ray aiming, written by OpticStudio 2024 R1.03) is not read, so paraxial aiming is used. With pupil aberration the chief ray misses the stop centre. On US02158507-1 rays at the image are 0.3 to 0.7 um off; with `set_aiming("robust")` set by hand they agree to 2e-8 mm, OPD to 3.5e-6 waves, RMS spot exactly. On US005899585 (also a floating stop and #66) up to 0.2 to 2 mm.

**Repro:** [`repro_zemax_ray_aiming.py`](repro_zemax_ray_aiming.py) (chief ray 0.055 mm off the stop centre; 0 with the patch). Diffs (the master one ported to 144468dc, with a stop-centre test): [`patches/zemax_ray_aiming.master.patch`](patches/zemax_ray_aiming.master.patch), `.0.6.3.patch`.

## 39. Paraxial `FNO()` and `EPD()` are shape-(1,) arrays for a `float_by_stop_size` aperture — CONFIRMED (minor)

**Tracked in:** [#98](https://github.com/raycrafter-optical-design/evaluation/issues/98).

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1391](https://github.com/optiland/optiland/issues/1391) and [PR #1392](https://github.com/optiland/optiland/pull/1392) (ours), filed 2026-12-18 after a search found no existing report; merged. The PR applies to `master` 144468dc.

**Symptom:** scalars for an EPD aperture, shape-(1,) arrays for a floating stop; every other first-order value is a scalar for both. `float()` of such an array warns, and from NumPy 2.4 is a `TypeError`, so `float(optic.paraxial.FNO())` raised in the evaluation for US005899585 (its f-number row was an error) until it was changed to `float(np.ravel(x)[0])`. Same on main. Cause: `FloatByStopAperture` divides by `y[stop_index]`, shape (1,).

**Repro:** [`repro_aperture_scalar_shape.py`](repro_aperture_scalar_shape.py). Fix: take `[0]` ([`patches/float_by_stop_scalar_epd.master.patch`](patches/float_by_stop_scalar_epd.master.patch), `.0.6.3.patch`).

## 40. A glass name in several catalogues gets a different glass on different machines — CONFIRMED

**Tracked in:** [#60](https://github.com/raycrafter-optical-design/evaluation/issues/60) (filed 2026-12-07).

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1283](https://github.com/optiland/optiland/issues/1283) (ours), [PR #1284](https://github.com/optiland/optiland/pull/1284) (ours), **merged 2026-12-08** (45eeb606).

**Symptom:** `Material(name)` sorts the candidates with pandas' default (unstable) `sort_values("similarity_score")`, so with equal scores the winner depends on NumPy's sort on that machine: `F2` is CDGM's on macOS arm64 and Schott's on Linux x86-64 (RayCrafter's CI caught it).

**Repro:** [`repro_material_ties_unstable_sort.py`](repro_material_ties_unstable_sort.py): `F2` as it comes, with the sort forced to quicksort, and forced to a stable sort (macOS arm64: CDGM, CDGM, Schott; with the patch the first is Schott). On macOS arm64, `main` 55789634 also fails Optiland's own `wide_fov` regression snapshot (`SF1` loads as Hikari's); with the patch it passes. Fix: `kind="stable"` ([`patches/material_ties_stable_sort.master.patch`](patches/material_ties_stable_sort.master.patch), `.0.6.3.patch`).

## 41. Robust ray aiming crashes (TypeError) when the aperture is `float_by_stop_size` — CONFIRMED

**Tracked in:** [#66](https://github.com/raycrafter-optical-design/evaluation/issues/66).

**Upstream:** **released in 0.7.0 (2026-12-20).** reported by another user as [optiland#1303](https://github.com/optiland/optiland/issues/1303) and fixed by [PR #1336](https://github.com/optiland/optiland/pull/1336), merged 2026-12-11 (not in 0.6.3). Our repro passes on `main` 64160da6. Our own patch is not needed. Related, not the same: optiland#1115, #928, #940.

**Symptom:** `FloatByStopStrategy.calculate_stop_radius` takes the radius from an aperture object or `surface.semi_aperture`; `set_aperture("float_by_stop_size", v)` sets neither, so the first trace under `set_aiming("robust")` raises. Same on main. Blocks the real-aiming fix for US005899585 (entry 38).

**Repro:** [`repro_robust_aiming_float_by_stop_size.py`](repro_robust_aiming_float_by_stop_size.py). Fix: fall back to `optic.aperture.value / 2` ([`patches/robust_aiming_float_by_stop_size.master.patch`](patches/robust_aiming_float_by_stop_size.master.patch), `.0.6.3.patch`).

## 42. A ray that must travel back to a sphere goes to its far side if steep — CONFIRMED against Zemax

**Tracked in:** [#87](https://github.com/raycrafter-optical-design/evaluation/issues/87).

**Upstream:** [our comment](https://github.com/optiland/optiland/issues/1264#issuecomment-8147938746) of 2026-12-28 on [optiland#1264](https://github.com/optiland/optiland/issues/1264) (open, another user's, found 2026-12-25), which reports the same rule on even aspheres, where the ray becomes NaN; the maintainer answered that travelling back (t < 0) is meant to work. The fix agreed there is for aspheres only, so our comment adds the sphere and asks which rule the maintainer wants. The sphere has an issue of its own, [optiland#1529](https://github.com/optiland/optiland/issues/1529) (open, AshF98's, 2026-12-27), which proposes that a refracting surface takes the crossing that leads from the material in front into the one behind, also behind the ray, and that mirrors keep the present rule. AshF98 plans the PR; the maintainer has not answered. They asked us for the patent lens there, and we [posted it](https://github.com/optiland/optiland/issues/1529#issuecomment-8159491269) on 2026-12-28.

**AshF98's rule on the patent lens (2026-12-28):** `master` 1b3e4d43 loses 9 of 331 rays at 16 degrees (RMS spot 22.3 µm). With the rule on its spheres all 331 pass and agree with Zemax to 5e-5 mm (31.1 µm in both), and no other ray changes.

**2026-12-31:** the maintainer agreed AshF98's rule in optiland#1529 and assigned it to them; no PR yet. optiland#1264 is closed (aspheres only, PR #1598); the patent lens still loses 9 rays on `master` cd18f23f.

**Symptom:** `StandardGeometry.distance` prefers any root ahead of the ray on the front half of the sphere, and takes the near one behind the ray only if there is none. So of the rays that must travel back a little, the steep ones are moved forward to a point near the sphere's equator and traced on from there. A rear surface or an aperture then usually stops them, which looks like ordinary vignetting. A stop 0.4 mm inside the sag of an R = 3 mm lens: 4 of 127 rays at 35 degrees, 34 at 45, 3 mm from the axis where the others are within 1.5. Where lens rims overlap: US08964096-2, 9 of 331 rays of the 16 degree field are moved 110 mm, where Zemax meets the lens 0.08 mm back (RayCrafter's RMS spot was 4 to 16 % off at 11.5 to 19.5 degrees before its workaround). Same on 0.7.1 and `master` 2c59d383.

**Not a one-line fix:** always taking the root nearest the vertex plane is close to the rule that optiland#753 replaced, and fails its tests for off-axis parabolas (74 of the 415 conic tests that run on `master` 2c59d383). RayCrafter's narrower rule, which it uses on lens surfaces only, fails 62. The rule is the maintainers' choice.

**Repro:** [`repro_sphere_overlap_far_root.py`](repro_sphere_overlap_far_root.py), and the whole patent lens in [`repro_sphere_overlap_patent_lens.py`](repro_sphere_overlap_patent_lens.py).

## 43. `AbbeMaterialE` keeps n_e but not V_e — CONFIRMED, fixed on main

**Tracked in:** [#49](https://github.com/raycrafter-optical-design/evaluation/issues/49).

**Upstream:** **released in 0.7.0 (2026-12-20).** already reported and fixed upstream (main gives 63.93 for N-BK7).

**Symptom:** `AbbeMaterialE(1.51872, 63.96)` has V_e 40.4 (its Buchdahl regression does not fit).

**Repro:** [`repro_abbe_material_e.py`](repro_abbe_material_e.py).

## 44. An ideal lens in a medium adds the optical path for air — CONFIRMED (comment on entry 3's report)

**Tracked in:** [#51](https://github.com/raycrafter-optical-design/evaluation/issues/51) (a comment on [optiland#1248](https://github.com/optiland/optiland/issues/1248)).

**Upstream:** part of [optiland#1248](https://github.com/optiland/optiland/issues/1248) (ours), fixed by [PR #1484](https://github.com/optiland/optiland/pull/1484) (ours), merged 2026-12-24, in no release yet. With the PR the repro gives 0 waves RMS in water and the MTF of the lens in air (0.39).

**Symptom:** `ThinLensInteractionModel` bends rays with the indices either side but adds `f - sqrt(h^2 + f^2)`, the path for air, so an f = 100 mm ideal lens with water behind it gives 0.31 waves RMS on axis and an FFT MTF of 0.003 at half the cutoff (0.39 in air).

**Repro:** [`repro_thin_lens_in_medium.py`](repro_thin_lens_in_medium.py).

## 45. Paraxial calculations ignore a surface's interaction model — CONFIRMED (cause located)

**Tracked in:** [#119](https://github.com/raycrafter-optical-design/evaluation/issues/119).

**Upstream:** filed 2026-12-31 (ours): [optiland#1665](https://github.com/optiland/optiland/issues/1665), open. The maintainer agreed to the fix the same day; it is [PR #1681](https://github.com/optiland/optiland/pull/1681) (ours, filed 2026-12-31, open; [`patches/paraxial_interaction_model.master.patch`](patches/paraxial_interaction_model.master.patch), on `master` e3c14541). It takes the 2x2 matrix from differences of rays through the model's own step, only for models without a branch of their own; with it the repro gives every expected value. The model step's sign, below, was put right on `master` by [PR #1520](https://github.com/optiland/optiland/pull/1520); the rest is as filed (checked on `master` cd18f23f). No existing report found (issues, PRs and discussions, searched again 2026-12-25). Related: [#1395](https://github.com/optiland/optiland/pull/1395) (`abbe_lens` gave the same -inf in review, and got a branch of its own), [#1452](https://github.com/optiland/optiland/issues/1452) and [#1453](https://github.com/optiland/optiland/issues/1453) (slope sign and index in the reflective branches of `interact_paraxial_rays`).

**File:** `optiland/raytrace/paraxial_ray_tracer.py` (`trace_generic`) and `optiland/paraxial.py` (`_interaction_matrix`): both branch on `surface_type == "paraxial"` and otherwise use radius and index. `BaseInteractionModel.interact_paraxial_rays` exists, and `Surface._trace_paraxial` calls it, but neither of these does. Still so on 0.7.1 and `master` 2c59d383 (2026-12-25), where the new `abbe_lens` surface has a branch of its own in both places. [optiland#865](https://github.com/optiland/optiland/issues/865) (open) plans a separate first-order model from real rays, which would see such a surface; `optic.paraxial` would not change.

**Symptom:** a flat surface with a phase profile that focuses at 100 mm: a real ray crosses the axis at 99.99995 mm, `paraxial.f2()` is -inf. The same for any custom `interaction_model`: the black-box surrogates (designs/blackbox/) get no focal length, f-number, exit pupil or Seidel sums, while every real-ray quantity matches Zemax. (Since 2026-12-23 the black boxes are not compared in Optiland at all, evaluation #225, so this no longer counts on their pages; it was found there.)

**Also the OPD (2026-12-05):** Optiland's reference sphere runs from the image point to the paraxial exit pupil, so a wrong exit pupil gives a wrong OPD wherever the focus is aberrated. In LSM54-850-in-system (the box plus a tube lens and a focusing lens, about 3 waves RMS of spherical aberration) Optiland puts the exit pupil 9.8 mm in front of the image, Zemax 74.7 mm: the OPD differs by up to 1.25 waves, and the Zernike, MTF and RMS wavefront rows follow. Given Zemax's exit pupil, Optiland's OPD of the same rays is within 0.0001 waves. The box alone focuses almost perfectly, so there it does not show.

**The model's own step had the wrong sign (2026-12-25; fixed on `master` by #1520):** `PhaseInteractionModel.interact_paraxial_rays` adds +y/f to the slope in transmission, where the real rays get -y/f; Optiland's test expects it, "to match the diffractive model". So calling the model in both places is not enough: tried on `master` (the 2x2 matrix from differences of rays through the model's step, as the ideal lens does for its vergence since [#1484](https://github.com/optiland/optiland/pull/1484)), f2 is -10 mm with the sign as it is, and 10 mm with it changed, and then the f-number, exit pupil and wavefront are right too. On `master` the sign also reaches an ideal lens behind a phase surface, as #1484 (ours) takes the vergence from the surfaces before the lens: phase lens f = 200 mm, ideal lens f = 50 mm 10 mm behind, 4 mm beam: 0.024 waves peak to valley on the axis, 0.0005 with the sign changed. That is not a step back: 0.7.1, without #1484, gives 0.024 too. The issue text says so.

**Repro:** [`repro_paraxial_ignores_interaction_model.py`](repro_paraxial_ignores_interaction_model.py): a phase surface with f = 10 mm behind a stop, f2 -inf, exit pupil 18 mm in front of the image and not 50, wavefront 8.848 waves peak to valley and not 9.052. With PR #1681: f2 10, exit pupil 50 mm in front, 9.052 waves.

## 46. The Zemax reader ignores the pupil apodization (GFAC) — CONFIRMED, fixed on main

**Tracked in:** [#117](https://github.com/raycrafter-optical-design/evaluation/issues/117).

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1278](https://github.com/optiland/optiland/issues/1278) and [PR #1279](https://github.com/optiland/optiland/pull/1279), filed 2026-12-06 after a search found no existing report ("GFAC", "apodization zemax"). **PR merged 2026-12-08** (697c6dd3).

**File:** `optiland/fileio/zemax/reader/parser.py`: no `GFAC` entry in the operand table, so the line is skipped without a warning.

**Symptom:** `GFAC 1 1` (Gaussian, factor 1: amplitude exp(-rho^2)) loads as an evenly lit pupil. On the repro's singlet the axial MTF at 50 /mm is 0.0668 as read and 0.0565 with the Gaussian. Of our designs made in Zemax, SMOD4.5 is apodized (`GFAC 1 1`): its two Optiland "RMS spot against field" rows fail by 44 % and 87 % against Zemax's operand, which weights each ray by intensity (#120). The black-box lenses LSM54-850 and LSM04-BB are apodized too (rebuilt here with the apodization set by hand).

**Fix:** read `GFAC <factor> <type>`; type 1 becomes `GaussianApodization(sigma=1 / (2 sqrt(G)))` (Zemax's intensity exp(-2 G rho^2) equals Optiland's exp(-rho^2 / (2 sigma^2))); type 2 (cosine cubed) warns. Patches: [`patches/zemax_reader_apodization.master.patch`](patches/zemax_reader_apodization.master.patch) (against main 2dfdd34) and [`patches/zemax_reader_apodization.0.6.3.patch`](patches/zemax_reader_apodization.0.6.3.patch), with a test that fails without the fix.

**Repro:** [`repro_zemax_reader_apodization.py`](repro_zemax_reader_apodization.py).

## 47. With an apodized pupil, the FFT PSF's Strehl ratio is against an evenly lit pupil — CONFIRMED (by design)

**Tracked in:** [#118](https://github.com/raycrafter-optical-design/evaluation/issues/118).

**Upstream:** will not be filed (decided 2026-12-25): it is a different definition, stated in Optiland's docstring, and RayCrafter computes its own Strehl ratio. No existing report found (searched "strehl apodization", "strehl normalization"). Same on main 2dfdd34.

**File:** `optiland/psf/fft.py`, `FFTPSF._get_normalization`: the peak of a pupil of uniform amplitude, as its docstring says.

**Symptom:** a perfect lens with a Gaussian beam, 1/e^2 at the rim, has Strehl ratio 0.4002 (the square of the mean amplitude, (1 - 1/e)^2 = 0.3996); Zemax gives 1, as it takes the perfect lens with the same beam. On the LSM black boxes, "Strehl ratio, FFTPSF as it comes" is 0.598 below Zemax's; divided by the apodized reference it matches to 0.006.

**Repro:** [`repro_strehl_apodized_reference.py`](repro_strehl_apodized_reference.py). No PR: which reference a Strehl ratio uses is the maintainers' choice; the report asks for it to be stated, or an option.

## 48. The RMS spot ignores the pupil apodization — CONFIRMED (cause located)

**Tracked in:** [#133](https://github.com/raycrafter-optical-design/evaluation/issues/133).

**Upstream:** **released in 0.7.0 (2026-12-20).** [#1361](https://github.com/optiland/optiland/issues/1361) and [PR #1362](https://github.com/optiland/optiland/pull/1362) (ours), filed 2026-12-14; the PR was merged 2026-12-15. No earlier report found (issues, PRs and discussions; #879, a weighted wavefront RMS, is related). Same on 0.6.3 and main a2586a3b.

**File:** `optiland/analysis/spot_diagram/core.py`, `SpotDiagram.rms_spot_radius`: `sqrt(mean(x**2 + y**2))`, unweighted, as is the centroid; `RmsSpotSizeVsField` uses it.

**Symptom:** a singlet with a Gaussian beam (1/e^2 at the rim): RMS spot 82.341 µm with and without the apodization, 54.438 µm with the rays weighted by their intensity, as Zemax's `RSCE` weights them. "RMS spot against field, RmsSpotSizeVsField as it comes" fails by 38 % on LSM54-850-in-system, 86 % on LSM54-850 and 88 % on LSM04-BB. Weighting Optiland's own hexapolar rays (10 rings) by the beam leaves 6.5 %, 6 % and 10 %, which is the ring weighting of "Meanings that differ"; weighted with Zemax's pupil sampling too, they match (the rows "from Optiland's rays").

**Repro:** [`repro_spot_ignores_apodization.py`](repro_spot_ignores_apodization.py). The fix (PR #1362, patches `patches/spot_rms_apodization.*.patch`) weights the centroid and RMS radius by the apodization alone, not by coating or absorption losses. Off axis, `RmsSpotSizeVsField` still measures about the chief ray and Zemax's RMS about the centroid, which the fix does not change.

## 49. The Zemax writer silently drops apertures it has no record for — CONFIRMED (cause located)

**Tracked in:** [#218](https://github.com/raycrafter-optical-design/evaluation/issues/218).

**Upstream:** **released in 0.7.1 (2026-12-22).** Ours, filed 2026-12-22: [#1418](https://github.com/optiland/optiland/issues/1418), fix in [PR #1419](https://github.com/optiland/optiland/pull/1419) (merged). No earlier report found (searched "polygon aperture zemax", "aperture silently dropped", "save_zemax_file aperture", "UnionAperture export"; again on 2026-12-22). Same on 0.6.3, 0.7.0 and master ac229d06. RayCrafter reads a rectangle from an Optiland JSON file again; it refuses an ellipse because it has no such aperture.

**File:** `optiland/fileio/zemax/writer/encoder.py`, `ZemaxFileEncoder._encode_physical_aperture`: an aperture that is none of the kinds it knows falls through.

**Symptom:** a `PolygonAperture`, or a union such as a disc and a rectangle, is left out of the `.zmx` with no error or warning, so the file describes an unclipped surface. On 0.6.3 a `RectangularAperture` is also written as a circle and an `EllipticalAperture` dropped; [PR #954](https://github.com/optiland/optiland/pull/954) fixes those two in 0.7.0.

**Repro:** [`repro_zemax_writer_drops_apertures.py`](repro_zemax_writer_drops_apertures.py).

**Fix:** raise `NotImplementedError` naming the surface and aperture type, and write no file; an `UnclippedAperture` blocks no rays and is still left out silently. An error rather than a warning because the file would be a different lens, and the writer already raises for a geometry it cannot write; the CODE V writer warns, so the maintainers may prefer that. [`patches/zemax_writer_unsupported_apertures.master.patch`](patches/zemax_writer_unsupported_apertures.master.patch) (with tests; against `master` ac229d06) and [`.0.6.3.patch`](patches/zemax_writer_unsupported_apertures.0.6.3.patch).

## 50. Aspheres warn "invalid value encountered in sqrt" for rays that miss them — CONFIRMED (cause located)

**Tracked in:** [#223](https://github.com/raycrafter-optical-design/evaluation/issues/223).

**Upstream:** filed 2027-01-01 (ours): [optiland#1686](https://github.com/optiland/optiland/issues/1686) and our fix, [PR #1687](https://github.com/optiland/optiland/pull/1687), both open. No duplicate was found (searched 2026-12-25 and 2027-01-01: "invalid value encountered in sqrt", "RuntimeWarning", "RuntimeWarning sqrt asphere", "EvenAsphere warning", "odd asphere warning", "missed ray warning", "_base_terms"). Same on 0.7.1 and `master` 09eafd76.

**File:** `optiland/geometries/newton_raphson.py`, `_solve_distance_primal`: the iteration takes the sag beyond the base conic, the square root of a negative number (`EvenAsphere._base_terms`, and the same line in the odd asphere and the polynomial).

**Symptom:** a `RuntimeWarning` on a NumPy trace in which a ray misses an odd asphere, or a polynomial, Chebyshev or Zernike surface. An even asphere is quiet in a trace through the compiled plan (0.7.0 on), and warns once another surface keeps the trace off it, as in RayCrafter. The rays are rightly lost (NaN); only the warning is wrong, and a sphere is quiet. RayCrafter quietens it with `_QuietEvenAsphere` (its `optiland_fix.md`); with the patch its test passes without that class.

**Repro:** [`repro_even_asphere_sqrt_warning.py`](repro_even_asphere_sqrt_warning.py). **Fix:** the iteration under `be.errstate(invalid="ignore")`, one place for all these surfaces: [`newton_missed_ray_warning.master.patch`](patches/newton_missed_ray_warning.master.patch) (on `master` 09eafd76; it also covers the retry of an even asphere that optiland PR #1598 added after 0.7.1), [`.0.7.1.patch`](patches/newton_missed_ray_warning.0.7.1.patch).

## 51. The Zemax reader misreads a legacy `WAVL` line — CONFIRMED, fixed in 0.7.0

**Tracked in:** [#224](https://github.com/raycrafter-optical-design/evaluation/issues/224).

**Upstream:** **released in 0.7.0 (2026-12-20).** [PR #1259](https://github.com/optiland/optiland/pull/1259) (ours), merged 2026-12-01. Nothing to file.

**Symptom:** old files list every wavelength on one `WAVL` line, with the weights on `WWGT`. 0.6.3 raises `IndexError` for one wavelength; of three it takes the second as the only wavelength and the third as its weight, with no warning.

**Cause:** the 0.6.3 reader (`ZemaxDataParser._read_wavelength`) treats `WAVL` like `WAVM <slot> <wavelength> <weight>`.

**Workaround:** none.

**Repro:** [`repro_zemax_legacy_wavl.py`](repro_zemax_legacy_wavl.py): 0.7.0 gives every wavelength with its weight.

## 52. Real ray aiming with "float by stop size" fills the stop's clear aperture, not its semi-diameter — CONFIRMED in Zemax

**Tracked in:** [#259](https://github.com/raycrafter-optical-design/evaluation/issues/259); the Zemax evidence is [#244](https://github.com/raycrafter-optical-design/evaluation/issues/244).

**Upstream:** filed 2026-12-29 (ours): [optiland#1590](https://github.com/optiland/optiland/issues/1590), closed. The maintainer agreed on 2026-12-30 and asked for a PR; it is [PR #1641](https://github.com/optiland/optiland/pull/1641) (ours, merged 2026-12-31, in no release yet; [`patches/floating_stop_aiming.master.patch`](patches/floating_stop_aiming.master.patch), on `master` 8e2a21b4). With it the three files match Zemax within 6e-9 mm, and the same rays are blocked. No duplicate found (issues, PRs and discussions, searched again 2026-12-29). Related, closed: [#1303](https://github.com/optiland/optiland/issues/1303) (whose fix kept the stop's own aperture first), [#928](https://github.com/optiland/optiland/issues/928) (the reader's floating-stop pupil) and [#1479](https://github.com/optiland/optiland/pull/1479), where the maintainer wrote on 2026-12-24, about an offset aperture, that an aperture on a surface should only define where rays may pass and should not move the pupil. Still so on `master` ee9bd032.

**File:** `FloatByStopStrategy.calculate_stop_radius` returns the stop surface's physical aperture (`r_max`, or the mean of `x_max` and `y_max`) before half the aperture value.

**Symptom:** with a floating stop whose clear aperture is not its semi-diameter, the paraxial pupil uses the stop diameter but the real rays fill the clear aperture. Zemax (OpticStudio 24.1.3, the probes `floating_stop_diam5_clap12p7` and `floating_stop_diam12p7_clap5`) fills the semi-diameter, and the clear aperture only clips: with DIAM 5 under CLAP 12.7 Optiland's on-axis marginal ray lands at -1.0712 mm at the image, Zemax's at -0.1820 mm; with DIAM 12.7 over CLAP 5 no ray is stopped, where Zemax's clear aperture stops 408 of 469. RayCrafter's import fills the stop to `DIAM` itself (raycrafter #557). No scored evaluation row.

**Repro:** [`repro_floating_stop_clear_aperture.py`](repro_floating_stop_clear_aperture.py), the first two Zemax files built by hand: the real aimers reach 12.700 and 5.000 mm on the stop, where Zemax's rays reach 5.000 and 12.700 mm. A third Zemax file, with the stop on the lens's back (`floating_stop_back_face_diam5_clap12p7`), gives the same answer.

**Fix (tried on `master` 2c59d383 and ee9bd032):** for a floating stop, return half the aperture value whatever aperture the stop has. Both aimers then give every ray of the three files within 2e-7 mm of Zemax's at the image, and the same number stopped (0, 408 and 0 of 469). Eight of Optiland's tests hold the present rule (on ee9bd032; #1590 names the five in `test_ray_aiming_initialization.py`). Only circular apertures were checked in Zemax.

## 53. The Seidel coefficients of an ideal lens are not 0 — CONFIRMED against Zemax, cause located

**Tracked in:** [#285](https://github.com/raycrafter-optical-design/evaluation/issues/285); the Zemax evidence is [#233](https://github.com/raycrafter-optical-design/evaluation/issues/233).

**Upstream:** [#1489](https://github.com/optiland/optiland/issues/1489) (ours, 2026-12-24). Our fix is [PR #1490](https://github.com/optiland/optiland/pull/1490), merged 2026-12-24, in no release yet.

**Symptom:** S5 (distortion) differs from Zemax's by 0.000572 on SMOD4.5 and by 0.001470 on scan_and_tube_lens_20240508, which both have an ideal objective. S1 to S4 match.

**Cause:** `ThirdOrderAberrations` treats a `paraxial` surface as one that refracts or reflects. `_DC_term` adds the change in the chief ray's squared slope, so S5 is wrong at any ideal lens that bends the chief ray. With another index behind the lens, or a reflective lens, S3 is wrong too.

**Repro and fix:** [`repro_seidel_ideal_lens.py`](repro_seidel_ideal_lens.py) (0.7.1 and `master` 10ee9b14); [`patches/seidel_ideal_lens.master.patch`](patches/seidel_ideal_lens.master.patch), which returns 0 from the five terms there. With it S1 to S5 match Zemax's to 4e-7 on both designs.

## 54. The paraxial exit pupil of an off-axis (decentred) parabola is taken about its vertex — CONFIRMED against Zemax, cause located

**Tracked in:** [#286](https://github.com/raycrafter-optical-design/evaluation/issues/286) (closed); the Zemax evidence is [#234](https://github.com/raycrafter-optical-design/evaluation/issues/234).

**Upstream:** not filed, and it will not be (decided 2026-12-25): Optiland already warns of it. No duplicate found (searched 2026-12-24: "off-axis parabola", "OAP", "exit pupil decenter", "exit pupil off-axis", "exit pupil decentered", "exit_pupil_point_gcs", "XPL", open and closed). Related, not the same: [#329](https://github.com/optiland/optiland/issues/329), [#1210](https://github.com/optiland/optiland/issues/1210), [#1110](https://github.com/optiland/optiland/issues/1110), [#984](https://github.com/optiland/optiland/issues/984). Still so on `master` 2c59d383.

**A documented limit, and Optiland warns of it** (found 2026-12-25; our reproduction had silenced warnings): every paraxial call here gives a `ParaxialDomainWarning` that the decentre is ignored, as `docs/developers_guide/folded_systems.rst` says, and [optiland#865](https://github.com/optiland/optiland/issues/865) (open) plans pupils from a real reference ray.

**Symptom:** for an off-axis (decentred) parabola, `paraxial.XPL()`, `XPD()` and `exit_pupil_point_gcs()` are those of the parent surface on its own axis (other decentred surfaces were not tried). On a 90 degree off-axis parabola (parent focal length F, beam D) they give the exit pupil F from the image and D across, at the decentred vertex, off the image-space axial ray. OpticStudio gives 4F/3 and 2D/3 (Thorlabs MPD129-G01: 33.8667 mm, 15.2383 mm), where Optiland's own real chief rays cross the axis too. So the reference sphere of `Wavefront` is not centred where the rays converge: 0.41 / 0.48 waves of OPD at 1 degree on MPD129 / MPD269 against Zemax's rays, 4e-6 / 5e-6 with the exit pupil put at OpticStudio's position. The rows "Focal length, f-number, exit pupil" of thorlabs_oap_MPD129-G01 and thorlabs_oap_MPD269-G01 fail on it; their fields are now small enough (0.006 to 0.012 degree) that the OPD does not show it. RayCrafter takes its exit pupil from a real chief ray (`overlays.exit_pupil_distance_mm`), as Zemax does; nothing to remove there when Optiland changes.

**Repro:** [`repro_oap_exit_pupil.py`](repro_oap_exit_pupil.py) (a made-up OAP, F = 25.4 mm; 0.7.1 and `master` 2c59d383 give the same): exit pupil 25.4000 mm away and 22.8600 mm across, where the real chief ray crosses the axis 33.8658 mm before the image; moving the exit pupil there changes the OPD at 1 degree by 0.405 waves at most, and its RMS from 16.713 to 16.718 waves.

## 55. `Distortion` behind a fold: the near-axis probe that sets the plate scale is lost in rounding — CONFIRMED against Zemax, cause located

**Tracked in:** [#231](https://github.com/raycrafter-optical-design/evaluation/issues/231).

**Upstream:** filed 2026-12-29 (ours): [optiland#1589](https://github.com/optiland/optiland/issues/1589), closed. On 2026-12-30 the maintainer asked for a PR with the default probe at 1e-5 and `Distortion`'s first sample at the same field; it is [PR #1640](https://github.com/optiland/optiland/pull/1640) (ours, merged 2026-12-31, in no release yet; [`patches/distortion_after_fold.master.patch`](patches/distortion_after_fold.master.patch), on `master` 8e2a21b4), and gives 2.4e-6 % on the repro. The maintainer noted the same rounding when closing [#1210](https://github.com/optiland/optiland/issues/1210) that day. No duplicate found (searched 2026-12-25 and 2026-12-29: "distortion", "near axis", "plate scale", "fold mirror distortion", "near_axis", "distortion rounding", "distortion coordinate break", open and closed). Related, not the same: [#1322](https://github.com/optiland/optiland/issues/1322) (closed; robust aiming's near-axis chief rays, where the maintainer asked to leave the probe alone) and [#1217](https://github.com/optiland/optiland/pull/1217) (merged; distortion measured in the image surface's frame). `master` 2c59d383 makes the probe a parameter, `near_axis` (#1455, for 32-bit precision), with the same default of 1e-10, and gives the same numbers.

**Symptom:** `RotationalDistortionModel.fit` takes the plate scale from a chief ray at normalised field 1e-10, which moves the image point by about 5e-11 mm. Behind a fold the image plane's y axis lies along global z, where the coordinates are hundreds of mm, so rounding in the trace changes that move, and the scale: on scan_and_tube_lens_20240508 by 3.9e-14 mm (less than one unit in the last place of its 412 mm), 8.8e-4 of it. `Distortion` (f-tan and f-theta) and `GridDistortion` are then off by that fraction at every field. There the f-tan distortion is 0.088 percentage points off at every field (Fail); on SMOD4.5 the scale is 7.9e-5 off and the distortion 0.0079 (Partial). With the probe at 1e-5 the f-tan and f-theta curves match Zemax to under 1e-6 percentage points (3.9e-7 and 6.9e-7), as they do unfolded, and the grid distortion read at Zemax's grid points matches too (0.479540 against Zemax's 0.47954 %, 1.751212 against 1.751211 %; checked 2026-12-25 with `_NEAR_AXIS` patched in a scratch venv).

**Repro:** [`repro_distortion_after_fold.py`](repro_distortion_after_fold.py) (an ideal lens, f = 12.5 mm, the fold 5000 mm from the origin; 0.7.1 and `master` ee9bd032 give the same): -0.0516 % at 5 degrees behind the fold, where it should be 0 (and 0.0516 % as `GridDistortion`'s largest); 0.0000 % unfolded, and 0.0001 % with the probe at 1e-7. Fix: a larger default probe (1e-6 to 1e-5 of the field: its third-order error is then below 1e-10 of the distortion), or one scaled to the image's distance from the origin. A larger probe alone moves the rounding to `Distortion`'s first sample, at normalised field 1e-10 (`linspace(1e-10, 1, num_points)`): with the probe at 1e-5 that sample reads +0.0516 % behind the fold, so it would need the same change. Reproduced independently 2026-12-25 (review of PR #310) with a different script: same -0.051573 %.

## 56. Coordinate breaks are not read or written in Zemax's order of tilts and decenters — CONFIRMED in Zemax, cause located

**Tracked in:** [#202](https://github.com/raycrafter-optical-design/evaluation/issues/202) (the issue to file and the pull request are drafted there).

**Upstream:** filed 2026-12-28 (ours): [optiland#1560](https://github.com/optiland/optiland/issues/1560) and the fix, [PR #1561](https://github.com/optiland/optiland/pull/1561), merged 2026-12-29, in no release yet. The patch: [`patches/zemax_break_order.master.patch`](patches/zemax_break_order.master.patch) (on `master` e85a39ad) and [`.0.7.1.patch`](patches/zemax_break_order.0.7.1.patch).

**Symptom:** with order flag (`PARM 6`) 0, Zemax decenters, then tilts by Rx.Ry.Rz; otherwise it tilts by Rz.Ry.Rx, then decenters (User's Manual, "The order flag"). The reader gives the three tilts to `CoordinateSystem`, which is Rz.Ry.Rx, and ignores the flag; the writer writes those angles as order-0 tilts and closes with their negatives, also at order 0. A break of order 0 tilted about two axes puts everything after it on the wrong axes, with no warning. Single tilts of order 0 are not affected.

**Checked in Zemax (2026-12-25, twice, with separate scripts):**
- Flag 0: 41 of our Zemax outputs hold global matrices (`surfaces.csv`) for a file with breaks. `master` is wrong on four (`oap_collimating_90deg`, both parabolic scan engines, `coordbrk_tilt_order`; 98 to 610 mm) and the patched reader agrees on all (3e-13 mm, axes to 6e-16).
- Flag 1, tilts: `cylinder_crossed_pair/perturbed/lens2_all.zmx` brings a lens back with a break of -1, 0, 3 degrees at flag 1. Rz.Ry.Rx gives Zemax's 662 rays at the image to 1.1e-11 mm; Rx.Ry.Rz is 0.033 mm off, and so is `master`.
- Flag 1, decenter after the tilts: the first probe of `parabolic_scan_engine` (`probes/pse_from_the_face.zmx`, 100 mm and 90 degrees at flag 1): Zemax's chief ray meets the paraboloid at y = 100 mm; decentered first it would miss it.
- Again on 2026-12-28, on `master` e85a39ad, which computes its rotation matrices in a new way: of 52 outputs with global matrices, `master` is wrong on six (the four, `send_light_back_tilted` by 0.20 mm and `cube_return_pass_tilted_mirror` by 0.05 mm) and the patched reader agrees on all (5e-13 mm, axes to 1e-15).
- Not run in Zemax: a flag-1 break with both a decenter and several tilts, and `SCBD` order 1.

**Repro:** [`repro_zemax_break_tilt_order.py`](repro_zemax_break_tilt_order.py), the same on 0.7.1 and `master` 2c59d383: a collimating off-axis parabola with tilts -90, -90 gives NaN, a focusing one turned 45 degrees misses its focus by 1.2e5 µm, the way back with order flag 1 does not return, and a saved tilted surface has the wrong axes in Zemax.

**Also seen, a separate fault, not in the patch:** the writer saves the surfaces behind a tilted one in the wrong place, for a single tilt too. It writes the thickness on the tilted surface, before the return break, so Zemax takes it along the tilted axis (10 mm behind a 0.3 rad tilt: 2.96 mm sideways and 0.45 mm short), and it does not use the surface's `z`. A file with breaks loads with every thickness 0 and its positions in `z`, so saving it again puts all its surfaces at one z: none of 30 such files came back from a save and load, on `master` or with the patch. The fix is to write each surface's position from its coordinate system, with the thickness on the return break. It saves no design of ours: RayCrafter writes its own breaks.

## 57. The Zemax reader fails on a conic pickup from a flat surface — CONFIRMED (cause located)

**Tracked in:** [#363](https://github.com/raycrafter-optical-design/evaluation/issues/363) (the issue to file and the pull request are drafted there).

**Found on:** `double_pass_relay_1300nm` ([#5](https://github.com/raycrafter-optical-design/evaluation/issues/5)).

**Upstream:** not filed; the issue and a PR are ready, and wait for the second reading. No report found (issues, PRs and discussions searched 2027-01-01). Related: [#1254](https://github.com/optiland/optiland/issues/1254) and [PR #1388](https://github.com/optiland/optiland/pull/1388) (merged; added the reader's pickups). Still so on `master` 09eafd76.

**Symptom:** `load_zemax_file` raises `AttributeError: 'Plane' object has no attribute 'k'` on a file with a `PKUP` whose source surface is flat, even with a conic of 0.

**Cause:** the reader makes a flat `STANDARD` surface a `Plane`, but `_resolve_conic` still adds a `conic` pickup, and `Pickup._get_value` reads `surface.geometry.k`.

**Workaround:** none. Optiland's column says it cannot read the file; RayCrafter's own importer loads it.

**Fix in the patch:** [`patches/zemax_flat_conic_pickup.master.patch`](patches/zemax_flat_conic_pickup.master.patch) (on `master` 09eafd76; applies to 0.7.1 too): keep the conic in the file, with a warning unless both surfaces are flat. Reading a plane's conic as 0 was rejected: a curved surface that picks up -1 from a flat one would silently get 0.

**Repro:** [`repro_flat_surface_conic_pickup.py`](repro_flat_surface_conic_pickup.py) (0.7.1 and `master` 09eafd76), with the same file without the pickup as a control.

## 58. Database tables with a wavelength written twice or out of order cannot be used — CONFIRMED (cause located)

**Tracked in:** [#338](https://github.com/raycrafter-optical-design/evaluation/issues/338).

**Upstream:** filed 2026-12-29 (ours): [optiland#1592](https://github.com/optiland/optiland/issues/1592), closed by [PR #1599](https://github.com/optiland/optiland/pull/1599) (another user's), merged 2026-12-30, in no release yet. On `master` 8e2a21b4, 29 of the 44 files can be used, all 10 glasses among them; the 15 with two different values at one wavelength still raise, on purpose. No other report found (issues, PRs and discussions searched 2026-12-29). The database Optiland copies has the same rows; its [issue 92](https://github.com/polyanskiy/refractiveindex.info-database/issues/92) (another person's) reports many of the out-of-order ones.

**Symptom:** 44 files, 10 of them glasses (L-BAL35P, Hikari's NICF and NIFS, LZOS's CTK8 and OF1), load but raise `ValueError: Sample wavelengths must remain distinct and increasing` when asked for n or k, and so when a ray is traced. 0.6.3, 0.7.0, 0.7.1 and `master` ee9bd032.

**Cause:** slips in the source tables, which `interpolate_linear` refuses. Dropping exact copies and sorting makes 29 files readable, all 10 glasses among them; 15 have two values at one wavelength.

**Workaround:** none here (no design uses these glasses). RayCrafter tidies the rows itself (`glass_catalogues.rows_in_order`).

**Repro:** [`repro_glass_tables.py`](repro_glass_tables.py) (0.7.1 and `master` ee9bd032), with N-BK7 as the control.

## Meanings that differ from Zemax's (not bugs), found with the TWINKLE designs

- **RMS wavefront:** `OPD.rms()` and `RmsWavefrontErrorVsField` keep piston and tilt, and weigh hexapolar rays equally. Zemax's default removes piston and tilt. On the scan lens axis: 0.157 against 0.0730 waves. From Optiland's OPD, with Zemax's meaning: 0.0730. On the parabolas the even weighting is nearly all of it (at 1 deg, waves: MPD129-G01 17.515 as it comes, 17.403 without piston and tilt, 16.220 with the rings also weighted by area, Zemax 16.221; MPD269-G01 23.470, 23.404, 21.801, Zemax 21.733).
- **Strehl:** `FFTPSF` and `HuygensPSF` include light the glass absorbs. The tube lens is perfect to 2.5e-5 waves and gives 0.99817, its glass transmission (0.99817). Divided by it, 1.0000.
- **RMS spot:** equal weights on hexapolar rings overweight the pupil's edge (8 % on the scan lens at 6 rings). `RmsSpotSizeVsField` as it comes is 48 % off on the tube lens for the same reason: with 3, 6, 10 and 30 rings its RMS spot is 3.33e-5, 2.75e-5, 2.50e-5 and 2.26e-5 against the converged 2.146e-5 (quadrature). A sampling choice, not a bug; the rows *RMS spot against field, RmsSpotSizeVsField as it comes* of twinkle_scan_lens, twinkle_tube_lens and others show it.
  **It is also about the chief ray, where Zemax's `RSCE` is about the centroid** (2026-12-23, Optiland 0.7.1): on organgrinder_75mm_scan_lens at 11 deg it is 54 % off as it comes. With `reference="centroid"`, a dense uniform pupil (150 across) and the apertures removed, as `RSCE` counts stopped rays, Optiland's own `SpotDiagram` agrees with Zemax to 0.4 % or better at the axis, middle and edge of the field on all 15 designs that have the row (the parabolas' on-axis spots, about 1e-14 mm, are rounding). On US005899585_Example01P at 21.6 mm it is 59 % off as it comes, and 67 % until the stopped rays are counted, then 0.2 %.
- **What an RMS counts:** Zemax's RMS operands and RMS analyses count the rays an aperture stops; Optiland's count only the rays that get through. On the TWINKLE excitation path, whose 1 mm aperture stops 270 of 331 rays, Optiland gives Zemax's RMS through focus to 1e-10 when every ray is counted.
- **Not Optiland's:** on SMOD4.5, Zemax's own RMS spot operand (`RSCE`) is 27% to 46% below the RMS of Zemax's own traced rays, which Optiland reproduces exactly. Cause not located; possibly how Zemax treats the paraxial (ideal) surface in its operands. **Located (2026-12-05):** the file's Gaussian apodization (`GFAC 1 1`). Zemax's operand weights each ray by its intensity; weighted so, Zemax's own rays give 0.1108 against the operand's 0.1091 µm on the axis and 1.0670 against 1.0677 µm at 10 deg (entry 46; found on the black-box lenses).

---

## Smaller observations / things that were *not* bugs

- **UTF-16 `.ZMX` files load fine.** I transcoded to UTF-8 preemptively, but `load_zemax_file` reads the original UTF-16 file directly (21 surfaces). The transcode step in `load_system.py` can be removed.
- `op.info()` lists the paraxial surface as **"Planar"**. The surface is actually a `ThinLensInteractionModel` with f = 12.5, so this is only a display issue. It would be clearer as "Paraxial (f=12.5)".
- `surface.semi_aperture` is `None` for surfaces with no physical aperture, but `op.info()` prints a computed semi-aperture. There's no obvious public accessor for the computed (floating) semi-diameter.
- `COORDBRK` surfaces are absorbed into neighbouring surfaces' coordinate systems, so optiland surface indices differ from Zemax indices after each coordinate break. That's not a bug, but it isn't documented on import and it's easy to get wrong.
- The 3D viewer (`draw3D`) opens a VTK desktop window only. For web output I rendered offscreen and exported glTF with `vtkGLTFExporter`.
- There is no STEP export.
- `Optic.trace(Hx, Hy, wavelength, num_rays, distribution)` argument order is easy to get wrong (my mistake, not a bug).

## Priority for fixing

(Issues 5 to 10 were added with the TWINKLE designs, 11 from RayCrafter. For those, 8 matters most: it blocks every PSF-based comparison on tilted systems, and 5 and 7 are silent wrong answers.)

1. **Issue 3** (paraxial lens off-axis OPD). Fixed on `master` (2026-12-24); waits for a release.
2. **Issue 1** (thin lens with N < 0). Released in 0.7.0 for real rays.
3. **Issue 2** (paraxial engine with folds). This blocks distortion and grid distortion on folded files. The workaround is to unfold.
4. **Issue 4** (comments). Cosmetic, but needed for usable prescription reports.
**On `master` cd18f23f (2026-12-31):** [PR #1626](https://github.com/optiland/optiland/pull/1626) fixes the first half: a tilted system built in Optiland now keeps its positions through a save and load. A file *loaded* with breaks, saved again, still has its surfaces at one z. Not filed.
