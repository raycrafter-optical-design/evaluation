# Black boxes: handover (2026-12-05)

For whoever adds RayCrafter to the black-box pages, a person or a coding agent. Read
`CLAUDE.md` (in particular "Kinds of design", "Failures must be prominent" and the rules on the
RayCrafter pin) and the `log.md` entries of 2026-12-04 and 2026-12-05 on black boxes first.
Delete this file once the RayCrafter column is on all four black-box pages.


## Where things stand

- **Evaluation:** every black-box issue (#26 to #34) is closed. Four designs in
  `designs/blackbox/`: SL50-2P2, LSM54-850 and LSM04-BB (each box on its own) and
  LSM54-850-in-system (the LSM54-850 box with a tube lens, ACT508-500-B pair, and a focusing
  lens, AC508-075-B, inserted behind it). Each has a Zemax run, Zemax's 2D layout, and the
  surrogate in Optiland compared with Zemax.
- **The pages have no RayCrafter column yet.** Where RayCrafter's layout and rows will go, they
  say "RayCrafter cannot load a black box yet (raycrafter #266)" (`pages/blackbox_page.py`,
  `NOT_IN_RAYCRAFTER`, `layouts_html`, `raycrafter_html`).
- **RayCrafter:** PR #267, merged into `dev` as af5abd2 on 2026-12-05, makes the three surrogates parts,
  listed under the vendor "Whitebox" as "Thorlabs LSM04-BB", "Thorlabs LSM54-850" and
  "Thorlabs SL50-2P2" (`raycrafter/lenscatalog/whitebox.py`, packaged in
  `lenscatalog/data/whitebox.json.gz`). It was reviewed and the review answered (ccdd2c4).
  The two GUI-width test failures on CI are raycrafter #262, not the black box.
- **Optiland problems found** with black boxes: #117 (reader ignores GFAC), #118 (Strehl
  reference), #119 (paraxial trace ignores interaction models), #133 (RMS spot ignores
  apodization). All were checked independently and are ready for Rob to file. The review of
  the black-box work (2026-12-05, PR bb-review) re-ran the four repros on 0.6.3 (same output),
  re-checked that the in-system OPD agrees given Zemax's exit pupil (9e-5 waves), and found that
  #133, not ring weighting, is most of the "RMS spot as it comes" failure on the LSM boxes.


## Wait for

1. ~~RayCrafter PR #267 merged into `dev`~~ (done, af5abd2).
2. The black-box work merged into the main `evaluation` clone, and the other session (the
   `/zemax-loop`) finished, so that only one session moves the pin.


## Steps

1. **Move the pin** in `pyproject.toml` to the head of RayCrafter's `dev` (CLAUDE.md: always the
   latest). This is a full round: re-run every design's RayCrafter analysis, rebuild all pages,
   and commit them together on a branch with a pull request. Suggest a review of the moved
   verdicts (CLAUDE.md, "Review"). It may be simplest to do the pin move as its own pull request
   first, then the black-box column on top of it.
2. **Check that RayCrafter's surrogate is the one validated here.** `whitebox.package` keeps the
   whole surrogate file. Compare each packaged surrogate (`whitebox.surrogate(part)`, or the
   `surrogate` record in `whitebox.json.gz`) with `blackbox_files/surrogates_range/<lens>.json`
   (by content, e.g. a SHA-256 of the canonical JSON). If they differ, stop and say so: the page
   would otherwise validate a different fit. Record the hash in the results.
   *Note:* `blackbox_files/` is not in git. It is in the main Dropbox clone of `evaluation`
   (ignored there by `/blackbox_files/` in `.git/info/exclude`). In a worktree, symlink it (and
   each `designs/blackbox/*/vendor/`) from that clone; a symlink is not matched by those
   folder-only ignore patterns and shows as untracked, so never `git add -A`.
3. **Build each design in RayCrafter from parts**, as a user would. RayCrafter cannot read the
   vendor's file (it holds an encrypted `.ZBB`), so do not try `Bench.load_zmx` on it (that is
   still Optiland's Fail row). Instead, write `evaluation_tools/blackbox/raycrafter_bench.py`:
   - `Bench(empty=True)`, then
     `bench.add_lens("Thorlabs LSM54-850", front_z_mm=..., vendor="Whitebox")` (the part keys
     are "Thorlabs LSM04-BB", "Thorlabs LSM54-850", "Thorlabs SL50-2P2"; check with
     `search_lenses`). `add_lens` moves a lens to the nearest place with room, so check the
     returned `front_z_mm` is the one asked for. Place the box so its input plane is where
     Zemax's surface 1 is, from `Zemax_reference_output/own_fields/system.json`, exactly as
     `surrogate_system.build_like_zemax` does for Optiland. The RayCrafter test helper
     `tests/test_unit/test_black_box_part.py::bench` shows the offsets
     (`surrogate.lens_front_z_mm`, `surrogate.image_z_mm`).
   - Beam diameter, field angles and wavelengths as in Zemax's run (`fields.csv`, `system.json`).
     Gaussian beam profile with the file's `GFAC` (the runs record it). RayCrafter's fill factor
     is the 1/e^2 diameter over the edge's, so Zemax's amplitude exp(-G rho^2) is F = 1/sqrt(G):
     F = 1 for `GFAC 1 1` (LSM54-850, LSM04-BB, in-system); SL50-2P2 is evenly lit.
   - Image plane where Zemax's image is.
   - In LSM54-850-in-system, add ACT508-500-B twice and AC508-075-B at the positions in
     `zemax_analyses.json` (`inserted_surfaces`). The **first** ACT508-500-B is turned round
     (its R = 2471 mm side towards the box), the second is as catalogued, so their crown sides
     face; the AC508-075-B is as catalogued. The review checked these against RayCrafter's
     Thorlabs catalogue: radii, thicknesses, glasses and 25.4 mm semi-diameters agree to every
     digit. The rims are what clip the scan: check RayCrafter blocks the same rays (Zemax: 46 of
     331 at 14.5 deg).
   - RayCrafter refuses Seidel sums for a box (PR #267): that is a Fail row with its message,
     as Optiland's is.
   Any step a user could not do in RayCrafter (a setting it lacks) is a Fail row, not a workaround
   ("Failures must be prominent").
4. **Compare with the existing Zemax runs** (no new Zemax run is needed). Reuse
   `from_zemax/compare_raycrafter.py` (`compare_fields`, `overlay_figures`) with a bench made by
   step 3 instead of `open_bench`; it may need a parameter to accept a ready bench. Write
   `raycrafter_analysis/zemax_comparison.json` in each design, scored at the surrogate's limits
   (`tolerances.SURROGATE`, as the Optiland rows are; log.md 2026-12-05 "held to the limits of
   #33"). That file is over 1000 lines already (1417): add new code in a new module.
5. **Pages:** in `pages/blackbox_page.py`, fill `layouts_html` with RayCrafter's 2D layout
   (`Bench.plot`) under Zemax's at the same scale, and `raycrafter_html` with the rows. Remove
   `NOT_IN_RAYCRAFTER` and its mentions in each design's `lede` and `not_working` once all four
   are done, and "RayCrafter is not compared yet" in `pages/section_pages.py` (the black-box
   intro). RayCrafter's failures go in the "Not working" box and the lede. The counts: the
   black-box tile has only a "Surrogate" line (`section_pages.tile_counts`); add RayCrafter's
   (`landing.py` and `scoreboard.py` already take a design's `raycrafter_counts`).
6. **Expect** (from the Optiland comparison, not yet seen in RayCrafter): rays at the image to
   about 1e-6 mm; RayCrafter's own paraxial numbers come from the box's 2x2 matrix
   (`core/black_box_paraxial.py`, its workaround for #119), so the first-order rows that fail in
   Optiland may match. RMS spot: RayCrafter weights by intensity, as Zemax's `RSCE` does.
   RMS wavefront: Zemax weights by amplitude (log.md 2026-12-05, SMOD4.5), RayCrafter by
   intensity, so expect a difference there and name its cause.
7. Run `build_summary.py`, `uv run pre-commit run --all-files` and `uv run pytest`; add a unit
   test for `raycrafter_bench.py` on a synthetic surrogate; update `README.md` (Layout); add a
   `log.md` entry; post a hand-off on raycrafter #266 and a new evaluation issue for the column.
