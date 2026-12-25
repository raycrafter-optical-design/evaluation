# Optiland analysis: double_pass_relay_1300nm

Optiland 0.7.1 on `../back prop start.zmx`. Its reader crashes on the file, so there is nothing to
trace. Regenerate with `analyze_zmx` on this design (see the root README).

| File | What it is |
|---|---|
| `results.json` | `analyze_zmx`: Optiland's message (`import_refused`) and the prescription as the file has it |
| `zemax_comparison.json` | `compare_optiland`: the same message, so nothing else is compared |
| `back prop start_utf8.zmx` | The copy of the Zemax file Optiland is given |

**What stops it.** Surface 25 picks up the conic constant of surface 24 (`PKUP`). Both are flat, and
Optiland's `Plane` has no conic constant (`AttributeError: 'Plane' object has no attribute 'k'`).
Optiland's `master` of 2026-12-25 (2c59d383) has the same code.

**What it does without that** (tried on a copy with the `PKUP` lines taken out, not kept here). It
loads configuration 2, and its rays agree with Zemax's stored semi-diameters up to surface 33. That
surface picks up its material, air, from a coordinate break. Optiland warns that this pickup is not
kept, and uses the file's placeholder glass (index 1.48 at 1.3 um) for all the air up to the next
lens, so its rays are wrong from there on. With the placeholder taken out too, its largest ray heights
are the stored ones at surfaces 15, 46 and 50 (to 1e-5 mm), and at the image 1.802 mm, which is right
(the edge ray is not the highest there: `../zemax_analyses.md`). It reads configuration 2 only.
