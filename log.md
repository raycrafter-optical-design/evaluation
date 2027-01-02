# Decision log

## 2026-11-25: Evaluation as its own repo with committed HTML summaries
**Decision:** Evidence for Optiland/RayCrafter vs Zemax lives in this repo, one folder per design. A Python script generates each design's HTML summary and the landing page; the output is committed and served by GitHub Pages from the root.
**Why:** The two Claude Artifacts would pollute Rob's account as designs accumulate; the repo should hold the ground truth. Committed output means Pages needs no build step (as in RayCrafter-docs). Hand-written HTML rejected because numbers would drift from the data.

## 2026-11-29: RayCrafter runs here, with one owner for each thing (#3)
**Decision:** RayCrafter owns its calculations; this repo imports it, pinned to a commit recorded in
each result, and owns the Zemax evidence and verdicts. Optiland and RayCrafter are compared in
separate columns. Problems are described once, in `optiland_issues_found.md`; file preparation stays
here until RayCrafter needs it. SMOD4.5 first. Rob agreed.
**Why:** the two repos were already drifting: pages showed Optiland's wavefront wrong off axis
while RayCrafter had corrected it, and one problem was described in both. Reimplementing RayCrafter
here would let them differ unnoticed.

## 2026-12-01: Designs sorted by where they were made: `from_zemax` and `from_raycrafter`
**Decision:** `designs/from_zemax/<name>/` holds designs made in Zemax (Optiland and RayCrafter must
  read the `.ZMX` as Zemax does). `designs/from_raycrafter/<name>/` will hold `.raycrafter`
  projects, where RayCrafter must export a `.zmx` that Zemax traces to RayCrafter's numbers. The
  verdict for those is Zemax's output on the exported file, run by a person. The code is split the
  same way (`evaluation_tools/from_zemax/`, `pages/`).
**Why:** the two kinds have different sources of truth, so mixing them in one folder would hide
  which is which. Alternatives rejected: a second top-level folder (lopsided), kind only in
  `design.json` (invisible in the tree), and an export-and-reload check alone (the reader and writer
  can share a mistake). The old page addresses stay as redirects, as other projects' issues link to
  them.
**Supersedes:** the decision in `../Zemax_interop_plan.md` that RayCrafter's ZMX checks are not
  written up as pages here: designs made in RayCrafter are.

## 2026-12-01: One script makes the Zemax reference for every from-Zemax design
**Decision:** `make_zemax_reference.py`, run by a person on the Zemax PC, writes
`Zemax_reference_output/` in one layout. Output that came with a design is now in
`Authors_reference_output/`. Which analyses, and which tool each one tests, is in the design's
`zemax_analyses.md`. The TWINKLE scan and tube lenses are first. Rob asked for this.
**Why:** authors' plots differ between designs, have to be digitised, and some designs have none.
Numbers of Optiland and RayCrafter are compared with the same Zemax run, in separate columns.

## 2026-12-01: The exported .zmx sits beside its .raycrafter, tied by fingerprints
**Decision:** designs made in RayCrafter hold `<name>.raycrafter` and `<name>.zmx` side by side (no
`raycrafter_export/`). `export_zmx.py` alone writes the `.zmx` and a `zmx_export.json` with both
fingerprints. pytest exports again and compares; a pre-commit hook and `make_zemax_reference.py`
check the fingerprints. Rob asked for one folder and for no drift.
**Why:** a Zemax run on a stale export would be evidence for the wrong design, unnoticed.

## 2026-12-02: Zemax's own consistency is checked before it scores a tool
**Decision:** for every field, the RMS of Zemax's own traced rays (weighed by area) is set beside
Zemax's RMS operand. Where they differ by more than 10% (so far only SMOD4.5, up to 46%), the
operand is not used to score a tool, and the page says so.
**Why:** a "fail" against Zemax should mean the tool is wrong. Both numbers are Zemax's, so where
they disagree neither can be the reference.

## 2026-12-02: No dev branch; pull requests and review for anything that can change a verdict
**Decision:** only `main`, which Pages publishes. Small changes go straight on; larger ones, and any
change to verdicts, tolerances, Zemax readers or the RayCrafter pin, on a short-lived branch with a
pull request reviewed by the other person or a fresh agent. Upstream reports are reviewed by
re-running the repro. Reference output is guarded by a pre-commit hook. The layout is described in
README alone. Optiland material moved to `upstream/`. Rob decided, as a collaborator joins.
**Why:** nothing is released here, so a `dev` branch would only make the site lag. Verdict code is
where a bug silently misleads every page. Two layout trees had drifted apart.

## 2026-12-02: Code review on request, not for every pull request
**Decision:** pull requests no longer need a review before merging; CI runs on each. Agents suggest
a review (by the other person or a fresh agent) for a large or significant change, especially to
verdicts or the RayCrafter pin, and the human decides. Upstream reports are still re-checked.
**Why:** reviewing every pull request was slow and expensive for the risk. Rob decided.
**Supersedes:** 2026-12-02, "No dev branch; pull requests and review for anything that can change
a verdict" (its review part only).

## 2026-12-02: Two more designs, and what the Zemax run records for them
**Decision:** `paraxial_excitation_chamber` (model glass, image inside it, image-height fields) and
`relay_custom_spha` (ignored surfaces, stop in air) are added. The run also tabulates glass
indices (a model glass with and without dPgF), records which surfaces a file flags as ignored
beside what Zemax says, and can repeat a design's own fields with afocal image space.
**Why:** they test what RayCrafter inferred while learning to import them (raycrafter #177 to #183).
Rob asked.

## 2026-12-02: What the verdicts do where a ratio or a point-by-point comparison means nothing
**Decision:** first-order numbers: an exit pupil Zemax writes as >1e8 and the tool as infinite, or
within 1 um of the image in both, is set aside and the row says so. Ray fans are compared only at
pupil points both give (interpolation added nm). Where Optiland's default wavefront refuses a
system, the refusal fails its own row and the rest use `strategy="centroid"`.
**Why:** needed by the chamber and relay designs. The fan change moves no earlier design's verdict.

## 2026-12-02: The relay is compared with RayCrafter's image 1 mm behind Zemax's
**Decision:** `relay_custom_spha/raycrafter.json` carries Zemax's rays 1 mm on, in straight lines,
before the ray fan is compared; RMS spot is not compared.
**Why:** RayCrafter makes an aperture of a stop in air and will not put its image closer than 1 mm.

## 2026-12-02: Failures on the file as authored are scored and shown first
**Decision:** where a tool cannot represent part of a file, it is still compared with Zemax on that
file and the failure is shown prominently; adjusted systems are extra (CLAUDE.md, "Failures must be
prominent").
**Why:** Rob: the TWINKLE pages compared RayCrafter only on an image made flat, which hid that it
fails on the curved image of the file (raycrafter #191).

## 2026-12-02: RayCrafter's fixed edge cases become designs compared with Zemax
**Decision:** a RayCrafter bug in an edge case gets a design in `designs/from_raycrafter/` that
Zemax verifies, and RayCrafter's solve is run again on it. First two: a stopped-down beam
(autofocus, Collimate), with their own comparison (`cut_beam.py`) and tolerances
`CUT_BEAM_SIZE` and `COLLIMATED_DIVERGENCE`. Rob runs Zemax, at releases.
**Why:** Rob: public, and clear about what works and what does not, and shows drift. Their rays
cannot be paired with Zemax's, as RayCrafter fits its pattern to the opening.

## 2026-12-02: Folds, stopped rays and findings on the pages of designs made in RayCrafter
**Decision:** folded designs are compared along Zemax's straight path, with the mirrors checked
separately; where rays are stopped, RMS spot is compared with Zemax's own surviving rays and
the RMS scans against field are not scored; the f-number of a clipped beam is recorded, not scored.
**Why:** Zemax's RMS operands count stopped rays (raycrafter #159, #4); #5 asks what each program
reports, which differ by definition. A fine sum of RayCrafter's own rays is recorded beside its
RMS spot only to tell ray differences from pupil-sampling ones; it never replaces a verdict.

## 2026-12-02: An MTF cutoff is scored only where Zemax's table shows it
**Decision:** `MTF_CUTOFF` (from PR #56) is applied only where Zemax's tangential and sagittal
curves both end within the frequencies asked for; the cutoff is the farther of the two.
Where an aperture stops rays and the pupil patterns share too few points, rays are not paired.
**Why:** read off a table that ends early, the row failed 20 designs by up to 636 % that said
nothing about the cutoff; a clipped pupil's tangential cutoff is below RayCrafter's overall one.

## 2026-12-03: Every Zemax check is a design here, run by script
**Decision:** all checks for Zemax are designs in `designs/`, and `make_zemax_reference.py`
(`--pending` for those not yet run) does every step: what was once read, set or saved by hand
(apodization, Quick Focus, Zemax's own writing of a file) is part of the run. The `zemax_interop/`
exchange folder is gone.
**Why:** hand checklists in a folder outside any repository were slow, unrecorded and went stale.
Rob decided.

## 2026-12-03: A "Float By Stop Size" design's aperture_value is the stop's semi-diameter
**Decision:** for these designs `aperture_value` in `zemax_analyses.json` is the stop's
semi-diameter (mm), which is what Zemax reports; the run warns and the export test fails if the
stop differs. It is no longer skipped.
**Why:** PR #61 skipped it, saying Zemax has no value of its own, which hid an 11.0 (a diameter)
where Zemax read 5.5. The stop size decides what a Gaussian fill factor means (raycrafter #140).

## 2026-12-03: The galvo scan as authored is compared, now that RayCrafter imports it
**Decision:** where RayCrafter imports a design's tilted galvo (raycrafter #168, pin 9dc0701),
each galvo angle's beam is compared with Zemax's configuration at that angle on the file's own
image, and these rows come first. A refused import, or beams that cannot be paired, is a Fail.
**Why:** the refusal was the page's only as-authored RayCrafter result; dropping it without a
comparison in its place would have hidden the file as authored.

## 2026-12-03: Zemax's pictures of a straight design: side and oblique views only
**Decision:** a design that is not folded shows Zemax's side and oblique views under RayCrafter's
ray diagram. **Why:** the end and top views of a system symmetric about its axis add nothing.

## 2026-12-03: Zemax's ray slopes in a medium are made geometric before comparing
**Decision:** Zemax's L and M at the image are divided by the image-space index before slopes
are taken. **Why:** Zemax gives optical direction cosines (n times the geometric ones); its own
ray heights in water give RayCrafter's slope to 2e-7, its L/N is 1.337 times larger.

## 2026-12-03: An objective at infinity is scored by its focal length
**Decision:** an afocal design whose fields are object points gets a focal-length row, not an
angular-magnification row. **Why:** no beam comes in, so there is no angular magnification
(RayCrafter gives NaN); the focal length agrees exactly in both programs.

## 2026-12-03: With Float By Stop Size, Zemax's rim ring is left out of the light-through share
**Decision:** only for that aperture type. **Why:** the rim is aimed exactly at the stop's edge,
where rounding decides; with another aperture type a real aperture between the last two rings
would show only on the rim, so it still counts.

## 2026-12-03: The as-authored galvo scan is scored on where the chief ray lands, and never re-paired
**Decision:** beams are paired with galvo angles in order of angle only; if a pair reaches opposite
sides of the axis the scan is a Fail, not turned round. A row compares the chief ray's x and y.
**Why:** turning the pairing round to fit, with only distances from the axis compared, would hide a
scan turned the wrong way. The x-y row shows TWINKLE's lost scan bow (1.92 mm), which the distance
row cannot.
**Supersedes:** in part, 2026-12-03 "The galvo scan as authored is compared".

## 2026-12-03: Zemax's ray directions at the image are after the image surface
**Decision:** the refraction into the image surface's own material is undone by Snell's law at
that surface (flat or spherical) before slopes are taken, here and in `cut_beam`. An afocal design
whose image space is not the image surface's material is refused until it is checked in Zemax.
**Why:** a review found the "n times geometric" reading right only for a flat image in air, which
is every file so far (results unchanged); a curved image in water would have been wrong.
**Supersedes:** 2026-12-03 "Zemax's ray slopes in a medium are made geometric before comparing".

## 2026-12-03: Zemax's rim ring counts again in the light-through share
**Decision:** the Float By Stop Size exclusion is removed; objective_at_infinity_AC254-050-A
fails again. **Why:** it was not rounding. The export has ray aiming off, so Zemax aims at the
paraxial pupil and its rim rays reach 4.0103 mm on a 4.0 mm stop, while RayCrafter fills the stop
exactly. The export must make Zemax do what RayCrafter does; RayCrafter should re-export.
**Supersedes:** 2026-12-03 "With Float By Stop Size, Zemax's rim ring is left out of the
light-through share".

## 2026-12-03: Agents may file RayCrafter issues themselves
**Decision:** agents file RayCrafter issues and comments directly; Optiland and other outside
projects are still filed only by the human coder. **Why:** RayCrafter is our own project, so a
draft-and-hand-over step only slows it; reports to outside projects cost credibility if wrong.
Rob decided.

## 2026-12-03: A collimated output's Strehl ratio is read at each field's own angle
**Decision:** RayCrafter's Strehl-against-field sweep is read at the field's angle as RayCrafter
defines it (`chief_ray_angle_deg`; an object point's chief ray), not at the largest field.
**Why:** every off-axis field was given the largest field's value; 4f_scan_system's 2.5 deg field
failed by 0.088 for that alone. At the right angles RayCrafter agrees with Zemax to 0.0033.

## 2026-12-03: f-theta of a collimated output: verdict kept, cause stated
**Decision:** the f-theta row keeps its verdict; its note gives the cause. **Why:** Zemax uses
tan(leaving angle) / (m x entering angle), RayCrafter the angle; Zemax's own rays give both
numbers. Converting one to the other here would hide what a Zemax user sees. Raised as
raycrafter #211.

## 2026-12-03: TWINKLE excitation is compared with RayCrafter as authored only
**Decision:** with RayCrafter importing the file (#205 to #207), it is compared at each galvo
angle of `as_authored`; no field sweep was added to the Zemax run. **Why:** the tilted plate
breaks the symmetry that lets fields stand in for the galvo (its `zemax_analyses.md`), and the
file as authored is what the pages compare first. `compare_raycrafter` now runs without a field
system.

## 2026-12-03: Zemax may be given glass catalogues a file does not name
**Decision:** a design's `zemax_analyses.json` may list `glass_catalogues_added`; the Zemax script
loads them beside the file's GCAT line, and `run.json` warns that it did. **Why:** US08964096-2
names Hikari, Hoya and CDGM glasses but only the SCHOTT catalogue, so Zemax had no index for them
and the run stopped. The glasses and geometry stay the file's; only where Zemax looks changes.
Optiland already searches every catalogue. Rejected: editing the file's GCAT line (it is ground truth).

## 2026-12-03: A galvo scan's RMS spot and wavefront come from Zemax's per-angle listings
**Decision:** for a design compared as authored at its galvo angles, Zemax's RMS spot and RMS
wavefront are read from each angle's `spot.txt` and `wavefront_map_grid.csv` (its RMS with
piston and tilt removed, the centroid reference of the operand and of RayCrafter), not from
`configurations.csv`, at the angles where Zemax's apertures stop rays; angles without
listings are then left out of those rows. Elsewhere `configurations.csv` is kept: a spot
diagram's own rays are a coarser sample (the scan lens went from 1e-8 to 4 %). **Why:** the
operands in `configurations.csv` count rays the apertures stop (twinkle_excitation: 270 of 331
at a 2 mm aperture), which RayCrafter rightly does not (evaluation #70).

## 2026-12-03: RMS wavefront fail threshold, RMS spot floor, stopped rays in the field rows
**Decision:** (#74) RMS wavefront rows, both tools, fail only beyond max(0.01 waves, 1 % of Zemax's
value) at each point; match threshold unchanged, so large wavefronts become Partial
(`tolerances.RMS_WAVEFRONT`, `rows.wavefront_row`; OPD and Zernike rows keep `WAVES`). (#65) RMS
spot rows (mm): a difference under 15 nm is a match (`RMS_SPOT.floor`, `rows.spot_row`); the
through-focus and divergence rows keep the percentage only. (#72) Where Zemax's apertures stop
rays, RMS spot and wavefront of those fields are compared with Zemax's `spot.txt` and
`wavefront_map_grid.csv`; a field scan's Zemax values are left out from the first such field.
**Why:** Rob's decisions on those issues. Wavefronts of tens of waves are sampling-sensitive; two
near-zero spots have no meaningful percentage; Zemax's operands count stopped rays, RayCrafter's
do not. Operands are kept at unstopped fields (a spot diagram's own rays are a coarser sample).

## 2026-12-03: Field curvature sign by mirror parity; chief rays blocked in both programs left out
**Decision:** (1) `from_zemax/compare_raycrafter.py` turned Zemax's field curvature sign for every
design (`ours = -shift`), which is right only after an odd number of mirrors (TWINKLE). It now uses
`folds.parity` of Zemax's `system.json`, as `from_raycrafter/compare_zemax.py` does; the plot's
"sign turned" label shows only where it is turned. (2) Rob: where **both** programs block the chief
ray at a field or galvo angle (Zemax: `vignetteCode != 0` for the chief ray, pupil 0, 0, in
`rays_at_image.csv`; RayCrafter: no chief ray), that angle is left out of the chief-ray rows (where it
lands, distance from the axis, chief ray at the image), and the row and the page say so
(twinkle_excitation at +-10 deg). Where only **one** program blocks it the row stays a Fail.
**Why:** (1) paraxial_excitation_chamber read -0.0843 mm in both programs as a 0.169 mm difference.
(2) An angle with no chief ray in either program is not a disagreement, but the failure must stay
prominent where the programs differ, so the left-out angles are named, not dropped silently.

## 2026-12-03: Share of the light through is scored against the range Zemax's rings allow (#59)
**Decision:** the rows "Share of the pupil's rays that get through the apertures" (from_raycrafter,
every design with a stopped ray, and the stopped-down and clipped designs) and "Share of the
light that gets through" (twinkle_collection) compare RayCrafter's own vignetting analysis
(`Bench.vignetting`, rays weighed by area, at the field's angle) with Zemax's share, which has a
range: `from_zemax/pupil_share.py` gives the area of the cells of Zemax's hexapolar grid whose rays get
through, and the share if every cell on the edge (a ray through with a stopped neighbour, or the
reverse) lies half a ring step further either way. The difference is how far RayCrafter's share
lies outside that range, so any value inside matches; tolerance 0.5 / 2 points
(`tolerances.PUPIL_SHARE_OUTSIDE_BOUNDS`). The old counts (127-ray pattern against Zemax's
331 or 469) stay in the JSON. For twinkle_collection RayCrafter's share is evaluated at each of
Zemax's angles (it was read off a curve falling from 98 to 0 % in 3 degrees) and Zemax's counts the
image surface's own 2.5 mm aperture, which `rays_at_image.csv` lacks and `surfaces.csv` has (found
from the count in `surfaces.csv`; the page also gives Zemax's range without it).
**Why:** Rob prefers tight thresholds. Counting the rays of two coarse grids differs by whole rings
(cut_cone_object_point: 51.1 against 48.0 %, a 3 point partial, when both grids allow 49 to 64 %
and RayCrafter's own share is 62.5 %). Zemax's reference has no denser trace than 331 or 469 rays
for these designs, so its share is a range of 3 to 15 points wide; only clipped_negative_lens
(30301 rays, 1.1 points) and the stopped_down_beam_* designs (30301 rays) pin it down. The
range is the honest statement of what Zemax's run says. A request for a Zemax run with more
rings is in `zemax_analyses.json` (`ray_rings` 96, 27937 rays per field, as clipped_negative_lens has
100): cut_cone_object_point, fold_clipping_mirror, fold_one_up, fold_one_away, fold_out_of_plane,
fold_periscope and fold_twinkle_tube_lens. Zemax has not been re-run; the files in
`Zemax_reference_output/` are untouched. The range then narrows to about 1 point
(clipped_negative_lens, 100 rings: 1.1).
**Verdicts:** cut_cone_object_point partial to match; clipped_negative_lens and stopped_down_beam_*
gain a row (match); fold_* and twinkle_tube_lens stay match; twinkle_collection stays fail (a
aperture on the image surface that RayCrafter's import drops without a note, raycrafter #225: 19.5
against 10 to 16 % at 10 deg).

## 2026-12-03: f-number against Zemax's Working F/# where real aiming fills the stop
**Decision:** for a design made in Zemax, RayCrafter's f-number is compared with Zemax's traced "Working F/#" when Zemax's ray aiming is real and the stop is behind the first surface; otherwise with "Image Space F/#". Both are recorded in `zemax_comparison.json`.
**Why:** "Image Space F/#" comes from the paraxial entrance pupil. With real aiming the fields fill the stop, RayCrafter's beam is the traced one, and only the Working F/# describes it (US005899585_Example01P: RayCrafter 3.457, Working 3.4523, Image Space 3.389). With the stop at the front (US02158507-1) real aiming changes nothing, so the paraxial number is still the like-for-like one. The row still fails there (0.13 % against a 0.1 % limit); the tolerance was not touched.
Review of #75: the 0.13 % is a definition difference. RayCrafter's f-number is EFL over its
traced entrance beam; Zemax's own trace gives that as 3.4568 (surfaces.csv, on-axis marginal ray at
surface 1), within 2e-5 of RayCrafter's. Kept as a Fail: neither of Zemax's f-numbers is RayCrafter's.

## 2026-12-03: f-number within 0.01 is Partial (Rob's decision)
**Decision:** the f-number is a gross statistic of a system, and a difference in its second decimal place is acceptable. In every f-number row (RayCrafter on designs from Zemax and from RayCrafter, Optiland's "Focal length, f-number, exit pupil"), the f-number is Match or Partial within the existing relative thresholds, Partial as well where its absolute difference from Zemax's is under 0.01, Fail otherwise. A row that combines it with other quantities takes the worst verdict. Focal length and exit pupil tolerances are unchanged. One rule for every design (`rows.first_order_row`, `tolerances.F_NUMBER_ABSOLUTE_PARTIAL`).
**Why:** Rob's decision: the second decimal of a gross statistic is acceptable. The row's note explains the Working F/# basis: RayCrafter's f-number is the focal length over the real beam it traces through the stop (Zemax's own trace of it gives 3.4568 against RayCrafter's 3.4569 on US005899585_Example01P); Zemax's Working F/# comes from the real marginal ray's angle at the image; the two differ by a few thousandths when the pupil is aberrated.
**Verdicts:** US005899585_Example01P, RayCrafter, "Focal length and f-number": Fail to Partial (3.457 against 3.4523). No other verdict in either column changed (scoreboard before and after).

## 2026-12-03: Zemax batch 2 (probe design added, FFT PSF, pending by settings)
**Decision:** design added: `ideal_lens_behind_aberrated_singlet` (made in RayCrafter), an ideal f = 12.5 mm lens at F/0.6 behind an LB1811-B singlet, a 20 mm beam at 0, 5 and 10 deg, so that Zemax's Paraxial surface in OPD mode 1 (the export) and mode 0 (set through the ZOS-API, `also_paraxial_opd_mode_0`) can be read against RayCrafter's per-ray phase (raycrafter #217). `make_zemax_reference.py` also gained a sagittal-only fan (`sagittal_fan_points`) and Zemax's FFT PSF (`sampling.fft_psf`, for evaluation #84). `--pending` now also lists a design whose `run.json` records other settings than `zemax_analyses.json` (so the requests for 96 rings and two wavefront maps are pending), and replaces its old output.
**Why:** #217 could not be settled from SMOD4.5 alone (a 0.02 wave sagittal difference whose path Zemax does not document). Asking for more by editing the settings is the one way every earlier request was made, but nothing then made it pending: the run's own record of its settings is the least new machinery. The paraxial mode is set by the script, not by hand, as `CLAUDE.md` requires.
A run replaced because its settings changed is set aside first, whole, in `superseded/<date>_settings_changed/` (as `export_zmx.py` does for an old export); `reference_guard.py` allows the new files over the old names only where the old content is staged unchanged in `superseded/`. No SKIP is needed.

## 2026-12-03: Round 2: Strehl read on Zemax's grid, MTF where Zemax's FFT mapping is uneven, stopped fields at Zemax's rays
**Decision (Rob):** (1) RayCrafter's Strehl ratio is read on the pixel grid of Zemax's Huygens PSF (`Bench.psf(pixel_um=)`, `strehl_on_grid`), as Zemax reads its own (its largest pixel). (2) Where Zemax reports a positive exit pupil position and its Huygens PSF is reproduced by RayCrafter only with the reference sphere reversed (sign test: grid difference as it is over 3 times that with the sphere reversed, and the reversed one under 0.01), the Strehl ratio is "not comparable": Zemax's Huygens PSF disagrees with Zemax's own wavefront map (evaluation #84). The row is not scored, and the page explains it with both numbers, the Strehl ratio of Zemax's wavefront map, its FFT PSF (its grid maximum, on a scale whose perfect peak is 1: checked on the axis; an unaberrated reference cannot be derived) and the other designs with the same map. (3) An MTF row that would fail is Partial, with the cause and the number, at fields where the plane-fit residual of L and M on px, py of Zemax's rays exceeds 0.005 (evaluation #86), until a Zemax Huygens MTF exists (`sampling.huygens_mtf`; requested for the four designs where it applies). (4) Where rays are stopped, RayCrafter's spot is compared with Zemax's own traced rays that get through, launched at the same pupil points, as cut_cone_object_point first did (raycrafter #231, twinkle_collection and the folds). (5) The probe design's per-ray OPD is compared with Zemax's mode 1 (scored) and mode 0 (reported): RayCrafter matches mode 1 (raycrafter #217).
**Why:** the old Strehl comparison read RayCrafter's peak between pixels against Zemax's pixel, and trusted a Huygens PSF that Zemax's own wavefront map contradicts. A tolerance that scaled with the pupil-mapping residual would hide fold_SMOD45's 0.097 at 10 deg, so the Partial threshold is a fixed number and the difference stays in the row. Own rays at the same pupil points compare like with like: the cut-cone spot differed by 20 % only because Zemax's 10 rings stopped short of the rim.
**Rejected:** deriving a Strehl ratio from the FFT PSF by dividing by an unaberrated peak (Zemax's text prints none and its pixel is 2 um); a verdict "match" for the Strehl ratio from the wavefront map's number (Zemax's Huygens value is what the file prints).
Supersedes the open pull request for evaluation #83 (f-number within 0.01 is Partial), which this branch contains.

## 2026-12-03: Review of round 2: no MTF Partial where the Strehl ratio also fails
**Decision:** the #86 rule (an MTF Fail is Partial where Zemax's pupil-mapping residual is over 0.005) does not apply at a field whose Strehl ratio fails too (`diffraction_rows.strehl_fails`; a "not comparable" field is no evidence either way). fold_SMOD45 at 10 deg (MTF 0.097, Strehl 0.351 against 0.308) and SMOD4.5 at 10 deg (MTF 0.119) are Fail again; the aspheres, the folds at 2 deg and fold_SMOD45/SMOD4.5 at 7 deg stay Partial.
**Why:** #86's evidence that Zemax's FFT method is the cause is a wavefront that agrees (RMS and Strehl); raycrafter #199 found the 10 deg difference is not the FFT method. The residual alone does not predict an MTF difference (fold_SMOD45's is 0.068 on the axis, where the MTF agrees to 0.002), so without this guard any MTF difference of those designs would be Partial.
**Supersedes:** item (3) of "Round 2: Strehl read on Zemax's grid ..." (same date), in part.

## 2026-12-03: MTF against Zemax's Huygens MTF where its FFT pupil mapping is uneven (#86)
**Decision (Rob):** where the plane-fit residual of Zemax's rays is over 0.005 and a trusted Huygens MTF exists, RayCrafter's MTF is compared with it (same frequencies, both azimuths, every field, the existing MTF tolerances) instead of the FFT MTF; the FFT difference stays in the note with how far Zemax's own FFT and Huygens MTFs differ. A Huygens MTF is trusted (`from_zemax/huygens_trust.py`) only if its frequency step 1/(image samples x pixel) is at most 10 cycles/mm and its window at least twice the geometric spot. The first Huygens run (128 x 128 samples, steps of 22 to 32 cycles/mm, windows of 31 to 46 um) is not trusted, so the four designs' MTF rows keep the earlier rule (Partial stopgap) and no verdict changes; their Huygens MTF settings (`huygens_mtf_pupil` S_256x256, `huygens_mtf_image` S_512x512) are set and the designs await a new Zemax run.
**Why:** a first look gave asphere_ACL2520U and asphere_Edmund67248 Fails against the Huygens MTF (0.178 and 0.076 at 1 deg), but Zemax's own two MTFs differ by up to 0.21, and the aspheres' windows are smaller than their spots. fold_SMOD45's window holds its spot, and an Airy PSF truncated and sampled on that grid does not reproduce Zemax's Huygens curve (0.865 against 0.93 at 84 cycles/mm on the axis), so truncation is not the whole cause; weighting the pupil by Zemax's own non-linear pupil mapping moves the model the right way (0.89) and may be part of it. Not settled until the finer run.
**Supersedes:** the 2026-12-03 entries "Round 2" item (3) and "Review of round 2" only once a trusted Huygens MTF exists.

## 2026-12-04: Round 3: RayCrafter a2f0adf; a PSF refusal is not "no wavefront"; tangential-fan tolerance; the cut-beam Strehl's likely cause
**Decision:** (1) Pin moved to RayCrafter `a2f0adf` (raycrafter #218 wavefront far from focus and pivot exit pupil, #233 converged ideal-lens slope fit, #198 cut-beam tests). (2) `compare_raycrafter` no longer sets `wavefront_unavailable` when RayCrafter declines the PSF but gives a finite RMS wavefront and Zemax made no Huygens PSF or Strehl-against-field curve for the design: the RMS wavefront is compared with the RMS of Zemax's Wavefront Map at every field with a map (a row of its own, the usual wavefront tolerance); the PSF refusal stays in the note. Where Zemax did make a PSF or Strehl, a refusal is a Fail row as before. (3) `OPD_PER_RAY_TANGENTIAL` match limit 1e-4 to 1e-3 waves (lambda/1000, the rounding level of the RMS wavefront rows). (4) fold_clipping_mirror's Strehl row stays not scored; the page gives the likely cause (the Huygens integral against Zemax's linear-index map and FFT), marked not yet confirmed, instead of "not yet explained" (review: the two-mirror run is the test, so the page must not call it settled).
**Why:** (2) raycrafter #218's handoff: RayCrafter's RMS agrees with Zemax's map to 0.4 % (relay) and 0.7 to 7 % (twinkle_collection), and Zemax gives no Strehl there, so "no wavefront" was wrong. (3) The 1e-4 was set when the fit had degree 4 on lightly aberrated SMOD4.5 (1e-5). The probe's tangential fan is path-independent, so what is left is the fit: it falls with the degree allowed (0.0026, 0.0005, 0.00028 waves at 10 deg for limits 10, 12, 16; `degree_check` in the probe's JSON) and never reaches the path-sized 0.03 to 0.24 of the other fans. It was a stale limit, not a code slip; the sagittal and all-ray limits are untouched. (4) raycrafter #198's handoff: Zemax's own plane-fit residual is 0.0093 (limit 0.005), RayCrafter's sum is the Huygens integral, the geometric models vary 0.19 to 0.24 with the sphere radius; a two-mirror clipping design (design added: `fold_periscope_clipping_mirror`) tests the Huygens sign.
**Rejected:** a looser tangential limit than lambda/1000 (nothing needs it); comparing the Huygens Strehl of fold_clipping_mirror (Zemax's sphere sign, evaluation #84).

## 2026-12-04: Audit of the Optiland column; every Upstream issue starts with what to file
**Decision:** every Optiland problem has one `Upstream` issue that opens with a box: what happened,
exactly what to file and where (issue, comment or PR, with the diffs against 0.6.3 and `main`, the
test, title and body), the ready-to-paste text, a stand-alone `upstream/repro_*.py` run on both
versions, and the rows and RayCrafter response. PR diffs are in `upstream/patches/` (`.patch`, so
the whitespace hooks leave them alone). Rob files; agents only draft and never post to Optiland.
**Why:** the Optiland column was 76/15/77 and most of its failures had no stated cause. US08964096-2
(0/2/12) turned out to be four separate causes (vignetting decenter, rim-overlap roots, a `MAZH`
solve, glass data) plus an asphere term in the Seidel sums; the reader also ignores `RAIM`. Found
by putting Zemax's value in one at a time until all 331 rays agreed to 1.4e-7 mm.
**Also:** `float(optic.paraxial.FNO())` raised for a floating stop on NumPy 2.5, which made the
US005899585 f-number row an error, not a verdict; it now reads `float(np.ravel(x)[0])`. #18 (fixed
semi-diameter flag) was downgraded: on `main` the writer treats `semi_aperture` as automatic on
purpose. Checked on `main` cd0a7569: grid distortion after a fold is fixed (optiland#1217), field
curvature is not; strict GCAT resolution (optiland#942) makes names missing from Optiland's database a
1.5 / 40 glass, which lowers two columns if upgraded as it is.

## 2026-12-04: One colour per program, and verdict rows link to their plots
**Decision:** On every plot Zemax is red (open circle), RayCrafter blue (filled diamond) and Optiland amber (filled triangle), set in `evaluation_tools/plot_style.py`. Every verdict row's label links to the plot or table it is computed from (`pages/row_links.py`; figures have ids `fig-<file name>`); a test checks every built page.
**Why:** Rob (raycrafter #160): the two programs' spots were too alike, and the reader could not click through from a verdict to its data. Okabe-Ito colours stay apart under colour blindness; the markers differ too. Rows whose plot is not drawn link to the numbers table (RayCrafter pages) or the verdict table.

## 2026-12-04: Round 4: RayCrafter f066206; Zemax run 5 scored (Huygens MTF, clipped periscope)
**Decision:** (1) Pin moved to `f066206` (only the f-number help text since `a2f0adf`). (2) The finer Huygens MTFs of asphere_ACL2520U, asphere_Edmund67248, fold_SMOD45 and SMOD4.5 pass `huygens_trust` at every field (windows 124 to 183 um, steps 5.5 to 8 cycles/mm, windows 2.2 to 245 times the spot) and are the MTF reference where Zemax's pupil mapping is uneven (#86), with no change to the rule or tolerances: ACL2520U and Edmund67248 MTF rows Partial to Fail (0.086 and 0.025 at 1 deg); the SMOD rows stay Fail, now at every field. (3) The Strehl ratio of fold_periscope_clipping_mirror at 2 deg (Zemax Huygens 0.240, exit pupil -39.06 mm, RayCrafter 0.2381) is a Match, and Zemax's map and FFT PSF (0.2094, 0.2110) equal fold_clipping_mirror's: the cause of the cut-beam Strehl gap is confirmed, so the "likely cause, not yet confirmed" text became "confirmed" (raycrafter #198). `strehl_evidence` keeps the map's and FFT PSF's Strehl ratios at negative exit pupil positions too.
**Why:** a Fail against the Huygens MTF is a result, not a reason to loosen: the first run's coarse grid had moved ACL2520U's 1 deg difference from 0.178 to 0.086. On the SMODs the finer grid did not move the Huygens-versus-FFT difference (0.146 against 0.135 on fold_SMOD45's axis, where the wavefront is aberration free and RayCrafter matches the FFT MTF to 0.002), so the grid is not its cause; the pages say that Zemax's two MTFs disagree and that which is right is not established, and the rows stay Fail and visible.

## 2026-12-04: Review of round 4: what Zemax's Huygens MTF weights; the SMOD Fail is RayCrafter's; no range rule
**Decision:** verdicts of PR #101 unchanged (SMOD, ACL2520U, Edmund67248 MTF rows Fail), with the explanation corrected: on the SMOD designs' tangent-law ideal lens (NA 0.636, ray density in direction cosine varying 2.7 times) Zemax's Huygens MTF and PSF give every ray the same amplitude (weight J^-1 = 1/cos^4: reproduces its PSF to 0.002 to 0.005 of the peak and SMOD4.5's MTF to 0.004), Zemax's FFT MTF and RayCrafter's MTF take the pupil as evenly bright (J^0), and energy conservation gives J^-1/2 (or (J N)^-1/2). With that, RayCrafter's own wave gives an MTF 0.07 to 0.10 from RayCrafter's: the Fail is RayCrafter's (raycrafter #236), about half what is shown against the Huygens MTF. SMOD4.5's smaller Huygens-FFT gap is its Gaussian apodization, not the pixel. The generic Huygens note says the Huygens MTF is not exact either; the cut-beam confirmation text is read from fold_periscope_clipping_mirror's file and scoped to that beam.
**Why:** both Zemax curves are approximations at this NA, in opposite directions, and RayCrafter sits on one of them. Rejected: scoring against the range Zemax's two MTFs span (#102: Edmund 0.012 outside, Partial) and excluding the Huygens MTF on high-NA ideal lenses (falls back to the FFT): either makes the SMOD axis a Match (0.0008 outside the range, 0.002 from the FFT) where RayCrafter is shown to be 0.07 to 0.09 off. On the aspheres (density spread 1.12 to 1.25) the weighting explains about half of ACL2520U's 0.086 and none of Edmund67248's 0.025, so those Fails stand.
**Later:** once raycrafter #236 is fixed, the SMOD rows will differ from both Zemax curves (0.06 to 0.09) while being right; the rule must then change (no Zemax MTF is a reference where the density spread is large). No Zemax run settles the physics; a run with the SMOD axis at EPD 1 mm (density spread about 1.1) should make all three agree within 0.005 and so confirm the cause, and an ACL2520U Huygens MTF with S_1024 image at the same pixel would test its remaining 0.04.

## 2026-12-04: Round 5: scans cut where either program stops rays; the Not working box is the rows; prose is checked against the numbers
**Decision:** (1) A scan against field (RMS spot and RMS wavefront of a design made in Zemax) is cut at the first angle where either program stops rays: the first detailed field where Zemax's own rays are stopped, or the first angle where RayCrafter's vignetting analysis (the same apertures) transmits less than all the light, whichever is smaller. (2) The "Not working on this page" box of every generic page is its failing rows only; the hand-written causes follow in a box of their own, "What we know about them". (3) A row where the tool has no number at some points still shows the largest difference at the other points, and fails. (4) `tests/test_unit/test_design_prose.py` fails on a number in a design's text that no analysis file or table cell holds (exceptions, each with a reason, in `prose_number_exceptions.json`) and on a sentence that quotes a closed issue as "not located" or open (`closed_issues.json`, a snapshot to refresh with `gh`).
**Why:** (1) Zemax's RMS operands count the stopped rays (evaluation #72), and Zemax lists rays at detailed fields only, so the old cut (28.5 deg on US005899585) came 10 degrees after vignetting began, and compared RayCrafter's light that gets through with Zemax's stopped rays (47.5 %); the honest gap there is 6.4 % at 15.5 deg. The cost is that points between the first clipping and the first detailed field are no longer compared (twinkle_collection: 5.4 to 7.8 deg, up to 0.88 %). Rejected: a minimum stopped fraction (a threshold to tune per design). (2) to (4) four pages contradicted their own tables (next-steps review, section 1) because prose and box were typed.

## 2026-12-04: Round 5 (PR #105): pin dev 0190880; MTF "not comparable" rule; thinned spot rings; footprint step
**Decision:** (1) Pin moved to `0190880` (raycrafter #236 energy-conserving MTF, #239 rim inset 1e-7, #242 and #223 on US005899585 included); every design re-run. (2) Spot plots draw at most 12 rings of the pupil pattern in both programs (every `step`-th ring and point; all rays are still paired for the rows). (3) MTF: a field is "not comparable", shown with FFT, Huygens and RayCrafter curves and not scored, when Zemax's FFT and Huygens MTFs differ by more than 2 x the fail limit (0.04), the ray density in direction cosine of Zemax's own rays varies more than 1.3 times across the pupil, and RayCrafter's MTF lies between the two curves (within the fail limit of the band). A field outside the band is scored as before. (4) A Zemax Footprint Diagram step (`footprint` in `zemax_analyses.json`) and `Bench.footprint_diagram` rows (raycrafter #238), chosen for four designs; rows say "no Zemax run yet" until Rob runs them. (5) Run-6 items on raycrafter #176 are settings (`extra_fields`, `geometric_mtf`, larger `huygens_mtf_pupil`), so `make_zemax_reference.py --pending` lists them.
**Why:** (3) Review of round 4 (D1, D4): on the tangent-law SMOD objective the density spread is 2.6 to 2.9 and the two Zemax curves bracket the energy-conserving one; the 1.3 threshold is where the weighting alone moves the MTF by the fail limit (0.145 per unit of ln spread, from the SMOD axis, exp(0.04 / 0.145) = 1.32). ACL2520U (1.17 to 1.23) and Edmund (1.03 to 1.10) stay scored. The rule must not hide RayCrafter's error: SMOD at 10 deg is 0.053 outside the band and stays Fail (its Strehl ratio also fails). `outside_zemax_range` compares at RayCrafter's own frequencies; the first version interpolated the coarse curve onto Zemax's and found a gap of 0.07 on ACL2520U that was not there.
**Also:** `cut_beam` counts RayCrafter's rays through with `pattern_rays_through` (the spot now holds the whole pattern). Strehl rows of four designs moved from Match to Partial (0.0006 to 0.0025 over the 0.005 limit) with the pin.

## 2026-12-04: Review of round 5: the four Strehl Partials are #236's weighting; MTF rule guarded by the Strehl ratio; footprint step fixed
**Decision:** (1) The four Strehl rows (apodization_gaussian_overfilled, asphere_AL2550G, asphere_AL7560, keplerian_telescope_no_eye) stay Partial. With RayCrafter's PSF weight set to 1 for every ray (Zemax's Huygens weighting, `strehl_evidence.equal_amplitude_rays`) the pinned RayCrafter gives exactly the f066206 numbers (0.48106, 0.32273, 0.11862, 0.20612: 0.0041, 0.0043, 0.0046, 0.0029 from Zemax, all Match), so the shift is raycrafter #236 alone. That number is recorded for every field (`raycrafter_equal_amplitude`) and shown in a Strehl row's note when the row is not a Match; the verdict stays RayCrafter as a user gets it. (2) The MTF "not comparable" rule also needs the field's Strehl ratio not to fail. (3) The Footprint Diagram is `AnalysisIDM.FootprintSettings` (ZOSPy 2.1 stubs; neither guessed name exists) with no settings object, so `FOO_SURFACE`, `FOO_FIELD` 0 and `FOO_WAVELENGTH` go through its settings file; the reader takes Zemax's real labels ("Ray X Minimum", "Maximum Radius", tested on Zemax's own text in clipped_negative_lens/thorlabs_file), and a text of another surface is not scored. (4) twinkle_collection's RMS spot Match is said in bold in the lede to come from the cut.
**Why:** (1) Comparing an equal-amplitude RayCrafter would score a program no user has; hiding the shift would hide #236's effect. (2) The band between Zemax's two curves is up to 0.15 wide, so "within 0.02 of the band" alone could hide a wavefront error of 0.07. Checked by weighting RayCrafter's pupil as Zemax's FFT MTF does (J^0): it reproduces the FFT MTF to 0.002, 0.008, 0.020 and 0.026 at fold_SMOD45's 0, 5, 6.5 and 7 deg (wave right, the gap is the weighting) and misses by 0.095 at 10 deg (Strehl 0.356 against 0.308: Fail, scored either way); on ACL2520U at 1 deg it misses by 0.060 (spread 1.23, scored, Fail). (4) RayCrafter's vignetting is unchanged between the pins (99.8 % through at 5.4 deg in both); with the old cut 5.4 to 7.2 deg agreed to 1e-6 % and only 7.8 deg (light stopped before the image) differed by 0.88 %, the #72 operand difference.
**Rejected:** comparing the Strehl ratio with Zemax's Wavefront Map's (0.508 against Zemax's own Huygens 0.477 on the apodized design: not the number Zemax prints, and 0.03 from it); a J^0 check as part of the rule (Zemax's FFT MTF is itself not exactly J^0 off axis, #86).

## 2026-12-04: Two designs added from Zemax: `organgrinder_75mm_scan_lens` and `scan_and_tube_lens_20240508`
**Decision:** design added: both of Rob's files (from `rezemaxdesigns/`) are in `designs/from_zemax/`, each with
`zemax_analyses.md/.json` (own fields, no galvo or configurations to turn), `design.json`, the Optiland
analysis and the RayCrafter load check. Both wait for a Zemax run (`make_zemax_reference.py --pending`); the pages
say so and the scoreboard counts only the stored semi-diameter rows (all Match).
**Why:** the suite should run on every design Rob has. Odd things in the files are recorded in each
`zemax_analyses.md`: the tube-lens file lists eight fields, three of them extra copies of the on-axis one;
both files store six wavelengths and use three or four; the organgrinder lens is 73.4 mm, not 75.

## 2026-12-04: A field the file repeats is skipped in every analysis (`scan_and_tube_lens_20240508`)
**Decision:** a field that exactly repeats an earlier one (same x, y and type) is skipped for analyses: `make_zemax_reference.py` writes no `field_*` folder or row for it, the check of `fields_y` against the file lists the distinct fields only, averages and Optiland's field list (`analyze_zmx.field_fractions`) use the distinct ones, and `run.json` records the skipped file fields (`duplicate_fields_skipped`). The `.ZMX` is untouched; `own_fields.fields_y` of the design is the five angles 0, 1, 2, 3, 6 degrees. Field numbers stay the file's, as Zemax's field analyses are asked for by them.
**Why:** Rob: "The duplicate fields will be a mistake. Leave them in the file but don't take the extras into account for analysis." One rule for every design, in `from_zemax/duplicate_fields.py`, so that a new design with a repeated field needs nothing extra.

## 2026-12-04: Round 6: pin dev 33785fb; Zemax run 6 read and scored; the two new designs compared
**Decision:** (1) Pin moved to `33785fb` (raycrafter #247 GUI state on design switch, #248 f-number tooltip, #245 evaluation plane; coupled results bit-for-bit unchanged): no verdict of a row that existed moved. (2) Run 6 is read everywhere: footprint rows (four designs, all Match; no "no Zemax run yet" left), the extra detailed fields (`from_zemax/extra_fields.py`: keplerian_telescope_no_eye at 0.75 and 1.2 deg gives rows for the chief ray, divergence, RMS wavefront and light through; US005899585 gives a share-of-light row and the extra fields feed the first-angle-with-stopped-rays cut), ACL2520U's Geometric MTF (drawn as triangles, stated in the MTF row's note, not scored), the finer Huygens MTFs (pupil 512 x 512: ACL2520U's 1 deg difference 0.062 to 0.053, fold_SMOD45 at 10 deg 0.123 to 0.127; verdicts unchanged) and the periscope layouts (the mirror outline row is now Match). (3) organgrinder_75mm_scan_lens and scan_and_tube_lens_20240508 compared with Zemax and RayCrafter (12 and 10 Match, 0 and 1 Partial, 0 Fail); their ledes are from those numbers.
**Why:** keplerian's extra fields reproduce the 1.1 % RMS wavefront gap of raycrafter #219 at both extra fields (0.025 and 0.047 waves), so it is RayCrafter's and not Zemax's sampling: the new "Extra fields: RMS wavefront" row Fails, as the scan row does. Divergence at the extra fields differs by 0.14 and 0.38 %.

## 2026-12-04: Review of round 6: an extra field on the scan is not scored twice; Optiland's own field curvature and distortion at the primary wavelength
**Decision:** (1) An extra detailed field at an angle of the field scan has, for the RMS spot and RMS wavefront, the very numbers of that scan point (the same Zemax operand at the same angle: keplerian 2.3187 and 5.7018 waves are `field_scan.csv`'s 0.75 and 1.2 deg points; the same RayCrafter curve), so the "Extra fields" row lists them "Not compared" and the scan's row keeps the verdict (still Fail, raycrafter #219); an extra field between scan points is scored. Chief ray, divergence and light through at the extra fields are new evidence and stay scored. (2) `compare_optiland` takes Optiland's `FieldCurvature` and `Distortion` at the primary wavelength (the analyses' default is every wavelength, and `.data[0]` was the first: 0.78 um on organgrinder_75mm_scan_lens, whose field curvature was 0.121 mm off and Fail; now 0.0006 mm, Match, and distortion Partial to Match). (3) `analyze_raycrafter` skips a design without `raycrafter.json` with a message (it is SMOD4.5's own analysis; every other design made in Zemax is compared by `compare_raycrafter` alone). (4) US005899585's `extra_fields` were asked for at 16 to 21 (mm, the file's field type), meant as the 15 to 27 deg of raycrafter #176 item 4: Zemax ran 30 to 37.5 deg, all beyond its first stopped field, so where its stopping begins is still unknown. Now 7.4 to 13.9 mm (15 to 27 deg); the design is pending for run 7 and its pages keep the run-6 output until then.
**Why:** (1) Scoring the scan row and not the extra-field row was chosen over the reverse because the scan covers all 21 angles and the extra fields add no other RMS number; Zemax's own per-ray OPD at those fields is the stronger evidence, and it located #219's likely cause (comment on raycrafter #219: tilt removed over positions on the plane instead of the pupil, plane across the beam's mean direction instead of the chief ray; chief-ray plane with pupil tilt gives Zemax to 0.04 %). (2) A bug of ours, not Optiland's: Zemax's plots are at the primary wavelength. Only organgrinder's verdicts moved: of the other designs whose primary is not the first wavelength, SMOD4.5's field curvature moved 0.0018 to 0.0019 mm (Match) and its distortion still fails (issue 2), and US02158507-1 and US08964096-2 are not given these analyses.

## 2026-12-04: Zemax's vignetted tangential fan window, one step either side undecided
**Decision:** in `compare_raycrafter.zemax_decides`, a RayCrafter fan point within one step of the end of Zemax's drawn window (open from f - s to l, blocked at and below f - 2s and at and above l + s; review: the PR first left f - 2s and l + s themselves undecided, which on RayCrafter's 0.05 grid would have hidden a window one point too wide at the high end of +10 deg, 0.80) is undecided and not counted as a ray in one program only.
**Why:** Zemax draws tangential point k only if the rays at k and k-1 both get through (raycrafter #258, 11 fans exact). Not applied to the sagittal fan: no vignetted sagittal reference exists to show it.

## 2026-12-04: Ray fans are compared at Zemax's own pupil points (#111)
**Decision:** `spot_convergence.ray_fan_at_pupil_points` traces RayCrafter's fan at the pupil points of Zemax's fan; `compare_raycrafter.paired_fans` and `compare_zemax.Comparison.ray_fan` use it, so no fan is interpolated. Interpolation (`shared_pupil_fan`) stays only for a fan carried to a moved image, and where a field's vignetting factors turn the fan out of its pupil axis.
**Why:** on twinkle_collection the interpolation gave 0.155 and 0.0616 um where the same rays agree to 0.00017 and 4e-7 um. Designs made in RayCrafter now compare the 0.02 grid, not only the multiples of 0.1 it shares with RayCrafter's 0.05, so small differences that were hidden (up to 7e-5 um on the aspheres) now show; all are far inside tolerance.

## 2026-12-04: Round 8: pin dev 5ecb2ef; Zemax run 7 read; the Wavefront Map rows say how the plane is fitted
**Decision:** (1) Pin moved to `5ecb2ef` (raycrafter #243, #219: a collimated output's wavefront is measured on a plane across the chief ray, tilt removed over pupil coordinates; focused designs unchanged; tolerancing #252, #255 and the tests of #258 are not used here). Every design re-run. Verdicts moved: keplerian_telescope_no_eye "RMS wavefront against field" Fail to Partial (0.047 waves off became 0.013, 8.329 against 8.316 waves at 1.5 deg, within 1 % of Zemax's); 4f_scan_system's RMS wavefront against field moved by up to 0.077 % (away from Zemax: -1.17 % to -1.24 % at 5 deg, 0.0006 waves, under the 0.001 match limit; review of round 8: an earlier text said 1e-11, which is its Strehl ratio, unchanged by a change of tilt convention); no other row moved. (2) Run 7 of US005899585 (extra fields 7.4 to 13.9 mm, 15.1 to 26.9 deg) is read and scored (Match, 0.17 % points): Zemax stops none of its 331 rays at 16.30 deg (8.0 mm) and five at 16.88 deg (8.3 mm); RayCrafter's vignetting analysis first loses light at 16.28 deg. The row's note now says so, from the data. (3) Every row against "Zemax's Wavefront Map" says that the evaluation fits a plane (piston and tilt) over the pupil to Zemax's map and takes it out, and that this is not Zemax's RMS operand.
**Why:** (1) The scan's Zemax operand and RayCrafter's curve now measure the same plane for a collimated output; the remaining 0.16 % is inside the tolerance. (2) The cut of the scans stays at RayCrafter's 16.28 deg, the smaller of the two angles, so no stopped Zemax ray is compared with RayCrafter's light that gets through; the two onsets are 0.6 deg apart at most, the spacing of the two extra fields that bracket it. (3) The map's RMS is the evaluation's own number, so a reader should not take it for Zemax's operand (`zemax_reference.wavefront_map_rms_waves`).

## 2026-12-04: Review of round 8: real image heights are turned into angles by the chief ray; the Wavefront Map rows name the tilt convention
**Decision:** (1) `compare_raycrafter.angle_of_field` turns a field given as a real image height (US005899585) into the angle at which RayCrafter's chief ray lands on it (`image_height_angles`), not by the paraxial tangent rule, which put 8.0 mm at 16.30 deg against 15.63 and compared the scans up to 0.7 deg apart. US005899585 "RMS spot against field" Fail to Match (6.4 % became 0.007 %); its scan wavefront gap is 0.0051 waves; its RMS wavefront row still fails at 21.6 mm against the Wavefront Map (raycrafter #243). Totals 869/99/14 to 870/99/13. (2) The extra fields are at 14.5 to 26.4 deg: Zemax stops none of 331 rays at 15.63 deg and 5 at 16.20, and RayCrafter traced at Zemax's own pupil points stops exactly the same rays at all ten (`raycrafter_rays_stopped_at_zemax_points`); the scans are cut at 16.20 deg. (3) The Wavefront Map note says the evaluation's plane is in pupil coordinates while RayCrafter and Zemax's operand on a focused image take the tilt out in direction cosines (#243), so part of those rows' differences can be the convention. (4) SMOD4.5 gets a "What we know" entry (raycrafter #244, #199, #236, evaluation #86), the bespoke page now shows it. (5) 4f_scan_system's wavefront did move by up to 0.077 % with the pin (round 8's "1e-11" was its Strehl ratio): the evaluation calls `Bench.wavefront_vs_field`, the collimated branch users get.
**Why:** (1) the file's fields are real image heights and RayCrafter's import puts them by its chief ray (raycrafter #204); the old "6.4 %, not located" was the evaluation's own error. (2) the onset in run 7 was read at the wrong angles: "none at 16.30, RayCrafter at 16.28" looked like a 0.02 deg contradiction and was 0.7 deg of misplacement. Same-ray tracing settles it where 331 against 600 pupil samples cannot.

## 2026-12-04: Wavefront Map rows compare like with like (raycrafter #243)
**Decision:** (Rob, today.) Every row "against Zemax's Wavefront Map" fits RayCrafter's own wavefront map (`raycrafter.core.wavefront_map`) with the same function as Zemax's, `zemax_reference.map_rms_waves` (least-squares piston and tilt over the pupil, every point that got through alike), and scores those two numbers. RayCrafter's reported RMS wavefront is unchanged and is shown beside, as `raycrafter_reported`, for information. Applies to the Map rows of both kinds of design (`wavefront_map_fit.raycrafter_map_rms_waves`).
**Why:** the old rows compared a plane in pupil coordinates (Zemax) with RayCrafter's tilt in direction cosines; US005899585 at 21.6 mm: 2.46 against 2.32 waves, now 2.321 against 2.323 (map orientation checked there: RayCrafter's map against Zemax's, correlation 0.993 once its lit-pupil coordinates are rescaled; the OPD sign is opposite, which an RMS does not see). Tracing RayCrafter at Zemax's own map points was tried and rejected: it differs from RayCrafter's own map by 3 % even on axis, and where rays are stopped the two programs' pupil coordinates differ by a scale. RayCrafter's map is 65 x 65 over the lit pupil, Zemax's 64 x 64, so about 1 % is sampling (US005899585 15.12 mm: 0.993, 1.003, 1.008 waves at 65, 129, 257 across; Zemax 1.011).
**Supersedes:** the note of "Review of round 8" (3) that part of a Map row's difference can be the tilt convention.

## 2026-12-04: Review of round 9: RayCrafter's map is fitted at 513 rays across; Zemax's map is in exit-pupil coordinates
**Decision:** (1) `wavefront_map_fit` traces RayCrafter's own map (`trace_wavefronts`, the trace of its map window) with 513 rays across the lit pupil, not the window's 65. US005899585 "RMS wavefront against field" Fail to Partial (15.12 mm: 0.993 became 1.009 against Zemax's 1.011; 21.6 mm: 2.327 against 2.323). Totals 870/99/13 to 870/100/12. No tolerance changed. (2) Zemax's Wavefront Map is in exit-pupil coordinates, its chief ray at point n // 2 (not where the CSV header's min_x and dx put it); that, not a RayCrafter pupil error, is why tracing RayCrafter at those grid coordinates missed (`zemax_reference.wavefront_map_rms_waves`).
**Why:** (1) RayCrafter's map at 65, 129, 257, 513, 1025 across: 0.9925, 1.0028, 1.0076, 1.0089, 1.0088 waves at 15.12 mm (an even grid's error at a steep rim goes as its step); 513 is within 0.05 % of 1025 on the fields checked. Zemax's 64 x 64 cannot be made finer here: on RayCrafter's wavefront, a 64 x 64 grid registered to Zemax's and moved by under a step gives an RMS spread of 0.9 % (1 sd) at 15.12 and 21.6 mm (0.08 % on axis), so the 0.2 % left is Zemax's sampling. (2) Registering Zemax's map against RayCrafter's wavefront in entrance-pupil fractions: scale 0.99 along x at every field, 0.99, 0.88, 0.69 along y at 0, 15.12, 21.6 mm, residual 0.008 to 0.06 waves; a plane fit with every point alike does not see a scale per axis, so only the sampling differs. Fans and spots use entrance-pupil coordinates in both programs and still pair exactly.
**Rejected:** emulating Zemax's grid on RayCrafter's side (needs Zemax's exit-pupil mapping, which RayCrafter does not give, and its RMS moves 0.2 % per rim point lit or not); widening the tolerance.

## 2026-12-04: Where Zemax disagrees with itself is shown on the page, plots and rows (no verdict or tolerance changed)
**Decision (Rob):** a design whose Zemax FFT and Huygens MTFs differ by more than the MTF fail limit (0.02), or whose Zemax Strehl numbers (Huygens PSF, Wavefront Map, FFT PSF peak where run) differ by more than the Strehl fail limit, and that has an MTF or Strehl row that is not a Match (a "not comparable" row counts), gets (1) a box straight under the lede saying so in plain words with the spread against the limit and links to the plots, (2) a section "Zemax against itself" with both Zemax values, their difference, RayCrafter's value and whether it is inside, beside (outside by up to the fail limit) or outside the band, (3) the same numbers in each such row's note, (4) a one-line note on the landing page. MTF plots shade the band between the two Zemax curves and name RayCrafter's curves; a Strehl-against-field plot shows every Zemax number, the band and RayCrafter. RMS wavefront has one Zemax number (its operand equals its Wavefront Map RMS fitted the same way, 0.1636 and 0.1637 waves at SMOD4.5's 10 deg), so its rows say there is nothing to spread.
**Why:** "matching Zemax" is not well defined where Zemax's own methods differ by several times the fail limit; the reader must see both numbers and where we sit. On fold_SMOD45 the MTF band is 0.15 wide and RayCrafter is inside it at four fields, but its Strehl ratio fails at 10 deg where Zemax's Huygens PSF and Wavefront Map agree (0.308 and 0.308): that failure is not Zemax's spread, and the box says so. The values are at the frequency where the two Zemax MTFs differ most (the worse azimuth), the only single frequency the two curves define.
**Rejected:** changing a tolerance, scoring against the band, or a new threshold: the limits are the existing fail limits, and Rob reviews them.

## 2026-12-04: RayCrafter's PSF against Zemax's Huygens PSF is shown, not scored
**Decision:** every design made in Zemax with a Huygens PSF in its reference output gets `figs/psf_section.png` (and `curved_psf_section.png`): a section along y through each peak, scaled to it, in µm from the chief ray's image, RayCrafter's own `Bench.psf(pixel_um=)` on Zemax's pixel size, Zemax's Huygens PSF as open circles, and RayCrafter with every ray at equal amplitude (`equal_amplitude_rays`) as a labelled dashed line. No verdict row. Optiland's diffraction figure is captioned "Optiland only (not RayCrafter)", links the ideal-lens issue (#12) where the design has a paraxial surface, and links the new figure.
**Why:** the figure answers "does RayCrafter have a PSF, and does it match Zemax's?" at once. A FWHM or peak-offset row was rejected: RayCrafter's own PSF is wider than Zemax's by up to 4.5 % at SMOD4.5 only because it weights rays to conserve energy (raycrafter #236) while Zemax sums them at equal amplitude (the dashed line is within 1 % of Zemax's width at every field), a deliberate difference the Strehl rows already score; and Zemax's peak is a pixel (0.05 µm at SMOD4.5), so a peak offset says little. Zemax's FFT PSF is in no reference output, so it is not drawn.

## 2026-12-05: Page text is short; the rest is collapsed (no verdict or tolerance changed)
**Decision (Rob):** a row note, box paragraph, lede, finding or caption shows at most 3 or 4 short sentences (400 visible characters): what is compared, the result with its key numbers, and the cause in one sentence with an issue link. Derivations, secondary numbers and method sit behind "More detail" (`<!--more-->` in a design's prose, `DETAIL_MARK` in a generated row note, both expanded to a collapsed `<details>`). `tests/test_unit/test_note_length.py` fails on any longer visible block of a committed page. Per-field numbers that the "Zemax against itself" tables already hold were dropped from the notes, which now point there.
**Why:** notes had accreted history and derivations (the SMOD MTF note was 2600 characters, a lede 5000) that nobody could take in. The verdict, key numbers and cause stay visible, so "Failures must be prominent" holds; the scoreboard is byte-identical.

## 2026-12-05: Round 10: pin dev 2109e06; the map is RayCrafter's default sampling; coarse Wavefront Maps are compared node by node
**Decision:** (1) Pin moved to `2109e06` (raycrafter #261 edge rays and rim triangles, #233 ideal-lens phase from RayCrafter's own sampling, #235 a blocked chief ray stays the phase reference). (2) `wavefront_map_fit` no longer traces 513 rays across: it traces RayCrafter's window (65 across, `edge_rays=True`) and takes the plane out in pupil coordinates (`tilt_in_pupil`). (3) A Zemax Wavefront Map whose median step between neighbouring lit nodes is 0.5 wave or more (`wavefront_map_nodes.COARSE_MEDIAN_STEP_WAVES`) is compared node by node: RayCrafter traced at Zemax's nodes, RMS of the difference after the same plane, scored on `OPD_PER_RAY` (match 5e-3, fail 2e-2 waves); the RMS-vs-RMS numbers stay in More detail. (4) RayCrafter's `OUT_OF_FOCUS_NOTE` reworded on a branch of its own (not part of this PR).
**Why:** (2) against 513 across the default is within 0.2 % on US005899585 at 15.12 and 21.6 mm (1.0109 against 1.0091, 2.329 against 2.327) and 0.005 % on fold_periscope, inside the 0.9 % Zemax's own grid moves; the 1.6 % staircase of round 9 is what #261 removed. (3) Zemax's 64 x 64 RMS is 0.1 to 3.5 % off converged on twinkle_collection (300 to 800 waves rms, median step 0.5 to 117 waves) and 0.4 % on relay_custom_spha; every other map has a median step of 0.18 or less. The node comparison needs Zemax's x spacing, which is in exit-pupil coordinates: fitted per field (one number, 1.00 to 2.89 of 1/31), the centre node and the y spacing of 1/31 fixed; with it the nodes agree to 0.0006 to 0.0014 waves rms (worst node 0.025), 1e-5 on relay_custom_spha, so the fit has no room to hide a difference. Zemax's map is minus RayCrafter's phase, as its per-ray OPD is.
**Rejected:** widening the RMS tolerance for these maps; a fixed 1/31 x spacing (wrong off axis).
**Supersedes:** the 513-ray trace of "Review of round 9" (1).

## 2026-12-05: Review of round 10: the fitted x spacing of Zemax's map nodes cannot hide a difference
**Decision:** the node-by-node row keeps its fitted x spacing ``s`` (one number a field); its note now says why that is safe, names RayCrafter's 65-across map RMS "its own map", not "converged", and drops the map-RMS sampling note, which is about the other row. No verdict or tolerance changed.
**Why:** on twinkle_collection ``s`` is pinned to about 1e-6 (1e-5 off raises the difference tenfold), and a 0.05-wave error (px^2, py^2, px^2 py, px^4, px^2 + py^2) added to RayCrafter's phase moves it by under 1e-5 and survives at 97 % or more; only a pure x stretch would be taken up, which the ray-by-ray and fan rows at Zemax's pupil points test. ``s`` is the exit pupil's aspect ratio: RayCrafter's marginal rays' direction cosines across the chief ray give 1.6745, 1.9779, 1.8927 at 4, 6, 8 deg against the fit's 1.6729, 1.9757, 1.8910, but 0.87 at 10 deg (chief ray blocked). That 0.1 % leaves 1.3 to 132 waves rms, so the prediction cannot replace the fit. The 0.5-wave rule is the sampling limit for a phase (half a wave a node); the maps split at 0.18 and 0.515 (twinkle_collection on axis, 3 % over it). RayCrafter's own 65-across RMS (with edge rays) is within 0.2 % of 513 across on US005899585 and 0.05 % on the six vignetted folds, but 0.4 to 1.1 % from converged on twinkle_collection's stepped wavefront (raycrafter #235): that number is no longer scored there.

## 2026-12-05: Round 11: pin f3d17b8; RayCrafter's evaluation plane (#245 stage 5) is compared with Zemax at a dummy surface
**Decision:** (1) Pin moved to `f3d17b8`: water, diamond, oils and windows are exported as a model glass fitted to RayCrafter's own index (#241). Only the four immersion designs' exports changed; their old `.zmx` and Zemax output are in `superseded/`, and they show "no Zemax run yet" until Rob runs them. (2) `evaluation_plane` in `zemax_analyses.json` asks `make_zemax_reference.py` for a dummy surface at RayCrafter's plane, scripted (`InsertNewSurfaceAt`, `RemoveSurfacesAt`), and two systems: the image moved there (every surface behind deleted; the stop must be in front), and the whole system analysed at the surface (rays traced there; Wavefront Map, FFT MTF and FFT PSF with their `Surface` setting). (3) New design `evaluation_plane_stop_behind` (AC254-200-A, 3 mm iris behind the focus, AC254-080-A) for the stop behind the plane; `4f_scan_system` has the plane at z = 146.397 mm with the stop in front.
**Why:** Zemax's Spot Diagram, ray fans, Huygens PSF and field operands have no `Surface` setting, so with the stop behind the plane only the whole system can be run, and the spot is worked out from its rays. For `4f_scan_system` both systems are run, so the second can be checked against the first. `Bench.summary` stays on the whole design, so the chief ray at the plane is the first ray of the spot diagram. Helpers that launch rays themselves (`spot_convergence`) now use the evaluated state.
**Rejected:** deleting surfaces behind a plane with the stop behind it (the stop goes too); a plane in glass or water (the gap must be in air for now); anything done by hand in OpticStudio.
**Not tested against Zemax:** the ZOS-API calls above (see the PR); rows say "no Zemax run yet" until the run.

## 2026-12-05: Review of round 11: the evaluation-plane step never asks Zemax to delete its image surface
**Decision:** (1) `cut_off_at` deletes only the surfaces between the dummy surface and the image, sets the dummy's thickness to 0 and flattens the image, so the image is at the plane; it refuses an image with an aperture, and checks the image's z. The round-11 code deleted the image surface too, which OpticStudio does not allow, so the truncated system would have failed on its first run. `insert_plane_surface` also checks that the surface behind the plane did not move, `global_z_mm` that `GetGlobalMatrix` succeeded, and `set_setting` that an analysis took its `Surface`. Each failure stops that system only. (2) The whole-system RMS spot compares Zemax's 331 rays with RayCrafter's rays launched at the same pupil points, summed alike (`rms_spot_at_pupil_points`); RayCrafter's own spot RMS differs from that sum by up to 0.75 % on evaluation_plane_stop_behind, which would have been scored as a difference. (3) Where both systems are run (4f_scan_system), a row sets Zemax's two Wavefront Map RMS side by side, not scored. (4) The re-exported immersion designs say "Awaiting a Zemax run of the new export".
**Why:** (3) At 4f_scan_system's plane the beam is at a near-perfect focus (RayCrafter 0.004 to 0.063 waves), so a reference sphere centred elsewhere, or a plane, would show at once; a wrong radius about the right centre would not, and matters little at a focus. evaluation_plane_stop_behind is kept: its RMS spot differs only 37 % on axis from the cut-off aiming, but the cone is two thirds as wide, so the MTF rows separate the two far beyond tolerance.

## 2026-12-05: Round 12: pin dev bcad38e; Zemax run 8 read and scored (evaluation plane, immersion designs)
**Decision:** (1) Pin moved to `bcad38e` (only tests changed since `f3d17b8`, #251): no verdict of any other design moved (before 810 / 90 / 11). (2) Zemax run 8 is read: the four immersion designs now match on every row (their water and diamond model glasses have RayCrafter's index at the design wavelength to 1e-8); `4f_scan_system` and the new `evaluation_plane_stop_behind` have evaluation-plane rows that do not all match (raycrafter #264). (3) The glass rows now include the object's medium (Zemax's surface 0), which `immersion_object_under_coverslip` tests. (4) `light_share` records a RayCrafter vignetting failure as declined, not as a crash (raycrafter #263: `Bench.vignetting` raises with the plane in front of the stop).
**Why:** (3) the pairing skipped surface 0, so the object's water was never compared. (4) the run stopped at the first design that raised, so nothing after it was compared. The 4f whole-design FFT PSF files (52 MB each) are left as they are; a coarser FFT PSF sampling for such runs is proposed in the PR, not made, since any change to `zemax_analyses.json` sampling marks the design pending.

## 2026-12-05: Review of round 12: Zemax's wavefront at a surface that is not the image leaves out the defocus to the paraxial focus
**Decision:** (1) Where Zemax analyses the whole system at the plane's surface, its Wavefront Map, FFT PSF and FFT MTF rows are "not comparable" (shown with the largest difference, no verdict); its rays, RMS spot and MTF cutoff stay scored. (2) The `Bench.vignetting` failure (raycrafter #263) is a row with no verdict on the page, and `light_through_rows` no longer needs a share. (3) The f-number note says what each number is: Zemax's paraxial entrance pupil, RayCrafter's real beam.
**Why:** (1) On 4f_scan_system the whole system's maps equal the image-moved system's (which RayCrafter matches) once 0.0442 waves of rho^2 are added, at all three fields, every other term alike to 1e-4; on axis the whole-system map has no rho^2 on either design, so it is referred to the paraxial focus. On evaluation_plane_stop_behind Zemax's own rays at the plane (optical paths about a sphere on the chief ray) give 0.0295 waves on axis, RayCrafter 0.0294, Zemax's map 0.0044; with the defocus put back its map at 0.25 deg gives 0.0226, RayCrafter 0.0219. raycrafter #264 is not a RayCrafter error. (3) evaluation_plane_stop_behind: paraxial pupil 12.125 mm, real beam 12.097 mm (iris behind a focus); the rays agree at the image to 2e-8 mm. Kept a Fail, as on US02158507-1 (2026-12-03).
**Verdicts:** 929 / 97 / 18 to 929 / 95 / 12: the eight whole-system wavefront, Strehl and MTF rows of the two designs (2 Partial, 6 Fail) are no longer counted.

## 2026-12-04: Black boxes are held as a ray-transfer function with optical path (#29)
**Decision:** a surrogate of a black box lens is, per wavelength, rotationally symmetric order-7 polynomials giving the output ray and the optical path from the input ray on a flat plane in front of the lens (600 numbers), with an order-4 polynomial for where it blocks. Format: `evaluation_tools/blackbox/FORMAT.md`. Nothing is interpolated between wavelengths or extrapolated outside the sampled domain.
**Why:** on held-out rays of three Thorlabs scan lenses (SL50-2P2, LSM54-850, LSM04-BB forward boxes; OpticStudio 24.1.3) the largest error over the sampled domain is 6e-6 mm at the image and 2.9e-4 waves of path, against #33's 1e-4 mm. Spots and wavefront come from one model and field dependence is built in. A paraxial envelope with Zernike maps per field (the alternative) was not built: it handles field dependence badly. The path comes from the normalised batch trace's "OPD" short of the image, which is the path from the ray's point on surface 1 (checked against `OPTH` to 1e-14 mm); the trace from position and direction gives none.

## 2026-12-04: Black box surrogates are interpolated in wavelength (#29); the reference is Zemax's rays
**Decision:** (1) a surrogate with at least 12 sampled wavelengths is interpolated between them, never beyond: each ray-transfer coefficient is a least-squares sum of um**-8, -6, ... 6 (clipping: the nearest wavelength's). 780, 800, 920, 940, 950, 1040 and 1050 nm are sampled themselves. (2) A ray is blocked only where blocked rays were sampled (a floor on u, v, w). (3) Black boxes are validated against Zemax's own traced rays, not the `RSCE`/`RWCE` operands. Supersedes the "nothing is interpolated" of the entry above.
**Why:** (1) with each interior wavelength left out in turn, the error is that of the fit (at worst 5.5e-6 mm and 1.2e-4 waves); a cubic spline gave 0.1 waves, polynomials in 1/um up to 100 times worse than the powers. (2) the clipping polynomial blocked 6 % of the LSM04-BB's on-axis reference rays, in a corner random test rays hardly reached; with the floor, 0 of 256,511 reference rays are misjudged. (3) on the two LSM boxes the operands differ from Zemax's own rays and OPD by up to 30 % in spot (cause not found); the surrogate agrees with the rays. On the SL50 the two agree.

## 2026-12-05: Black-box lenses are a third kind of design, with the vendor file kept out of git
**Decision:** black-box lenses go in `designs/blackbox/<lens>/` (not `designs/blackbox_<part>/` as #33 said, nor `from_zemax/`). The vendor's archive goes in the design's `vendor/`, which `.gitignore` excludes; `zemax_analyses.json` names it (`zar`), the lens file inside it (`zmx`) and the page to download it from (`zar_source`). `make_zemax_reference.py` unpacks it with Zemax's own tool (`zemax_archive.py`, shared with the probe and sampling scripts). That tool puts the `.ZBB` in Zemax's `BlackBoxes` folder itself and keeps a box of the same name already there, so the run records the SHA-256 of the box Zemax traced rather than proving it is the archive's (that would mean unpacking over an installed box).
**Why:** agreed with Rob. A black box is evidence for the surrogate, not for reading a `.ZMX`, so it fits neither kind. Vendor files are not ours to publish. One script for every design, as the repo's rule says; a separate black-box script was rejected. A per-design `vendor/` keeps each design self-contained and is seen by the Zemax PC through Dropbox.

## 2026-12-05: Apodization explains the LSM operand puzzle; Optiland's rows are weighted as Zemax's
**Decision:** where Zemax's file has a Gaussian apodization, Optiland's RMS spot is weighted by intensity and its RMS wavefront by amplitude, as Zemax's `RSCE` and `RWCE` are, and the "Strehl ratio, FFTPSF" row divides Optiland's by the Strehl ratio of a perfect pupil with the same apodization (Zemax's reference). The "as it comes" Strehl row stays and fails. Zemax's own rays are weighted the same way in the check of Zemax against itself (`compare_optiland`). Supersedes the "(cause not found)" of the 2026-12-04 entry on interpolation.
**Why:** the LSM54-850 and LSM04-BB files have `GFAC 1 1`; with that weighting the surrogate matches every operand (RMS wavefront to 0.2 %, Strehl to 0.006), and Zemax's own rays reproduce SMOD4.5's operand to 1.5 % (it was "46 % off"). Optiland's Zemax reader ignores GFAC (upstream entry 46), so designs read from a file are evenly lit and unchanged; only SMOD4.5 among them is apodized, and it is left to its own issue.

## 2026-12-05: A black-box surrogate is held to the limits of #33, not to rounding
**Decision:** a black-box page (`pages/blackbox_page.py`) scores rays to 1e-4 mm, ray directions to 1e-6, OPD and Zernikes to 0.01 waves, RMS wavefront to 0.01 waves (or 10 %) and Strehl to 0.02 (`tolerances.SURROGATE`, swapped in only while its rows are built). Other rows keep the shared limits. The surrogate's system is rebuilt from our Zemax run surface for surface (`surrogate_system.py`), not from the vendor's file, which Optiland refuses; that refusal is a Fail row where the file is at hand.
**Why:** a fitted surrogate is not the same lens read from the same file; the shared limits (1e-6 mm) are rounding. #33 set these limits before the work. Rebuilding from Zemax's surfaces places the box where Zemax does, so the same comparison code serves both kinds. Needs review (CLAUDE.md: a change to how a verdict is reached).

## 2026-12-05: A vendor archive is read without Zemax, for Optiland only
**Decision:** `from_zemax/zar_file.py` reads a Zemax archive (`.zar`) directly: records of a 0x288-byte header (sizes, UTF-16 name) and data, packed with MSB-first LZW, 9 to 16 bits, no clear codes. `blackbox/compare_zemax.py` uses it to try Optiland on the archive's lens file as authored (refused on all three lenses). The copy of the lens file that `make_zemax_reference.py` was to leave in `vendor/` is dropped. Zemax's own runs still unpack with Zemax's tool.
**Why:** no Zemax step was needed just to get a file out. The format is checked by every file of three archives unpacking to its stated size, and each black box having the SHA-256 Zemax recorded when it installed it.

## 2026-12-05: Answers to the review of PR #121
**Decision:** (1) A black-box comparison run without the vendor's archive keeps the earlier run's `vendor_files`, or records the file as not checked (a Fail row), so the as-authored failure cannot drop off a page. (2) The black boxes' scoreboard counts are a column of their own, "Surrogate", not Optiland's. (3) A Zemax ray with a vignette code counts as blocked when fitting, and a floating aperture outside the box is rebuilt in the surrogate's system; any other surface aperture there is refused. (4) `compare_probe.py` is removed: the probe does not record the apodization, and `compare_zemax.py` does the same against the full run. (5) A Gaussian apodization whose factor a run did not record is read from the lens file's `GFAC`, or refused. It is not taken as uniform.
**Why:** for (3), no ray of the three Thorlabs samples was vignetted (all blocked rays have error 6), and the SL50's 13.3 mm floating aperture is never reached (12.31 mm at most), so fits, comparisons and pages are unchanged. For (5), correcting the entry above: paraxial_excitation_chamber and scan_and_tube_lens are "Gaussian" with factor 0, which Zemax lights evenly, so SMOD4.5 is still the only apodized design made in Zemax.

## 2026-12-05: SMOD4.5's RMS spot is scored against Zemax's operand; Zemax's RMS wavefront is weighted by amplitude
**Decision:** SMOD4.5's Optiland analysis is re-run with Zemax's own rays weighted by the file's Gaussian beam (#120). Zemax then agrees with itself, so its operand is trusted, and Optiland's two "RMS spot against field" rows go from Match to Fail (44 % and 87 %). Their note names the cause: Optiland's reader ignores `GFAC` (issue 117). RayCrafter's column is unchanged except for one row that now matches the operand.
**Why:** the earlier Match was against Zemax's unweighted rays, which is not what Zemax reports. Also found: on every apodized design, Zemax's `RWCE` equals the amplitude-weighted RMS of its own rays (within 1 %), not the unweighted one (raycrafter #244 said unweighted; corrected there). SMOD4.5's "Not working" cause now says RayCrafter weights by intensity and Zemax by amplitude.

## 2026-12-05: A black-box page puts the layouts and RayCrafter first
**Decision:** a black-box page shows, in order: Zemax's 2D layout above RayCrafter's, RayCrafter against Zemax, then the surrogate in Optiland (`blackbox_page.ordered_body`; rule in CLAUDE.md). `save_zemax_layouts.py` saves a black box's Cross-Section, opened from the vendor's archive. Until RayCrafter can load a surrogate (raycrafter #266), its places say so, and the lede and "Not working" box start with it.
**Why:** Rob: people look at the two layouts first and care most about them, and few expect a black box to work in Optiland. RayCrafter's own picture waits on raycrafter #266.

## 2026-12-05: A black box in a system: lenses inserted by script, Optiland built from Zemax's record
**Decision:** #34's design (`LSM54-850-in-system`) is the vendor's file with a tube lens and a
focusing lens inserted behind the box by `make_zemax_reference.py` (`inserted_surfaces`), each
with its rim as a floating aperture, so that the tube lens clips the edge of the scan. Optiland is
built from Zemax's `system.json` of that run, with the box's surrogate (`black_box`).
**Why:** a vendor's file may not be changed or committed, and nothing is set by hand in Zemax.
Clipping by a later part tests where the surrogate puts the rays leaving the box (#34). An ideal
(Paraxial) objective was rejected: its OPD mode is a known disagreement (raycrafter #217).

## 2026-12-05: No known-answer black box (#27)
**Decision:** #27 (encrypt a lens we hold as a BBL, and check the surrogate against both) is closed as superseded; #26 is closed.
**Why:** Rob. The surrogates are validated against Zemax's own rays through three real vendor boxes and one in a system, which is what #27 was for. Not covered: the surrogate against an open prescription in Optiland. A BBL may also need a hand step in OpticStudio, which the rules forbid.

## 2026-12-05: Review of the black-box work: verdicts stand; the LSM boxes' "RMS spot as it comes" is #133's
**Decision:** no verdict or tolerance changed (scoreboard identical). On LSM54-850 and LSM04-BB, "RMS spot against field, RmsSpotSizeVsField as it comes" (86 %, 88 %) is now put down to Optiland's unweighted RMS spot (#133), not ring weighting alone: a row note where both programs have the beam (`zemax_run_cases.apodization_unweighted_note`), and the pages' "Not working" items. LSM54-850-in-system's paraxial item gave "no number"; it is 806 mm against -16.14 mm. The black-box counts say they are of the surrogate in Optiland.
**Why:** Optiland's own hexapolar rays weighted by the beam come within 6 % and 10 % of Zemax, so ring weighting is the small part. The in-system OPD fail (#119) was re-checked: given Zemax's exit pupil, 9e-5 waves. Surrogate fits, the in-system lenses (against RayCrafter's catalogue) and the four repros were checked and stand.

## 2026-12-05: RayCrafter pin moved to dev 0f7bef6 (round 13)
**Decision:** pin moved from bcad38e to 0f7bef6 (#267 black box as a part, #244 RMS wavefront of an apodised beam weighted by amplitude, #134 scan mirror in relative illumination and overlays, #249 image simulation and Seidel sums at the evaluation plane). RayCrafter totals 930/95/12 to 933/93/11. The three apodization_gaussian designs' "RMS wavefront, every field" go Partial to Match (Zemax's `RWCE` is amplitude-weighted, as RayCrafter now is). SMOD4.5's RMS wavefront row goes Fail to Partial (0.01854 to 0.009835 waves, the fail limit being 0.01); its prose no longer names #244. No `.zmx` export changed.
**Why:** the intensity-weighted RMS wavefront was the cause named for those rows; #244 removed it.
**Review:** SMOD4.5's Partial is at the edge: 0.009835 of 0.01, at 10 deg and 0.85 um (RayCrafter 0.1538, Zemax's operand 0.1637; its ray integration and Zernike fit 0.1615 and 0.1642). The same lens exported (fold_SMOD45) fails at 0.01044. The verdict is left to the rule, and the page says plainly that it is only just Partial and that the gap (raycrafter #199) is beyond Zemax's own spread.

## 2026-12-05: RayCrafter on the black-box pages: built from parts, scored at the surrogate's limits
**Decision:** each black-box design is built in RayCrafter as a user would (`blackbox/raycrafter_bench.py`): the box from its "Whitebox" entry, in-system lenses from the Thorlabs catalogue (design.json `raycrafter_lenses`; the first ACT508-500-B turned round), Zemax's beam (a Gaussian `GFAC` G is fill factor 1/sqrt(G)), fields, wavelengths and image plane, the source plane on Zemax's surface 1. `raycrafter_comparison.py` compares it with our Zemax run (the rows of a design made in Zemax) and first checks that RayCrafter's packaged surrogate equals the validated one (SHA-256 of the canonical JSON; a difference stops the run). RayCrafter's rows use `tolerances.SURROGATE`, as Optiland's. Seidel sums, which RayCrafter refuses for a box, are a Fail row with its words.
**Why:** RayCrafter cannot read the vendor's file, so nothing is worked round. Results: rays within 1.1e-6 mm of Zemax's on every design, the tube lens stops the same 46 of 331 rays; RMS wavefront (amplitude-weighted since raycrafter #244) matches to 0.002 waves. Partial: SL50-2P2's focal length (0.00012 %, the fit's first-order matrix); in-system RMS wavefront and MTF, where Zemax disagrees with itself (its Wavefront Map of the cut pupil, 1.837 waves, is 6 % below its own rays, 1.995; RayCrafter 1.954). Three shared edits: the "scan is left out" sentence of the stopped-rays note is collapsed; a RayCrafter row with no plot links to RayCrafter's table (it went to Optiland's); "black box" with a space is a black-box cause on the failures page.

## 2026-12-05: Review of the black-box RayCrafter column (PR #139)
**Decision:** (1) RayCrafter's map RMS (`wavefront_map_fit`) weighs every point alike, as the RMS we take of Zemax's Wavefront Map does; since raycrafter #244 it was amplitude-weighted. (2) `compare_raycrafter.compare_mtf` compares at RayCrafter's own frequencies, as `from_raycrafter/compare_zemax.py` does. (3) RayCrafter's refused Seidel sums have no verdict where Zemax's own table warns that a surface may invalidate it. (4) Proposed and withdrawn: a first-order limit of 1e-3 % for surrogates (their focal length comes from the fit). Thresholds wait for Rob's review, so SL50-2P2's focal length (0.000119 % against the shared 0.0001 %) stays Partial. Supersedes the Seidel Fail and the "Zemax disagrees with itself" of the entry above.
**Why:** (1) in-system at 14.5 deg: RayCrafter 1.954 amplitude-weighted, 1.830 evenly; Zemax's map 1.837, its own rays 1.866 evenly and 1.976 weighted, so Zemax agreed with itself. Only Gaussian beams change (in-system alone has a map row). (2) the 0.231 MTF was a straight line drawn between RayCrafter's points 4.5 cycles/mm apart; at its own points 0.003 to 0.006, and Zemax's FFT MTF agrees with the MTF of its own Huygens PSF to 0.02. No from_zemax verdict moved. (3) Zemax's table gives the box 13.7 waves of astigmatism and nothing else; RayCrafter's Seidel sums are scored on no other page. Optiland's black-box Seidel rows are left as they are. (4) a surrogate's paraxial numbers come from its fit, not rounding (SL50-2P2: 0.000119 %). Totals 978/96/15 to 980/94/11.

## 2026-12-06: RayCrafter pin moved to dev 8fed724 (release candidate v0.0.10)
**Decision:** pin moved from 0f7bef6 to 8fed724 (RayCrafter #237, #263, #234, #270, #271); every analysis re-run, no export changed, no threshold changed. RayCrafter column 986/88/11 to 1001/74/10: 15 RMS wavefront rows Partial to Match, fold_SMOD45's Fail to Partial, nothing worse.
**Why:** the only numbers that moved are RMS wavefront (#271: the pupil sum over a square grid, 1 % short at 33 points, became polar Gauss-Legendre points); the Seidel (#237), vignetting (#263, #234) and black-box refusal (#270) changes touch no verdict. Prose of 12 designs re-read.

## 2026-12-06: RayCrafter pin moved on to v0.0.10 (4dc1c22)
**Decision:** pin moved from dev 8fed724 to the v0.0.10 tag (4dc1c22), after the release reviews (#229 Seidel signs behind an intermediate image, tolerancing vignetting, GCAT export of imported lenses, Gaussian round trip, refusal messages). Every analysis re-run: no verdict and no number moved against 8fed724 (only the version strings); no export changed.
**Why:** the release is what users get. Totals against 0f7bef6: 986/88/11 to 1001/74/10. Supersedes nothing; extends the 8fed724 entry above.

## 2026-12-06: Zemax's linear pupil mapping is named on the MTF rows it explains (#141)
**Decision:** the 26 MTF rows that evaluation #141 (cause C) attributes to Zemax's FFT MTF taking the direction cosine as linear in the pupil are annotated and grouped as a named cause; RayCrafter, every verdict and every threshold are unchanged (`pages/linear_mapping.py`).
**Why:** the difference follows Zemax's own pupil-mapping residual (r = 0.98), but a Partial row must not look like a pass, and the project owner decides whether to compare against a "Zemax FFT convention" MTF.

## 2026-12-06: New design Cousa (Pacific Optica objective): a black box that is a loose download
**Decision:** adds the design `designs/blackbox/Cousa/` (a new design, so no existing verdict moves; the scoreboard is unchanged and lists it as "Zemax not run yet"). Its vendor files are loose (`.zmx`, `.ZBB`, `.ZDA`, from `Cousa_BlackBox.zip`), not a `.zar`: `zemax_analyses.json` names them (`zmx`, `zbb`, `zda`, `zbb_source`, `vendor_sha256`). `make_zemax_reference.py`, `save_zemax_layouts.py`, `probe_blackbox.py` and `sample_blackbox.py --design` open them as an archive is opened: copied to a temporary folder, the box placed in `BlackBoxes` unless one of the name is there (then it must be the same), size and SHA-256 in `run.json`. The file has Float By Stop Size (`blackbox/pupil.py`), a circular aperture on the stop, and glass behind the box, so the surrogate's image is the end of the 20 mm air gap (`image_beyond_box_air_gap`).
**Why:** Rob asked for it. SEAWATER, which the file puts behind the 0.17 mm coverslip as a stand-in for tissue, is replaced in the Zemax run by script (`replaced_glass`, `zemax_replaced_glass.py`) by a model glass fitted to RayCrafter's water at the file's wavelengths, as RayCrafter exports water elsewhere; every value is read back and the page says so (Rob, 2026-12-06). Alternatives rejected: keeping SEAWATER (RayCrafter has no sea water, and two media would be compared) and substituting by hand. The surrogate is sampled over 0.80 to 1.30 um (the vendor's range) and to 5.5 deg (the vendor's usable scan), not the Thorlabs lists.

## 2026-12-06: Cousa's coverslip: BK7 in Zemax, an N-BK7 window in RayCrafter
**Decision:** the 0.17 mm BK7 coverslip of Cousa's file stays BK7 in the Zemax run, as authored; RayCrafter's bench builds it as an N-BK7 window (`raycrafter_coverslip` in `design.json`, said in the page's detail). Rob, 2026-12-06.
**Why:** RayCrafter has no old BK7; the two glasses' indices differ by about 1e-4, over 0.17 mm. Replacing BK7 in Zemax as well was not wanted: only the tissue stand-in (SEAWATER) is changed there.

## 2026-12-06: Cousa's results: RayCrafter 11 of 12 match; the fit order is now chosen from the path error
**Decision:** Zemax's run and both comparisons are committed; the surrogate is not, as for the others. RayCrafter: 11 match, 1 fail (chief ray at the image, 0.0019 mm, raycrafter #282). Optiland's surrogate: 17 match, 5 fail (paraxial numbers, issue 45; vendor file refused; two RMS rows of other meaning). `fit_blackbox` now takes the lowest transfer order of 7, 9, 11, 13 whose worst held-out path error in the lens file's own beam is at most 0.001 waves at every wavelength (`choose_order`; the order and the error of each order tried are in the surrogate's `source.transfer_order`). Rob approved it. The Thorlabs boxes stay at 7 (their path errors, 1e-7 to 3.5e-5 waves, are far under the target) so their packaged surrogates were not touched; Cousa takes 9 (0.0103 waves at 7, 0.00078 at 9).
**Why:** at order 7 Cousa (NA 0.5, a 20 mm pupil) had 0.0103 waves and its OPD and Zernike rows were Partial in Optiland (0.0126 and 0.0103 waves); at 9 they match (0.0011 and 0.0007 waves). The target is 1/10 of the match limit of evaluation #33 and 25 times the worst Thorlabs error; order 11 would give 0.00005 waves at three times the size of order 7, which the target does not ask for. A rule on the error replaces a per-lens constant. The bench builds the box at the start of the axis because its input plane (the stop) is 1 mm inside the barrel and the source plane cannot be inside a box, offsets each beam so its chief ray crosses the axis at the stop (`raycrafter_bench.chief_ray_offset_mm`; RayCrafter's chief ray then has Zemax's slope in the water, 0.0029453, and is within 0.0000022 mm of Zemax's at its image; without the offset the slope is 0.00096), and, as RayCrafter keeps the image plane 1 mm behind the last element (Zemax's is 0.35 mm), puts the evaluation plane at Zemax's image. Also fixed: `fit_blackbox.reference_check` raised `TypeError` (a field angle shadowed `largest`), so no Cousa fit could be made.

## 2026-12-06: Pin moved to RayCrafter dev 151f7fa (round 16); Cousa's RayCrafter column 12 of 12
**Decision:** the pin moves from v0.0.10 (4dc1c22) to dev 151f7fa (round 16: Cousa's Whitebox part, raycrafter #282, and the version label from git). Every from_zemax and from_raycrafter design and the five black-box RayCrafter comparisons were re-run, and every page rebuilt. Verdicts that moved: Cousa's chief ray at the image Fail to Match (0.0019 mm to 2e-7 mm; the summary reads it on the evaluation plane, raycrafter #282), and the row "RMS wavefront against field" of US02158507-1 and twinkle_scan_lens, both Partial to Match. RayCrafter totals 1012/74/11 to 1015/72/10; Optiland and the surrogate are unchanged.
**Why:** the two wavefront rows are not from round 16. `compare_raycrafter` had not been re-run on the from_zemax designs since dev 0f7bef6 (their stored results named it), so they missed raycrafter #271 (4259c54, merged in 8fed724, in v0.0.10): the RMS wavefront of an uncut pupil is summed over polar Gauss-Legendre points, not the PSF's square grid, which was 1 % short at 33 points. Running the two designs at 85a1676 (the parent) and 4259c54 gives the old and the new numbers (US02158507-1: 0.0012 to 0.0006 waves; twinkle_scan_lens field sweep: 0.00078 to 2e-8 waves, flat image 0.0012 to 7e-11 waves); #275 (autofocus quadrature, 38e21e7) does not move them. The same change moves RMS wavefront numbers quoted in the text of SMOD4.5 (0.0098 to 0.0087 waves, still Partial), scan_and_tube_lens_20240508 (0.0038 to 0.0049, Partial) and relay_custom_spha (the number RayCrafter reports, 7.651 to 7.660); their prose is updated.

## 2026-12-06: Download buttons on every design page (#154)
**Decision:** each design page has buttons for its `.raycrafter` bench and the `.zmx` Zemax was run on (the exported one for designs made in RayCrafter, the source file for designs made in Zemax; a black box only the bench), with file name and size, in the header. GitHub Pages serves the repository root, so the committed files are already published and the buttons link to them; nothing else is published and vendor files never are. A black box's bench is built in code, so `raycrafter_comparison.py` now saves it as `<lens>.raycrafter`. A hidden `open-in-raycrafter` container with the file's repo path is left for the "Open in RayCrafter" button (raycrafter #292).
**Why:** people want to open a design in RayCrafter or Zemax without cloning the repository.

## 2026-12-06: A probe for the loss in a black box (`probe_blackbox.py --transmission`, raycrafter #289)
**Decision:** a scripted probe traces rays through a box polarised and unpolarised, at the surrogate's wavelengths, with the glass behind it (Cousa's coverslip) and a 100 mm path in it as controls, and writes `transmission.json`; no transmission table is stored yet. Tested against a stand-in for OpticStudio only: the polarised trace (`CreateNormPol`) has not been run in Zemax.
**Why:** RayCrafter now gives a black box's GDD from the surrogate's path, but a transmission needs data. The unpolarised trace through Cousa gave intensity 1.0, which may only mean that trace models no loss; the controls say which.

## 2026-12-06: FORMAT.md: the surrogate's GDD (raycrafter #289)
**Decision:** FORMAT.md says that a ray's GDD follows from `E` against wavelength, and gives the formula and the on-axis values at 920 nm; the files do not change.
**Why:** RayCrafter now uses it, and the formula holds for any phase path, so the file already carries what it needs.

## 2026-12-06: Transmission probe: the first Zemax run failed on `CreateNormPol`; a second route added (raycrafter #289)
**Decision:** `probe_blackbox.py --design Cousa --transmission` ran on OpticStudio 24.1.3 / ZOSPy 2.2.0: the unpolarised trace gave 1.0 everywhere, every polarised call failed with `No method matches given arguments for IBatchRayTrace.CreateNormPol (int, RaysType, int)`. `CreateNormPol` takes `(MaxRays, rayType, Ex, Ey, phaX, phaY, toSurface)` and the batch's `AddRay` takes the polarisation components (ZOS-API 2025 R2 reference, the 24.1 one was not reachable), so the probe now tries three documented ways of calling it in order, records which worked and the .NET overloads in `transmission.json`, and also runs Zemax's own Polarization Transmission analysis (whole system, then cut after the box; text and ZOSPy's parsed numbers). No verdict changed.
**Why:** a second independent route means one run of the probe can answer even if one call is still wrong. Tested against a stand-in only.

## 2026-12-06: Pin moved to RayCrafter dev 6dc820f (v0.0.11.dev62); no verdict and no number moved
**Decision:** the pin moves from dev 151f7fa to dev 6dc820f (needed to read project format 29, which the new Cousa benches are saved in). Every from_zemax design (`analyze_raycrafter`, `compare_raycrafter`), every from_raycrafter design (`compare_zemax`), the five black-box RayCrafter comparisons and every page were re-run. The scoreboard is identical before and after (RayCrafter 1015 match / 72 partial / 10 fail, Optiland 100/18/93, surrogate 73/5/31, every non-matching row the same), and no stored number moved: the results differ only in the version they name (a script compared every `zemax_comparison.json` leaf before and after).
**Why:** the 21 commits between the two pins are the report redesign (stages 1 to 8), an automatic colour rule (#284), black-box stamps in the 2D views, status-bar and chip changes (#283) and the project format 29 upgrade; none touches a calculation compared here, and the re-run confirms it. Zemax-side exports are unchanged: `export_zmx --check` finds every `.zmx` current.

## 2026-12-06: Every committed `.raycrafter` resaved in the current format (format 29); no optics changed
**Decision:** all 48 committed benches (43 in `from_raycrafter`, the 5 black-box benches of #155) were loaded and saved with RayCrafter dev 6dc820f (formats 15 to 28 become 29), as a separate commit; nothing else was changed, and superseded/ and every `*_reference_output/` were left alone (Rob, 2026-12-06). Only `cut_cone_object_point` changes more than the format and added keys: its single-value `image_radius_mm` (null) became the tangential, sagittal and semi-aperture fields (all null), which RayCrafter's own upgrade does.
**Why:** every design re-run with and without the resave gives identical results (no `zemax_comparison.json` leaf differs; scoreboard identical), `export_zmx` updated the 43 records with "the export is the same" and changed no `.zmx`, and `--check` finds all current, so no Zemax run is invalidated. The five black-box benches equal what `raycrafter_comparison.py --bench-only` rebuilds. The two Cousa scan-engine benches keep Rob's bytes (already format 29).

## 2026-12-06: Two new designs: Cousa behind a scan engine, with achromats and with paraxial lenses
**Decision:** adds `designs/from_raycrafter/cousa_with_achromat_scan_engine/` (AC508-100-B x2 and ACT508-200-B in front of Cousa) and `cousa_with_paraxial_scan_engine/` (paraxial f = +100 and +50 mm), Rob's benches as given (a new design, so no verdict moves; both are listed as "Zemax not run yet" until Rob runs them). They are `from_raycrafter`, not black box: the `.raycrafter` bench is the design and what is exported; the black-box category is for a box alone against its own vendor file. RayCrafter cannot export a black box, so the `.zmx` holds three flat placeholder surfaces for it and `make_zemax_reference.py` splices the vendor's surfaces 1 to 3 (never committed) in before Zemax loads it, after checking the vendor's two thicknesses against RayCrafter's box (`black_box_export.py`, `black_box_splice.py`, `zemax_archive.py`).
**Why:** Zemax must trace the real Cousa, not RayCrafter's surrogate. Zemax's fields are 0 and 7.5 degrees: RayCrafter's export writes each pair of absolute angles once, so the bench's -7.5 degrees merges with +7.5, and `compare_zemax` says so (`fields_merged_by_the_export`). The `.zmx` button is labelled as holding a placeholder. Not run: the full comparison against real Zemax data (a dry run of the box rows against Cousa's own output passed).

## 2026-12-06: Review of the Cousa scan-engine benches (#161): no Zemax-saved copy of a spliced file
**Decision:** for a bench with a vendor's black box spliced in, the run keeps no `as_exported/saved_by_zemax.zmx` (it would be a lens file holding the vendor's surfaces, in a committed folder); `system.json` and `prescription.txt` stay, as for Cousa itself. The page says that Zemax was given the export with the box put in (not "exactly as exported") and, visibly, which beams Zemax has only as another field (`fields_merged_by_the_export`). The prescription leaves out a value Zemax does not give only on a black-box surface; elsewhere it still counts as 0 and shows.
**Why:** vendor files are never committed or offered; the other two were said only in collapsed prose or not at all. Scoreboard unchanged. (One exception since: Thorlabs' OAP files, 2026-12-15 "Thorlabs off-axis parabola files are committed as downloaded".)

## 2026-12-06: Cousa behind a scan engine: Zemax's results; the one Fail is the vendor's 10 mm stop
**Decision:** Zemax's runs of `cousa_with_achromat_scan_engine` (21 match, 1 partial, 1 fail) and `cousa_with_paraxial_scan_engine` (23 match) are committed with their comparisons and pages. The fail ("Rays stopped by apertures and mirrors", 5.74 %) is raycrafter #294: Zemax's vendor file has a 10 mm stop in front of the box that the Whitebox surrogate lacks (it was fitted with that stop widened), and the achromat engine's beam reaches 10.1 mm at 7.5 degrees; no tolerance or verdict was changed, and the bench is not given an aperture the user would not know to add. The generated "How Zemax was run" paragraph is shorter for a spliced box (it was 448 characters, over the page-text limit).
**Why:** the 19 stopped rays of 331 (5.74 %) are the 5.8 % (36 of 621) of RayCrafter's footprint rays beyond 10.0 mm, and the surrogate's clipping starts at 10.4 to 10.5 mm; the paraxial bench's beam (5.1 mm radius) never reaches the stop, so it matches.

## 2026-12-06: Verdict definitions (#160): a scale S for each quantity, "Zemax unsure", "can be improved", a drift guard (Rob: "go with our choices")
**Decision:** each quantity has a scale S with its reason (`pages/tolerances.py`; depth of focus and Airy radius from Zemax's working f-number, which holds for a finite object too, 10 % spot, 1 % focal length and f-number, 0.01 waves RMS wavefront, 0.05 Strehl, 0.03 MTF, others keep their limits). Match is within S/100, the earlier match limit, or a verified Zemax approximation (the linear pupil-mapping MTF rows, #141, now Match tagged "Zemax shortcut": this supersedes the 2026-12-06 decision that they stay Partial); Partial within S; Fail beyond; "Zemax unsure" where Zemax's own two methods differ by more than S. One scale for every column; rows beyond the earlier match limit and not a shortcut are tagged "can be improved". Pin moves list rows whose difference grew more than twice (`drift.py`, `verdict_rows.json`). Zemax's Physical Optics Propagation is an opt-in step (`--only pop`) for SMOD4.5, fold_SMOD45 and asphere_ACL2520U, stored and shown, not scored.
**Why:** the limits were set row by row; S ties each to something you could measure, and keeps what Zemax cannot referee out of the failures. RayCrafter 1059/73/11 became 1080/54/2 (7 Zemax unsure); Optiland 100/18/93 became 103/21/87; surrogate unchanged.

## 2026-12-06: Zemax's POP could not referee the three "Zemax unsure" MTF rows (#160)
**Decision:** the POP run of SMOD4.5, fold_SMOD45 and asphere_ACL2520U is stored and shown (`pop_comparison.py`, "Zemax against itself"), not scored, and no verdict changes: the rows stay Zemax unsure.
**Why:** the pupil is round (power 1.009 of a circle's area, not a square's) and the wavelength, fields and image surface are those of the other MTFs. But OpticStudio's automatic grid has 36 pixels across the pupil; SMOD4.5's POP MTF is still 0.09 (0 deg) and 0.03 (10 deg) past 1497 cycles/mm, where Zemax's own traced rays' cone ends (sin 0.636), and ACL2520U's 1.3 um image pixel allows 380 to 439 cycles/mm against the 1608 the rays reach. POP's MTF is 0.06 to 0.55 from every method, never within S (0.03) of any.
**Storage:** the POP irradiance grids (15 to 19 MB of text each) are kept gzipped, `field_<n>_irradiance.csv.gz`, byte-identical when decompressed; the run now writes them that way. Rob (2026-12-06): "Compress. At some point we may need to do a cleanout of old stuff. But we keep it for now."

## 2026-12-06: Pin RayCrafter dev cce2c37 (v0.0.11); "Rays stopped" scored from Zemax's pupil points when rays are unpaired
**Decision:** the pin moves to cce2c37 (the v0.0.11 release candidate). `raycrafter_rows.stopped_rows` now also scores a field whose rays do not pair (RayCrafter refitted its pattern to the opening) from `raycrafter_at_zemax_pupil_points`: Zemax's stopped rays against RayCrafter's own rays launched at Zemax's pupil points. Before, such fields had no row, so a stop RayCrafter lacked could not show.
**Why:** raycrafter #294 makes the Cousa surrogate clip at the vendor's 10 mm stop, so `cousa_with_achromat_scan_engine` stops 19 of 331 rays as Zemax does (Fail 5.74 % becomes Match, 0 disagreeing). Its rays are then unpaired and the row would have vanished (hiding a Match is harmless, hiding a Fail was not acceptable). `cut_cone_object_point` gains the same row (10836 / 10836 of 27937, Match). No tolerance changed.

## 2026-12-06: A field scan is not cut by RayCrafter's stops below a field Zemax stops nothing at
**Decision:** `first_angle_with_stopped_rays` uses RayCrafter's vignetting analysis only beyond the largest detailed field where Zemax stops none of its rays (image surface's aperture included, `surfaces.csv`) and that lies below Zemax's first stopped one (review of PR #166).
**Why:** after raycrafter #294, blackbox/Cousa's sweep was cut from 1.5 deg by RayCrafter's analysis alone, though Zemax's rays all get through up to 3 deg (its stop is its pupil; RayCrafter's 20 mm beam is that wide across its own direction, so it clips a sliver). The cut hid that RayCrafter stops light Zemax does not, and its 0.9 % lower RMS wavefront from 0.15 deg (raycrafter #298). LSM54-850-in-system, twinkle_collection and US005899585 keep their cuts.

## 2026-12-06: Cousa in the visible and to 7 degrees: two sampling bands, fit PASS or FAIL (raycrafter #299)
**Decision:** Cousa is sampled from 0.40 to 1.30 um and to 7 degrees (a point 2 mm off the axis at f = 20.03 mm is 5.7 degrees), so that it can be used backwards to collect fluorescence. One Zemax run holds 24 wavelengths, so there are two runs, `infrared` (the existing 16, 0.80 to 1.30) and `visible` (16: 0.40 to 0.675 every 0.01 to 0.03 um with 0.45, 0.51 and 0.65 among them, then 0.71, 0.75, 0.78 to meet the infrared), in `samples_range/Cousa/<band>/`. `fit_blackbox` merges them, interpolates as one band if its leave-one-out error is within the limits of #33 (0.1 um, 0.01 waves) and otherwise as separate bands (visible with wider powers if the usual 8 are not enough), written as format version 2 so that RayCrafter, which reads version 1, refuses it instead of interpolating across the gap. It ends in `FIT PASS` or `FIT FAIL`. If Zemax's box refuses the shortest wavelengths, `sample_blackbox` samples from the shortest that works (steps of 5 nm) and says so.
**Why:** 8 powers of the wavelength follow a crown glass from 0.40 to 1.30 um to 2e-9 in index but a dense flint only to 3e-6 (a wave in 200 mm of SF11 at 0.40 um; `tests/test_unit/test_blackbox_bands.py`), and Cousa's glasses are not known, so the check is made on the real fit, not assumed. The domain stays 13 mm in radius: the beam of a point 2 mm off the axis fits the vendor's 10 mm stop (clipped there, raycrafter #294), and the 3 mm margin only keeps the fit's edge outside it. Transmission (`whitebox.BOX_TRANSMISSION`, 0.86, 800 to 1300 nm) is unchanged: RayCrafter says "outside its range" in the visible.

## 2026-12-06: Cousa's visible fit: FIT PASS in two bands (raycrafter #299); the fall-back named every wavelength as refused
**Decision:** `fit_blackbox` on Rob's two runs (32 wavelengths, 0.405 to 1.30 um, 13 mm, 7 deg) gives FIT PASS with separate bands: one band over 0.405 to 1.30 um is 0.15 waves off at the held-out wavelength (limit 0.01), the visible band with the usual 8 powers 0.035, with 11 powers (-12 to 8) 0.0009; the infrared keeps 8 (0.0004). Order 11 is chosen (order 9 gave 0.0029 waves, over the 0.001 target). Worst errors: held-out rays 2.3e-7 mm and 0.00058 waves, leave-one-out 1e-6 mm and 0.00094 waves, Zemax's 206240 reference rays 3.5e-8 mm and none wrongly passed or blocked. The file is version 2, so RayCrafter reads it as two bands (a beam in the 0.78 to 0.80 um gap is refused). RayCrafter's four checked beams (0.45, 0.51, 0.555, 0.65 um) now trace through it.
**Why:** the sampling fall-back (`fall_back_to_working`) tested all 16 wavelengths set together, and the box gave an error at every one while 0.40 um was in the table, so `refused_um` in `info.json` listed all 16 although only 0.40 was dropped and the other 15 were traced (62 to 63 % of the fit rays, the rest outside the box's accepted rays). It now tests each wavelength on its own, and the console says "traced N of M fit rays (x %) and ... test rays" at each wavelength. `fit_blackbox` corrects the `refused_um` of a run made before the fix to its `dropped_um`. Nothing in the IR moved: the RayCrafter rows on the Cousa page all still match, each difference the same or smaller.

## 2026-12-07: Cousa's two bands meet at 0.78 um, no gap (raycrafter #299)
**Decision:** `fit_blackbox` makes each band after the first start at the last wavelength of the band below, so Cousa is a visible band 0.405 to 0.78 um (11 powers) and an infrared band 0.78 to 1.30 um (8 powers, 17 wavelengths: the infrared run plus the visible run's 0.78). The 0.78 to 0.80 um gap is gone and RayCrafter accepts every wavelength from 405 to 1300 nm. No new Zemax run. `fit_blackbox` checks the join (`bridge_check`, acceptance rows): 0.80 um left out and interpolated from 0.78 and 0.8155 um upwards gives 2.2e-7 mm and 0.0004 waves (limits 1e-4 mm, 0.01 waves); at 0.78 um the two bands' interpolations differ by 2e-9 mm and 1.3e-6 waves.
**Why:** Rob would not release v0.0.11 with a refused 780 to 800 nm. 0.78 um alone was enough: the infrared band's own leave-one-out is no worse than before (0.00041 against 0.00042 waves), and 0.75 and 0.71 um added to it gave nothing better (0.00044, 0.00052), so the bands share one wavelength only. 8 powers on 0.78 to 1.30 um follow the glass; wide powers were slightly worse (0.00051).

## 2026-12-08: Three patent water objectives as designs made in RayCrafter (2p_tissue_phantom #3); pin dev 3af3706
**Decision:** new designs `objective_olympus_xlumplfln20xw`, `objective_nikon_cfi75_lwd16xw` and `objective_olympus_lumplfln40xw` in `designs/from_raycrafter/` (Rob asked for them): each is the default Other-catalogue part (RayCrafter #318) as it comes, object at the patent's working distance in the patent's own model water (a custom source medium, not RayCrafter's Water), the catalogue file's three object heights and 520 nm, the fields filling the part's back aperture, collimated output (Afocal Image Space). Standard `as_exported` set plus footprints at the front face and the rear lens face. Group `immersion`. The pin moves to dev 3af3706, the first commit with these parts; every analysis was re-run.
**Why:** made in RayCrafter, not in Zemax: the parts are RayCrafter's catalogue, and that route gives Zemax's numbers for what RayCrafter exports, footprints included. The patent's water keeps the stated WD and NA the specs were checked at (RayCrafter's Water moves focus about 1 µm). Not the model-glass or variant `.zmx` of lens-vault: the catalogue holds only the catalogue-glass default.
**Risk:** the 20x and 40x name legacy Ohara glasses (SSL2, FPL53, BPM4, PBM2Y, BSL21); if Zemax's OHARA catalogue lacks one, that design stops with "Zemax has no data for" and the others run. Not checked without Zemax.

## 2026-12-08: Zemax runs of the three patent objectives (2p_tissue_phantom #3)
**Decision:** (1) Zemax output for objective_{olympus_xlumplfln20xw,nikon_cfi75_lwd16xw,olympus_lumplfln40xw}
committed; the export was read as meant (stop, aperture, afocal, EFL to 1e-9). (2) The comparison's
surface table gives each face its own semi-aperture (it gave every face half the part's clear
diameter). (3) Where Zemax stops rays, the divergence of the leaving light is compared on Zemax's own
rays that get through, at the same pupil points as RayCrafter's (as for the focal RMS spot,
evaluation #72): Zemax's operand counts the stopped rays (40x at 0.165 mm: 1077 against 68.3 µrad).
**Why:** the first comparison failed about ten rows per design. Still failing, not tuned away: ray
by ray at the image and the rim rays (RayCrafter's pupil sign is the wrong way round when the
entrance pupil is behind an object point: RayCrafter's ray i is Zemax's (-px, -py); RayCrafter issue
to follow), the front-face footprint (Zemax leaves out rays its aperture cuts, RayCrafter keeps them),
the 20x semi-diameters of surfaces 2 and 3 (Zemax's API gave no finite value), and the settings row
(three RMSField aborts, because some stop-filling rays cannot be traced in Zemax).

## 2026-12-12: "Open in RayCrafter" buttons on the design pages (raycrafter #292)
**Decision:** one shared script, `open_in_raycrafter.js`, loaded on every page beside `lightbox.js`. It keeps the
`#raycrafter=<port>:<token>` fragment RayCrafter's Help menu adds (in `sessionStorage`, then removed from the address) and
fills the hidden `.open-in-raycrafter[data-repo-path]` block that `downloads.py` already writes. The button opens
`http://127.0.0.1:<port>/open?token=...&file=<repo path>` in a new tab; without the link it says how to get it. The
download buttons are unchanged.
**Why:** no custom URL scheme (a pip install cannot register one), and the token in a fragment is never sent to a server.
**Published numbers:** the script tag was added to the 71 committed pages by a one-off script (one line each, nothing else
changed), not by regenerating them: regenerating would re-run RayCrafter, which is pinned for formats only. `write_page`
writes the same tag, so a later rebuild gives the same pages.

## 2026-12-13: Two dry reference objectives for the 14 Dec Zemax session (2p_tissue_phantom #2)
**Decision:** (1) New design `objective_olympus_uplsapo10x` (Olympus 10x/0.4 of US 7,158,310 embodiment 4, RayCrafter's Other part `OLYMPUS-UPLSAPO10X-US7158310-EMB4`, product match inferred): the part as it comes, its 0.17 mm cover glass (n_d 1.521, V_d 56.02) as a 25 mm window 3.8 mm in front of the first vertex, the object in **air** a micrometre before the window, heights 0, 0.6625, 1.325 mm (field number 26.5 / 10 / 2), NA 0.4, **520 nm** (as the water objectives), stop = the part's back aperture O14.4, Float By Stop Size, Afocal Image Space; standard `as_exported` set plus footprints at the cover glass, the first lens face and the rear lens face. Group `finite_objects`. (2) The pin moves from 3a16529 to dev 192aa4f, the first commit with the part. (3) The Pacific Optica Cousa is the other dry reference (a black box, no prescription: none was looked for). It is already in RayCrafter as the Whitebox part "Pacific Optica Cousa" (a fitted surrogate, the "measured" tier), and `designs/blackbox/Cousa` and `cousa_with_paraxial_scan_engine` already have Zemax output. Its `own_fields` set already holds every file of the standard `as_exported` set (spot, ray and OPD fans, wavefront maps, MTF, Huygens PSF, RMS spot, RMS wavefront, Strehl, field curvature and distortion, footprints, Seidel, glass indices) and more (two further wavelengths); only `saved_by_zemax.zmx` is absent, on purpose (it would hold the vendor's surfaces). So nothing is added to Zemax's request for it, and its existing reference output is untouched.
**Why:** (1) The cover glass is part of the design (its working distance is measured from the glass); without it the design is uncorrected. A micrometre gap puts the object strictly in front of the first element, as RayCrafter's collection needs. (3) Changing the Cousa's settings would make `--pending` set its run aside and need a full re-run for no missing analysis. Exporting the window makes RayCrafter print a harmless "divide by zero" (the focal length of a flat plate, infinite); the export is complete.
**Risk:** the glass names K-GFK70 and N-KZFS2 (and the Ohara S-) may be missing from the Zemax PC's catalogues; if so the run stops at once with "Zemax has no data for". Unconfirmed: the patent's licence (2p_tissue_phantom #82).

## 2026-12-13: Zemax run of the dry patent objective UPLSAPO10X (2p_tissue_phantom #2, #3, #4)
**Decision:** Zemax output of `objective_olympus_uplsapo10x` (run 2026-12-13, 64 files, no step failed, no warnings) committed as written; `compare_zemax` and the pages run on the pin as it was (dev 192aa4f, the commit the `.zmx` was exported with). Result: 16 match, 1 partial, 7 fail, as for the water objectives.
**Why:** the fails are the ones already known for the 20x and 40x, not new: rays ray by ray (14.4 mm, the pupil diameter) and rays stopped (the entrance pupil is behind the object point, so RayCrafter's pupil is mirrored, raycrafter #325; the divergence row, which pairs the mirrored points, agrees to 4 figures); the front-lens footprint (RayCrafter's +y limit 3.163 mm against Zemax's 2.906 mm; the x limits agree: Zemax leaves out rays its aperture cuts); the Strehl partial is raycrafter #236. Not tuned away. The pin was not moved to the newer dev (0869690, GUI and catalogue-tag changes): a move re-runs every design and may change the export, which would supersede this run.

## 2026-12-13: Causes of the dry objective's failing rows; the four ledes
**Decision:** the ray-by-ray, rays-stopped and rear rim-ray rows name raycrafter #325 when the data has the signature (ray positions differ by over 1 mm, while the divergence of the rays that get through agrees to 1e-5: `raycrafter_rows.mirrored_pupil`). The footprint-limit rows say the extremes are taken over different rays where RayCrafter's largest radius is beyond the surface's aperture and Zemax's is within it.
**Why:** checked on the dry objective's surface 3 (semi-aperture 3.1 mm): Zemax's own rim rays at the 1.325 mm field reach 3.1634 mm, RayCrafter's maximum, exactly; 15 of the 121 lie beyond 3.1 mm (3.113 to 3.163 mm) and Zemax flags all 15 vignetted; the other 106 reach 3.098 mm. So the aperture explains RayCrafter's 3.163 against a rim-ray 3.098, not Zemax's printed 2.906 mm: that comes from its footprint's own ray pattern, a second difference in which rays are taken.

## 2026-12-13: Cousa's reference set to 5 degrees is a second design, `Cousa_wide_field`
**Decision:** a new folder `designs/blackbox/Cousa_wide_field/` (only `zemax_analyses.json` and `.md`, no `design.json`, so no page and no scoreboard row) asks Zemax for the Cousa's own-fields set at 0, 3, 4, 5 and -5 deg, with `Cousa`'s settings otherwise and its `vendor/` files (`../Cousa/vendor/`). 3 deg is an overlap check (`blackbox/reference_overlap.py`, limit 1e-6 of the largest value: same Zemax, same file, so equal). The existing Cousa output and the surrogate are untouched; no new probe, as the surrogate was sampled to 7 deg.
**Why:** 2p_tissue_phantom #7 found the pupil mapping failing at 5 deg (1.7 %) with the surrogate checked against Zemax only to 3 deg, so a failure of the surrogate could not be told from a real one. Rejected: adding the fields to `Cousa`'s settings (`--pending` would move its run to `superseded/` and re-run all, losing a same-file comparison), and a dated run subfolder (nothing reads one; the repo has no precedent). 3 deg is the vendor's nominal scan (+-3 nominal, +-5 usable on its page), so 4 and 5 deg are past the nominal range and inside the usable one; the vendor's file itself has fields only to 3 deg.

## 2026-12-13: Light-guide throughput by a direct trace of a ray set (raycrafter #330)
**Decision:** four designs (`light_guide_*`, group "Light guide throughput") whose Zemax step is `light_guide_rays`: every ray of a committed set (`light_guide_rays.npz`, 2**18 rays from a scrambled Sobol sequence, position uniform by area on the core, direction sines uniform in the disc of radius NA, made by `light_guide_rays.py` from the definition of the source) is traced by the batch ray trace `CreateDirectUnpol` from the fibre face to the image surface, the calls copied from 2p_tissue_phantom's `z2_sequential_trace.py`, which ran on the Zemax PC. The throughput is the share with no error, no vignetting and x^2 + y^2 <= (D/2)^2 at the image (binomial error); RayCrafter's is `collected_of_all * geometric`; the same set is also traced through RayCrafter's own optic (the functions of its Light delivered, some private) to count the rays whose fate differs. No field analyses are run for these designs. Verdicts: throughput match within 0.5 points, partial within 2; same rays match within 0.1 %, partial within 1 %; the loss table has none.
**Why:** Zemax has no number for a fibre's throughput, and its own pupil sampling is even in tan(theta) where a fibre's radiance is even in sin(theta): the cone's edge is weighed by cos^4(theta), 15 % at NA 0.39 (RayCrafter's comment on #330), so Zemax's sampling would test something other than the source. 0.5 points is beyond the sampling errors of both programs (0.1 to 0.3 points); 2 points is a difference in throughput a user would act on. 0.1 % of rays is rays grazing an aperture or the detector's edge falling either side through rounding; 1 % is the limit already used for rays stopped by an aperture. The ray set is committed (float32, 4 MB) so both programs trace the same rays, its SHA-256 is in `zemax_analyses.json`, and Zemax refuses a different file. Rejected: Zemax's Object Space NA with field points (the sampling above), and a detector surface in the exported file (RayCrafter's export leaves the detector out).
**Not yet run in Zemax:** the designs have no verdict until a person has run `make_zemax_reference.py` on them.

## 2026-12-13: `own_fields.fields_y` is a check; `set_fields` sets the fields
**Decision:** `make_zemax_reference.py` gives the loaded file the fields of `own_fields.fields_y` only where `own_fields.set_fields` is true (`set_own_fields`, on every load, so every system of the design has them; same count of fields, same field type, no vignetting factors, values read back). `Cousa_wide_field` sets it.
**Why:** Cousa_wide_field's first run (2026-12-13, not committed) was at the vendor file's 0, 1.732, 2.449, 3 and -3 deg: `fields_y` was only compared with the file's fields, and the mismatch was a warning, not a failure. Rejected: setting the fields wherever `fields_y` differs, as every other design uses `fields_y` as a check that the file is the one expected.

## 2026-12-14: A chessboard imaged by both programs, three ways in Zemax (evaluation #176)
**Decision:** an opt-in `image_simulation` step (added like `pop`, with `--only`, not making a run pending) images RayCrafter's 8 x 8 chessboard by Geometric Image Analysis (an `.IMA` board) and by Image Simulation (a `.BMP`), geometric and with diffraction, at the primary wavelength and RayCrafter's default width (corners at the farthest field). It is shown beside `Bench.image_simulation`, unscored. Asked for on the 40 designs with a grid distortion run whose output is not afocal; those where RayCrafter refuses (a fold mirror that cuts the light) show the refusal beside Zemax's images.
**Why:** Rob asked for both a geometric and a diffraction image. Zemax's Geometric Bitmap Image Analysis has no ZOS-API settings (ZOSPy 2.2), so Geometric Image Analysis, which also traces rays from the picture, stands in for it. The grid distortion figure (same issue) needed no new run: Zemax's listing was already there. Figures only for now (Rob, 2026-12-14).

## 2026-12-15: README for people; layout and commands in DEVELOPING.md
**Decision:** `README.md` says what the repository is for, what is tested, what a verdict means and
how to build the pages, as RayCrafter's README does. The layout, the commands of every analysis and
running against a local RayCrafter moved to `DEVELOPING.md`, still the only description of the
layout. Verdict details already on the landing page or in `tolerances.py`, and contributing rules
already in `CLAUDE.md`, were dropped from the README. Rob asked for it.
**Why:** the README had grown into agent reference that a person arriving at the repo cannot use.
**Supersedes:** in part, 2026-12-02 "No dev branch; ..." ("the layout is described in README alone").

## 2026-12-15: A curved mirror is a surface of the prescription (raycrafter #373, #380)
**Decision:** a `fold_mirror` with `radius_mm` is compared as a surface: radius as the light meets it
(`-radius_mm`, Zemax's sign before the mirror's own flip), conic, gap, semi-diameter (round only)
and glass `MIRROR`, and is also counted among the mirrors. Flat folds stay out of the prescription
and are compared as before. A bench whose only surface is a curved mirror is compared too.
**Why:** treated as a flat fold, its radius and conic were never compared and its gap went to the
surface in front (none on a mirror-only bench, which raised). Its outline (any shape) is compared
with the mirrors; Zemax's semi-diameter of a rectangle or ellipse is no measure of it.

## 2026-12-15: Thorlabs off-axis parabola files are committed as downloaded
**Decision:** `designs/from_zemax/thorlabs_oap_MPD129-G01` and `..._MPD269-G01` hold Thorlabs' own
Zemax files, unchanged, as evidence for lens_vault's off-axis parabolic mirrors (lens_vault
`log.md`, 2026-12-15). Rob chose to commit them (the entries of 2026-12-05 "Black-box lenses are a
third kind of design" and 2026-12-06 "Review of the Cousa scan-engine benches" say vendor files are
not ours to publish; this is an exception for these two, small, freely downloadable files).
**Why:** alternatives were our own files from the published table (rejected by Rob: the vendor's
encoding, `SCBD` and `OBDC` are the thing under test) and a git-ignored `vendor/` folder (black
boxes only; CI could not run them). If Thorlabs objects, delete the two files and the designs.

## 2026-12-16: Fields a file lacks are added for Zemax and Optiland; a refusal is shown before a Zemax run (#196)
**Decision:** (1) `own_fields.add_missing_fields` (with `set_fields`) lets `set_own_fields` add the
fields a file lacks (`AddField`, weight 1, as `make_field_sweep` does); without it the count must
still match. `--list` says which fields Zemax is given. Optiland is given the same fields
(`optiland_fields.py`, in `analyze_zmx` and `compare_optiland`). The Thorlabs OAPs use it: their
files have one field, 0 deg, and 1 deg is the real test. (2) `compare_raycrafter` records RayCrafter's
refusal of a file compared as authored (`import_refused`) with or without a Zemax run; the page shows
it as a Fail row, first, and the landing page counts it.
**Why:** the review of PR #197: `fields_y` alone was only a check, so 1 deg would never have been
traced. Rejected: adding fields wherever the counts differ (Cousa_wide_field's count check is a
guard), and a hand-written `not_working` entry for the refusal (not counted on the landing page).

## 2026-12-16: Pin moved to RayCrafter dev 0324c7a; the curved mirrors' stopped rays now match (raycrafter #390)
**Decision:** pin moved from dev 7d3bef7 to 0324c7a (#390 curved-mirror rims inclusive to 1e-9 mm, #374
obstructions, #375 scanners part way along the path, #387 their ZMX export). Every RayCrafter analysis
and page re-run; `export_zmx --check` finds every `.zmx` current, so no Zemax output is superseded.
RayCrafter column 1255/67/20 to 1266/66/18. Only the two curved mirrors moved: "Rays stopped" Fail to
Match on both (the same 37 rays at the rim off axis), the sphere's stopped-rays RMS spot Partial to
Match, and the rays now pair (ray by ray and the clear-field spot rows are new, all Match). The sphere's
on-axis RMS spot is 0.0627825 mm in both. Still not matching: the off-axis RMS wavefront against
Zemax's Wavefront Map (sphere Fail, 1.733 against 1.708 waves; parabola Partial) and the MTF (Partial).
**Why:** the beam is as wide as the mirror (200 mm), so its edge rays meet the rim exactly; RayCrafter
used to stop them (10 of 469 on axis) and Zemax does not. #390 makes rims inclusive to 1e-9 mm.

## 2026-12-16: Pin moved to RayCrafter dev 86b74d3; the Thorlabs OAP files are imported, given Zemax's fields
**Decision:** pin moved from dev 0324c7a to 86b74d3 (#386 eyepieces, #377 instruments, #388 scanner fixes,
#369 Newtonian, #366 scanner relay, #365 cylinders, #376 off-axis parabolas). Every RayCrafter analysis and
page re-run; `export_zmx --check` finds every `.zmx` current (the four designs awaiting Zemax included).
RayCrafter column 1266/66/18 to 1284/66/24; only the two Thorlabs OAPs moved: their import-refusal Fail row
is gone, rays and spots match to 1e-11 mm, and the focal length (Zemax's parent focal length) and, at 1 deg,
Strehl (RayCrafter declines: aberrations too large) fail, and so does the on-axis MTF, 0.0104 / 0.0056 from Zemax's on a
perfect mirror (raycrafter #409, cause not found). Where `own_fields.set_fields` gives Zemax
fields the file lacks, RayCrafter imports a copy of the file with those fields (`compare_raycrafter.import_system`).
**Why:** a beam added on the bench pivots at the source plane, not where the import puts Zemax's pupil: it
put the 1 deg chief ray 7.4 um from Zemax's; through the import it lands within 1e-11 mm.

## 2026-12-16: Scan positions with an afocal image space are compared; cylinder declines are "not compared"
**Decision:** (1) `scan_configurations` compares each configuration of a file with Afocal Image Space ticked
(the rays carried on from Zemax's exit pupil, the divergence instead of the RMS spot), which
`scanner_relay_4f_ideal` needs; before, it was a Fail row. (2) Distortion, field curvature and the RMS
wavefront against field that RayCrafter declines (cylindrical lenses: "Not yet for cylindrical lenses")
are rows with no verdict and its reason, instead of a crash or no row; only for its "not yet" reasons
(`spot_convergence.NOT_YET_REFUSALS`): any other reason keeps its old result. (3) The scan positions'
divergence row has a floor of 0.1 urad (`tolerances.DIVERGENCE`): an ideal relay's divergences are
1e-10 urad, where a percentage is only rounding.
**Why:** both are limits of the comparison, not of RayCrafter's export; a false Fail would hide the rows
that do test the design. Not added: a Zemax step for the chief ray on scanner 2's face per configuration,
as RayCrafter's `footprint_diagram` refuses a fold mirror's face and the back aperture is its image.

## 2026-12-16: The order of a coordinate break's tilts is settled by a Zemax probe, not by the documentation (#202)
**Decision:** a hand-written file (`designs/from_zemax/coordbrk_tilt_order`: one break tilted 30, 40, 50 degrees about
x, y, z, order 0, a dummy surface and an image) is run in Zemax with no new script step: `make_zemax_reference.py`
already writes each surface's global orientation matrix, vertex and the chief ray there. `coordbrk_tilt_order.py` holds
the four predictions (Rx.Ry.Rz and Rz.Ry.Rx, right- and left-handed) and decides. A collimating OAP with a two-axis
break (`oap_collimating_90deg`, from RayCrafter) checks the case that matters: its light must leave along +x.
**Why:** Optiland 0.6.3 reads Rz.Ry.Rx, Zemax's documentation says Rx.Ry.Rz, and RayCrafter's export assumes the
latter; the upstream report (#202) and RayCrafter's export both rest on a reading of the documentation, and every
file Zemax has checked tilts one axis per break. The probe has no `design.json` (no page, as for `Cousa_wide_field`):
it is a check of the file format, not a lens; it sits in `from_zemax/` because Zemax reads it as authored.

## 2026-12-16: Pin moved to RayCrafter dev be073ab; Seidel compared from the existing seidel.txt; a spider step
**Decision:** (1) Pin 86b74d3 -> be073ab: no verdict changed and no export changed (every `.zmx` current). (2) Seidel
(raycrafter #381): no new Zemax step; designs with `"compare_seidel"` in `design.json` compare `Bench.seidel` with
the `as_exported/seidel.txt` every run writes, read from its waves table (about 1e-9 mm), signs mapped as the
identity, `tolerances.SEIDEL`. (3) Spiders (raycrafter #393, #418): an opt-in `spider` step, added like POP and not
yet run, counts the on-axis light through over a turned 600-ray grid and traces single rays either side of a vane.
**Why:** the waves table already gives S to 1000 times the precision asked; a grid count of the light through is
good to 2e-5, where a hexapolar ray count cannot tell 0.1 %.

## 2026-12-16: Zemax's run of 11 designs: what the comparison reads anew, and the direction behind a mirror
**Decision:** (1) After an odd number of mirrors, the direction cosines of Zemax's batch ray trace are the negative of
the light's direction in the surface's axes (shown by its own positions on five folded designs), so
`coordbrk_tilt_order.exit_direction` negates them there. (2) The prescription reads what `system.json` lacks from
`saved_by_zemax.zmx` (`saved_shapes.py`: a toroid's radius of rotation, `SQAP`, `OBSC`), and an exported off-axis
parabola's path distances from Zemax's global vertices (P is its second break's origin). (3) An analysis added to
`sampling.skip` does not make a run pending (the cylinders' FFT MTF and Wavefront Map). (4) The per-field divergence
row takes the 0.1 urad floor of the scan positions' row, only where the percentage alone would not match.
**Why:** each Fail they removed was the comparison's, not RayCrafter's or Zemax's; ray-by-ray rows matched to 1e-10 mm.
Also (5): an obstruction with a body and vanes is two surfaces in the file (`OBSC`, then `SPID` at no distance) and one
element of the project; `folds.is_spider_of_body` joins them, and a bar's vanes alone have a body of size 0.
Also (6): a ray fan whose every ray both programs stop (it lies along a vane) is left out of the fan row, named in its
note, instead of making the row's difference NaN and a Fail.

## 2026-12-18: Upstream filing workflow in its own file; rebase before each PR
**Decision:** The filing workflow for Optiland and other outside projects moved from `CLAUDE.md` to
`upstream/FILING.md`, which `CLAUDE.md` points to. It gains a step: fetch and rebase the PR branch onto
the latest default branch, re-test and force-push just before handing over the PR form. Draft files
hold only text to paste.
**Why:** only agents filing upstream need the workflow, so it no longer fills every session's context.
A PR was once handed over on a stale base (#1358 needed a rebase), and a "do not paste" note in a
draft could one day go public.

## 2026-12-18: Pin d9d17c3; refractor objectives, and Zemax steps for each line's focus and its optimiser
**Decision:** (1) Pin a39839b -> d9d17c3 (raycrafter #420, the refractor). (2) Five `refractor_*` designs,
objectives RayCrafter designs itself, at d, F and C (d is Zemax's wavelength 1). (3) Two opt-in Zemax steps,
added like POP and not yet run: `chromatic` (each wavelength's first-order numbers, `AXCL` for every pair, the
Chromatic Focal Shift) and `optimise` (Zemax's DLS optimiser from the exported file: radii and image distance
varied, the wizard's merit at the d line only, EFFL held, C and F at one focus).
**Why:** Rob chose five designs (the defaults, a poor fast large achromat, the steepest triplet) over every type at
f/4, f/7 and f/10: aperture only scales a design and the shape changes smoothly with focal ratio. The optimiser's
merit is at d only because RayCrafter's is, and an achromat cannot bring C and F to the d focus: a merit over all
three lines would mostly move the image.

## 2026-12-19: Stopped-ray RMS wavefront is scored at Zemax's own map nodes
**Decision (Rob):** where rays are stopped (designs made in RayCrafter), both RMS are taken over the nodes of Zemax's Wavefront Map that both programs light, RayCrafter traced at them; tolerance unchanged, converged RMS kept in the note. Where the nodes are not found (difference over max(0.001 waves, 0.1 %), or over 1 % of lit nodes in one program only), the old whole-map against converged comparison stays.
**Why:** one 64 x 64 map places the edge of the light only to a node (sct_14in_f10 at 0.25 deg: sd 0.0018 waves over placements; Zemax 0.005 below the converged 0.5277). The guard is the agent's: without it, designs whose pupil mapping one x spacing does not describe would score a misregistration.

## 2026-12-20: The site is published from a gh-pages branch; figures and pages are not committed
**Decision (Rob):** the generated figures and pages are git-ignored on `main`. `publish_pages.py` builds the pages, gathers every file they link to, refuses if one is missing, and pushes them to `gh-pages` as one commit with no parent, replaced at each publish; GitHub Pages serves `gh-pages`.
**Why:** each figure redrawn stayed in the history: 140 MiB of the 954 MiB `.git` was old figures, growing with every new design and Zemax run. Building the site in CI was the alternative: it would re-run every analysis on each push (20-30 min), and publish numbers from a machine other than the one checked. The Zemax output and the authors' figures stay committed: only Zemax can make them again.

## 2026-12-22: Upstream issues stay open until RayCrafter no longer needs a workaround
**Decision (Rob):** a new label, `released`, marks an `Upstream` issue whose whole fix is in an Optiland release. The issue is closed only once RayCrafter and evaluation are on that release, the local patch is gone, evaluation is re-tested and the site is published. Those closed earlier, when the fix was merged, are reopened.
**Why:** closing at the merge left the work on our side (removing patches, re-testing) only in the checklist of #25. An open issue now means there is still something to do.

## 2026-12-22: RayCrafter's Zernike terms are scored against Zemax's Zernike Standard, on the RMS wavefront's rule
**Decision (Rob):** `Bench.zernike` (raycrafter #504, Z1 to Z21, Noll order, RMS-normalised, Zemax's sign) is compared with every field's `zernike_standard.txt`, which every Zemax run already writes. Terms Z2 to Z21 are scored; piston is listed, not scored. A field RayCrafter refuses (a pupil that is not a whole disc, a cylinder) is a not-compared row. New tolerance `ZERNIKE`: match within 0.001 waves; fail beyond 0.01 waves or 1 % of the largest of Zemax's terms Z2 to Z21 at that field, whichever is larger. The tilted-plate Zernike row uses it too (Zemax's largest of Z4 to Z6); no verdict there moved. Optiland's Zernike rows still use `WAVES`.
**Why:** the terms make up the RMS wavefront, so they take its rule (evaluation #74): 0.01 waves is S for every wavefront quantity, and wavefronts of tens of waves are sensitive to sampling (ideal_lens_behind_aberrated_singlet: 0.14 waves on a 30-wave term, 0.46 %). A share of each term would be meaningless for the small ones, so the share is of the field's largest. Piston: against a plane wave (a collimated output) the two programs put its zero in different places (12 waves apart on keplerian_telescope_no_eye, where every other term agrees). The plan's max(0.005 waves, 2 %) was dropped: 0.005 would be stricter than the RMS wavefront the terms add up to.

## 2026-12-22: Optiland 0.7.0: exports whose text changed are run in Zemax again
**Decision (Rob):** on moving to Optiland 0.7.0 (and RayCrafter c6495907) the 72 `from_raycrafter` exports whose `.zmx` text changed were written again and their Zemax output moved to `superseded/`, for a new Zemax run; `export_zmx.same_export` was not widened to accept the change. Until that run those designs have no verdict. Tests that read real Zemax files of such a design read its latest superseded run (`tests/test_unit/latest_zemax_output.py`).
**Why:** 0.7.0's writer puts each catalogue glass's n_d and V_d on its `GLAS` line (and writes numbers in full, and `GLAS` before `PARM`). Zemax takes a catalogue glass from the catalogue, so the optics should not change, but only a Zemax run shows it; calling the files equivalent by rule would leave the verdicts resting on files Zemax never traced. Rob: "All the runs again. It's the proper way."

## 2026-12-22: RayCrafter 92b19748: exports that differ only in comments are run in Zemax again too
**Decision (Rob):** 58 `from_raycrafter` exports changed with this pin and wait for a new Zemax run, their Zemax output in `superseded/`. In 57 only comments (`COMM`) differ: RayCrafter now writes the lens's part number there (raycrafter #497, #508). `export_zmx.same_export` still counts a comment as a difference. In `seidel_ideal_into_water` the optics changed too: air in front of the lens, not water (raycrafter #521).
**Why:** a comment cannot change Zemax's trace, but Rob chose the strict rule: a verdict rests only on the very file Zemax traced.

## 2026-12-22: The divergence of a scanned beam is compared as the angle to its own direction
**Decision (Rob):** for scan positions with an afocal image space, Zemax's afocal RMS spot radius is divided by its stretch on a flat surface before it is compared with `Bench.collimation` (raycrafter #500). The stretch is worked out from Zemax's own rays (`scan_configurations.afocal_spot_stretch`); the figure as Zemax gives it is kept in the comparison (`zemax_afocal_spot_urad`).
**Why:** Zemax measures a beam leaving at an angle across a surface square to the axis, 1/cos larger in the tilt's plane (1.5 % at 10 degrees both ways); RayCrafter gives the angle itself. The two parabolic scan engines go from 1.5 % (Partial) to 0.05 % (Match).

## 2026-12-23: Ideal-lens designs keep their small wavefront differences
**Decision (Rob):** RayCrafter does not copy the phase Zemax adds at an ideal (Paraxial) lens. The Zernike, RMS wavefront, Strehl and per-ray rows of `fold_SMOD45`, `Galilean_telescope`, `keplerian_telescope` and `ideal_lens_behind_aberrated_singlet` stay Partial or Fail, and the pages say why. No tolerance was changed.
**Why:** Zemax's rule is now known and reproduces its per-ray phase to 0.0002 waves, but its phase agrees less well with the directions of the rays than RayCrafter's on three of the four designs (raycrafter #510, #511).

## 2026-12-23: Optiland 0.7.1: the Optiland columns of two patent lenses stay at 0.7.0
**Decision (agent, for Rob to confirm):** Optiland 0.7.1 refuses `US02158507-1` and `US08964096-2`, as it lacks K50, BASF2 and LASFN8 and no longer models them from OpticStudio's placeholder numbers (our optiland#1429). Their stored 0.7.0 results are kept, and the pages say so. Everything else was run again on 0.7.1.
**Why:** the refusal is right, but the pages are built round Optiland's numbers, and 0.7.0's show why the change was needed. Leaving the Optiland column out would need pages without it.

## 2026-12-23: A file a tool refuses to load is one Fail
**Decision (Rob):** where Optiland refuses a design's file, its column is one Fail row with the message, as RayCrafter's already was, and nothing else is scored. `US02158507-1` and `US08964096-2` go from 28 Fails and 1 Match to 2 Fails; Optiland's total on the designs made in Zemax goes from 136/19/88 to 135/19/62. RayCrafter's column is unchanged (evaluation #225).
**Why:** the pages scored 0.7.0's numbers for files 0.7.1 will not read, so two refusals were counted as 28 failures, which reads as optical error. The 0.7.0 numbers stay in git history (78a084c1).
**Supersedes:** 2026-12-23, "Optiland 0.7.1: the Optiland columns of two patent lenses stay at 0.7.0".

## 2026-12-23: Optiland's OPD and Zernike rows take the tolerances of RayCrafter's
**Decision (Rob):** the per-ray OPD rows of both tools use `OPD_PER_RAY` and their Zernike rows `ZERNIKE`: a fail is beyond the fixed limit or 1 % of Zemax's own value at the field, whichever is larger. `WAVES` is gone; the surrogates keep their limits of evaluation #33. Three Zernike rows go from Fail to Partial (US005899585_Example01P and the two Thorlabs parabolas); Optiland's total goes from 135/19/62 to 135/22/59 (evaluation #225).
**Why:** each limit was relaxed when a RayCrafter row failed on a wavefront of tens of waves (2026-12-03, 2026-12-22), and Optiland's rows were left behind with no reason recorded. Two differences remain, both stricter on Optiland: its OPD row is the worst ray, RayCrafter's an RMS over rays (by RMS, US005899585_Example01P's OPD row would be Partial, 0.025 against 0.036 waves; the parabolas' would still fail), and its Zernike row counts piston (no verdict depends on it).

## 2026-12-23: A quantity a tool defines differently is shown, not scored
**Decision (Rob, evaluation #225):** a "different definition" status, left out of match, partial and fail (`pages/definitions.py`), for both tools. Optiland: `RmsSpotSizeVsField`, `RmsWavefrontErrorVsField` and the `FFTPSF` Strehl ratio as they come, whether they match or not, where the like-for-like row is scored and does not fail (if it fails, the definition is not the whole difference, and both count; found in review, 7 rows). RayCrafter: the focal length of an off-axis parabola, where Zemax's own chief ray gives RayCrafter's number (50.8 mm) and not the parent's 25.4 mm that Zemax reports.
**Why:** those rows scored the same rays twice, and no reason for scoring them was recorded. The RMS spot's difference was shown to be all definition and sampling (`optiland_issues_found.md`, "Meanings that differ").
**Still scored:** `FieldCurvature` (it means what Zemax's does), the afocal sign (a bug, issue 29), and the focal length of `oap_collimating_90deg` (one field on the axis, so Zemax's rays cannot show it).
**Effect:** designs made in Zemax: Optiland 135/22/59 to 132/16/48, RayCrafter 183/16/12 to 183/16/10. Made in RayCrafter: 20 to 17 Fails. Surrogates: 73/6/30 to 70/5/19.

## 2026-12-23: The progress charts score every past result with today's rules
**Decision (Rob):** the charts are SVG drawn in the page from `progress/history.json` (text, 60 kB), not PNGs. `evaluation_tools/progress.py` scores the results of every commit of `main` with the rules in use now. After a rule changes, run it with `--rescore` (30 s); building the pages warns if that was not done, and adds newer commits by itself.
**Why:** the old graphs read the verdicts off past pages, so a changed tolerance looked like progress, and they stopped on 5 December, soon after which the pages left `main`. Zemax's own numbers that old files lack are taken from today's; a result that still cannot be scored is left out, never guessed. A file Optiland refuses today is one Fail at every date (Rob): the numbers 0.7.0 gave came from placeholder glass data.

## 2026-12-23: Site clarity fixes (evaluation #225, WP1): drift guard off the landing page, figure axes at least S
**Decision:** the drift guard stays a command (`uv run python -m evaluation_tools.drift`, also the last line of `scoreboard`), not a paragraph on the public landing page. On Optiland's against-field figures, a field-curvature or distortion panel whose curves all lie within the quantity's scale S spans ±S about them (`compare_optiland.at_least_scale`), and the RMS spot panel leaves room above the largest spot. An MTF row that fails because RayCrafter gives no MTF at a field says so in its difference cell and note ("0.0117 at 0 deg; none at 1 deg"); the verdict rule (a field with no number fails the row) is unchanged. A design.json `zemax_version` of `unknown` hides the file's version where our own run's is shown.
**Why:** a maintainer's note read as a result; an axis fitted to two curves 2e-5 mm apart made a match look like a gap; the OAP pages called a 0.0117 difference (under S = 0.03) a Fail without saying the Fail was the missing field; "Zemax OpticStudio (not yet run) (file)" read as if Zemax had not been run.

## 2026-12-23: One visible name per problem (#225)
**Decision:** Every problem has one short name (`name` in `upstream/upstream_status.json`), shown as
"name (tag)": the tag is the upstream issue (optiland#N), else the evaluation issue tracking it.
Sources keep writing "issue N", "problem N" or "evaluation #N"; `problem_names.name_references`
rewrites them when `pages/output.write_page` writes a page, and the name links to the problem's row
on the upstream page. Causes that are not Optiland problems are named in `failures/causes.json`.
**Why:** one problem showed under four names on the site. Rewriting at the single write point keeps
the sources short and makes a forgotten page impossible; a test fails if a number is shown bare.

## 2026-12-23: Structured causes: `not_working[].rows` (#225, #104)
**Decision:** a `not_working` entry may name the rows it explains, `rows: {tool: [row titles]}`,
with its cause as `issue` (an Optiland problem), `ref` (a RayCrafter or evaluation issue, e.g. the
open one investigating it, evaluation #141) or `name` + `kind`. Kinds: optics, file, definition,
zemax, under investigation. `failure_causes.cause_record` reads these before the note rules; a
surrogate reads Optiland's. A test fails on a Fail row with no recorded cause, except those in
`tests/test_unit/fail_cause_exceptions.json`, each with its reason; that list may only shrink.
**Why:** causes were guessed from note text, so 28 Optiland rows and 66 RayCrafter rows had none and
WP3 could not count Fails by cause. Never invent a cause: unknown ones name the investigating issue.

## 2026-12-23: Count problems, not rows; what "reported upstream" means (#225)
**Decision:** the landing page leads with "Why Optiland and RayCrafter differ" (designs made in Zemax): per tool, one row per problem with a Fail, "1 problem → N Fails", and "If the N problems reported upstream were fixed, X of Y Fails would remain". Reported upstream = an Optiland problem whose status in upstream_status.json is filed, accepted or merged; for RayCrafter, a raycrafter issue whose kind is optics, file or under investigation (a definition or Zemax's shortcut is not a bug to fix). Tiles and section pages lead with problems; each design line names its main cause. A design's "Not working" box has one item per problem (the "What we know about them" box is merged into it). The OAP items quote Zemax's own RMS wavefront and spot at 1 degree from its files (`zemax_field`).
**Why:** one wavefront bug fails 7 Optiland rows per design, so row counts made Optiland look far worse than its few problems (Rob: it must be clear that ONE problem spawns several Fails). Partial-only problems are listed on Failures by cause, not in the panel, to keep it short.

## 2026-12-23: A field too aberrated for diffraction is not comparable, not a Fail (#225, raycrafter #551)
**Decision (Rob):** where RayCrafter declines a Strehl ratio, PSF or MTF because the wavefront is too steep to sample ("The aberrations … are too large for a diffraction …", `diffraction_rows.is_too_aberrated`), that field is not comparable: left out of the row, which is scored on its other fields and says so ("0.0117 at 0 deg; not comparable at 1 deg"), like Zemax unsure; a row with no other field has no verdict. Any other refusal still fails. The OAPs' RayCrafter Strehl Fail goes and their MTF rows become Partial. Optiland's rows are unchanged (its column must not depend on RayCrafter); a rule keyed on Zemax's own evidence is proposed in the PR, for Rob.
**Why:** at 1 degree on the OAPs Zemax gives 16.1 waves RMS (21.7 on MPD269) and a 145 µm spot; its Huygens window is 32 µm, its Strehl 0.000, and its FFT MTF (MPD129, tangential) goes 1.0, 0.11, 0.00, 0.055 at 0, 2.8, 5.6, 8.3 cycles/mm (aliasing; on MPD269 Zemax itself warns "Sampling too low"). Neither program's diffraction number is a reference there. Revisit when raycrafter #551 (Strehl about 0, a geometric MTF) lands.

## 2026-12-23: "can be improved" no longer shown; the scale column shows S (#225, WP6)
**Decision:** the pages drop the "can be improved" tag, tally box and index counts; the scoreboard still counts it (`rows.is_improvable`). The verdict table's tolerance column is "Scale", showing "S = 0.02 waves"; the match limit is the cell's hover text and the "or 1 % of Zemax's value if larger" rule a footnote under the table (`rows.tolerance_footnote`, marked `*`). No verdict changes.
**Why:** on a Partial or Fail the tag repeated the verdict, and on a Match ("Match · can be improved") readers took it for a flaw; its issue link was already in the row's note. "0.005 / 0.02 waves, or 1 % of Zemax's if larger, to fail" wrapped to four lines of monospace.
**Supersedes:** the "can be improved" tag of 2026-12-06, "Verdict definitions (#160)" (the count itself stays).

## 2026-12-23: Figures in the site's serif; plates shrink to their figure (#225, WP6)
**Decision:** importing `plot_style.py` sets matplotlib's font to style.css's body stack (EB Garamond where installed, else Baskerville, Palatino, Georgia, Times, then DejaVu as the fallback for characters they lack) and 11 pt; every module that draws imports it. A figure's white plate is as wide as its image (style.css), and Zemax's saved views on pages of designs made in RayCrafter are cut to their drawing at build time (`crop_layout.cropped_view`, the corner axis triad ignored). Layout titles say where light comes in and name only the kinds of surface the design has (`draw_layout.layout_key`).
**Why:** figures were in matplotlib's sans beside EB Garamond text, and a height-capped figure sat small in a full-width white box. EB Garamond is not vendored (a font file in the repository for figures alone); a machine without it gets the nearest serif of the same stack the pages use.

## 2026-12-23: Absurd comparisons are retired, at every date; the OAPs at realistic fields (#225, WP3c, raycrafter #551)
**Decision (Rob):** a comparison far from any realistic use is not scored, today or at any past date: it is listed with its reason in `progress/retired.json`, and `evaluation_tools/retired.py` drops it wherever a design's results are read to be scored (pages, `build_summary`, `progress.py`, which builds each past commit the same way). A page says what is retired and why. Retired today: the OAPs' 1 degree field, every comparison (16.1 and 21.7 waves RMS in Zemax, a 145 and 288 um spot); and the Strehl ratio, PSF and MTF of 13 designs made in RayCrafter at fields of 4.6 to 327 waves RMS, kept for their rays because the aberration is their point (singlets, telescopes at 1.5 degree, cylinders, an off-axis OAP pivot test). The OAPs are given 0.006 and 0.012 degree (MPD269: 0.0045 and 0.009), about 0.1 and 0.2 waves RMS from Zemax's own linear field scan, and Zemax's Geometric MTF; 100mm_TL_biconvex_obj_at_infinity is given Zemax's Geometric MTF, so one Zemax run (`--pending`) also checks raycrafter #551's geometric MTF. Until that run, the OAP pages score the axis only.
**Why:** "There is no point having absurd tests that mean nothing. Then we don't need to come up with criteria to deal with them. We replace it with sensible stuff" (Rob). Retiring a comparison is not progress, so it leaves the history too: the Optiland charts are 4 Fails and 2 Partials lower from 2026-12-16, when the OAPs came in, with no step. Optiland on each OAP goes from 8/2/3 to 11/1/1 (its MTF, every-ray OPD and Zernike rows, which failed only at 1 degree); RayCrafter's counts do not change. Fields of 2 to 3 waves (LSM54-850-in-system, plate_tilt_in_water) and the designs made in Zemax at their own authored fields are kept: Zemax is sampled for them, and an authored field is not ours to change.
Two things the retirement showed: asphere_AL7560's on-axis MTF Partial (0.0212) had been given its cause only by the 1 degree field's note ("Zemax says its sampling is too low"); it is now recorded in its design.json as evaluation #86 (Zemax's rays map the pupil unevenly on the axis, residual 0.016 against 0.005, and Zemax's FFT MTF assumes an even mapping), with that issue's name and kind in `failures/causes.json`. And WP3b's guard for an MTF row with no field that has an MTF is kept (one Fail, as for paraxial_excitation_chamber's results of 2 December), or those points would leave the history.
**Supersedes:** "A field too aberrated for diffraction is not comparable, not a Fail (#225, raycrafter #551)" of 2026-12-23 (WP3b): its rule, the "not comparable" diffraction rows and the `zemax_field` numbers in the "Not working" box are removed, since no comparison needs them now.

## 2026-12-23: One side-by-side table per design, matched by an explicit list of row titles (#225, WP7)
**Decision:** each page of a design made in Zemax, and each black-box page (RayCrafter's column first), opens its comparison with one table: a row per quantity, Optiland's and RayCrafter's results, and the cause; rows that do not match first, worst first, the rest collapsed. Each result links to its row in the tool's own table, kept lower on the page and closed. Rows are paired by `pages/side_by_side.QUANTITIES`, a list of exact titles, not by `failure_causes.quantity_of` (too coarse: "Ray trace" holds four quantities) or by fuzzy matching; a test fails on a title of a built page that the list does not place. A quantity one tool does not score shows "—" with the reason as a tooltip. Everywhere else, a drill-down now holds only the matching rows, so no row is shown twice.
**Why:** the two tools' tables had to be read separately and compared by eye, and each showed its failing rows twice ("Not matching", then "All N rows"). Two pairings are judgement calls, noted in the list: Optiland's "Rays stopped by apertures" with RayCrafter's ray-fan "pupil points with a ray in one program only", and Optiland's "OPD of every ray" with RayCrafter's "Wavefront against Zemax's Wavefront Map, node by node" (both the wavefront point by point). The tools still score different sets of quantities; making them the same is WP5, so the gaps are shown, not hidden.

## 2026-12-23: plate_tilt_in_water at 6 degrees; its 20 degree export retired at every date (#225, WP3d)
**Decision (Rob):** the window is turned 6 degrees, not 20, and the image plane is at the best focus, not 1 mm in front: a misaligned window, 0.217 waves RMS and a Strehl ratio of 0.19 in RayCrafter at the pin (492ce4a9), nearly all astigmatism (Z6 -0.213), which the Zernike rows test. The tilt was chosen from RayCrafter, whose RMS wavefront matched Zemax's to 1e-7 waves on the 20 degree file (5 deg 0.15, 7 deg 0.29 waves). The old export, its Zemax run and RayCrafter's comparison are in `superseded/5f368290_4285ed8b/`; `progress/retired.json` retires that export by its SHA-256 (`retired.export_retired`), so no date scores it. The design waits for a Zemax run, as any new export does.
**Why:** at 20 degrees Zemax gave 2.75 waves RMS and a Strehl ratio of 0.001, so its Strehl and MTF rows (two Partials) meant nothing. Retiring only those rows was rejected: until the new run the design has no verdicts today, so its rays and Zernike rows would leave the charts with a step. Their story (raycrafter #542) stays in the design's findings.

## 2026-12-23: A collection optic is scored on collection and footprint size, not wavefront (#225, WP3d)
**Decision (Rob):** twinkle_collection's wavefront, Zernike, OPD and diffraction rows are retired for both tools at every date (`progress/retired.json`, rows by a word of their title: `retired.without_retired_rows`, applied where each tool's rows are made). Only RayCrafter's "Wavefront against Zemax's Wavefront Map" row existed. A design whose `design.json` has `collection` gets instead, from the Zemax run already made (`from_zemax/collection.py`): "Share of the light that gets through" for Optiland (of Zemax's own 1261 rays per field; RayCrafter already had it), "Footprint on the detector, every field" for both (largest distance from the axis and the x and y widths of each tool's rays at Zemax's pupil points, against Zemax's), and RayCrafter's "Footprint on the surfaces that matter" (`Bench.footprint_diagram` against `surfaces.csv`, at fields where Zemax stops no ray; Optiland's "Largest ray radius on every surface" is the same). `wavefront_map` goes back to `skip`; no Zemax step was needed.
**Why:** "we don't measure wavefront. We measure collection and footprint size" (Rob); a collector forms no image, and its wavefront is 300 to 940 waves. Fields where Zemax stops rays are left out of the surface row because its extents there also count stopped rays, at a place its file does not say.

## 2026-12-23: LSM54-850-in-system: not changed; the approved AC254-075 would not make it near diffraction-limited (#225, WP3d)
**Decision:** item 2 of WP3d is left for Rob. The focusing lens is already an achromat, AC508-075-B (2 inch), not a singlet. Its beam is about 28 mm (NA 0.19 at the image), so the 2-3 waves are an f/2.7 achromat's spherical aberration. In RayCrafter at the pin, AC254-075-B in its place cuts about 6 % of every beam (it becomes a stop) and leaves 0.06, 1.3 and 2.1 waves at 0, 10.25 and 14.5 degrees; an ideal f = 75 mm lens gives 0.03, 0.11 and 0.19 waves, keeping the tube lens's rim clipping. No catalogue achromat of 75 mm does it (AC508-150-B: 0.13, 0.37, 0.54 waves).
**Why:** the swap was approved to make Strehl and MTF test something; AC254-075 would not, and would add clipping the design is not about. An ideal lens needs a paraxial surface in `zemax_inserted_surfaces.py`, the Optiland surrogate (`surrogate_system.py` rebuilds only standard surfaces) and the RayCrafter bench: new, untested ZOS-API code, so it waits for Rob's choice.

## 2026-12-23: Rob's Zemax run of 2026-12-23 compared; a field no longer in the run is not explained on the page
**Decision:** the seven designs of aa5304480 were re-run at the pin (492ce4a9). (1) A field retired with every comparison that the current Zemax run no longer has (the OAPs' 1 degree) stays retired at every date for the charts, but its "Not scored here" note leaves the page (`retired.still_in_the_run`): nothing on the page is of it. (2) mtf_far_from_focus_f50's Strehl Partial is recorded as Zemax's (evaluation #243, kind `zemax`), not raycrafter #236 as its note's rule gave: every ray of an ideal lens has the same amplitude, and the exact Strehl of 0.557 waves of defocus, 0.3167, is 0.002 from RayCrafter's and 0.012 from Zemax's Huygens PSF. (3) The MTF far from focus is still scored against Zemax's FFT MTF (Match); its pages say that Zemax's Huygens MTF follows h/R at f/50 (raycrafter #558) and neither axis at f/10. Zemax's Geometric MTF is not compared until the pin has #551 (WP8).
**Why:** (1) the page should describe the comparison it shows; (2) a cause is recorded only where the evidence supports it; (3) changing which Zemax MTF a row is scored against is a verdict rule, for review with #558's fix, not part of a re-run.

## 2026-12-23: LSM54-850-in-system: AC508-150-B as the focusing lens; the AC508-075-B run retired (#225, WP3e)
**Decision (Rob):** the focusing lens is Thorlabs' AC508-150-B (from RayCrafter's catalogue), front where AC508-075-B's was, image 144.92 mm behind it at RayCrafter's best focus on axis by RMS wavefront. RayCrafter at the pin expects 0.131, 0.377 and 0.541 waves RMS at 0, 10.25 and 14.5 deg; the tube lens's rim still stops 19 of 127 rays at 14.5 deg. The changed `inserted_surfaces` make the design pending. The 2026-12-05 run is retired at every date by the hash of its `inserted_surfaces` (`retired.run_retired`, a new kind of entry): both tools' rows leave, and the design waits for Zemax.
**Why:** AC508-075-B is f/2.7 at the 28 mm beam (2-3 waves, Strehl 0.005-0.016), so no diffraction row meant anything; an ideal lens needed new ZOS-API code. A hash of the run's settings, not a date, names the retired system exactly; the vendor's file (`zmx_sha256`) did not change, so the WP3d export key could not be used.
**Supersedes:** 2026-12-23: LSM54-850-in-system: not changed; the approved AC254-075 would not make it near diffraction-limited.

## 2026-12-23: Optiland is not compared on the black boxes (#225, WP3f)
**Decision (Rob):** the surrogate-in-Optiland comparison of every black box is retired at every date (`progress/retired.json`, a kind-wide `"quantities": "tool"` entry; `retired.tool_retired`). Black-box pages, the landing and section counts, "Why Optiland and RayCrafter differ", the failures page and the side-by-side table show RayCrafter alone; each page says once, unscored: "Optiland cannot read a vendor's Zemax black box (no program other than Zemax can), so it is not compared." `blackbox/compare_zemax.py` and the surrogate code stay: the comparison file holds the surrogate's fit checks and Zemax's numbers RayCrafter's rows read (`zemax_trusted`, the working conditions).
**Why:** Optiland cannot read a vendor's black box; the column tested our ray-transfer plugin inside Optiland, and its Fails were not Optiland's (8 of 13 its paraxial trace skipping our surface, #119; 5 the refused file). Evaluation #119 stays open: it is also about phase surfaces, upstream (problem 45).

## 2026-12-23: Zemax runs of plate_tilt_in_water (6 deg) and LSM54-850-in-system (AC508-150-B) compared
**Decision:** both designs were re-run at the pin (492ce4a9, not moved): every row matches (plate 24, LSM54-850-in-system 15), as `zemax_analyses.md` expected. The progress history keeps the point of e9436fc8a as `main` had it (LSM54-850-in-system 14/1/0: RayCrafter's comparison of the AC508-075-B bench read against the new run) and is not rescored; the next point on `main` is this re-run. The LSM54 MTF row matches by a narrow margin (0.00498 against a match limit of 0.005); no tolerance was changed.
**Why:** the history records each commit of `main` as it was, and rescoring changes no rule here; the margin is stated on the page and in `zemax_analyses.md` so a later pin that tips it into Partial is not a surprise.

## 2026-12-23: The severity of a Fail: Discrepancy and Failure (#225, WP4; Rob agreed, 2026-12-23)
**Decision:** a Fail is a **Discrepancy** where its difference is at most 10 times the row's fail limit S, and a **Failure** beyond that, or where the tool gives no number (or refuses the file) where Zemax gives one; a Fail whose difference is within S (forced by a missing point or a ray blocked in one program) is a Failure too. Where S grows with Zemax's value (`fail_fraction`), each point is set against its own limit. The factor is `tolerances.SEVERITY_FACTOR`; `pages/severity.py` applies it. Shown on chips, tallies, index and tile counts, the "Why they differ" panel and the failures page. No verdict or count changes: the tiers split the Fails.
**Why:** a Fail 1.5 times S and one 30 times S had the same red chip. Ten times S is an order of magnitude past the smallest difference that matters: visible without careful measurement. Not done: the progress charts' legend (history.json holds counts, not differences; a rescore for a label pending Rob is premature). A bounded quantity (Strehl, MTF, at most 1) cannot exceed 20 or 33 times S, so Rob added (2026-12-23): a Strehl ratio or MTF more than 0.1 off is a Failure whatever its ratio (`tolerances.BOUNDED_FAILURE`; not an MTF cutoff frequency). Rob also asked for the history to be rescored with the tiers, after this merges.

## 2026-12-23: Both tools scored on the same quantities (#225, WP5; proposed, pending Rob)
**Decision (proposed):** on designs made in Zemax each tool is scored on the quantities the other was, where it can compute them at the pin (RayCrafter 492ce4a9, not moved): RayCrafter gains the OPD of every Zemax ray (worst ray, as Optiland's), the RMS spot of Zemax's rays, the Zernike terms Z2 to Z21, the Seidel sums S1 to S5 and the index of each glass; Optiland gains the chief ray at the image, the tangential ray fan, the RMS spot against focus, and its "rays stopped" row on every design. A row that scores again what a row of the same tool scores (Optiland's FieldCurvature, RmsWavefrontErrorVsField and FFTPSF "as it comes"; RayCrafter's all-wavelength MTF on a one-wavelength design) is "another view": shown, not counted, where it is no worse than its partner (`definitions.another_view`). The afocal "afocal=True as it comes" rows stay counted where worse than the sign-turned ones (issue 29 is counted nowhere else). Still one-sided, with the reason in the side-by-side table's tooltip (`side_by_side.UNSCORED`): position of every surface and largest ray radius (RayCrafter keeps only the surfaces that bend light), best focus (RayCrafter's through-focus row covers it), beam angle of image-height fields and the galvo-scan rows (RayCrafter only). RayCrafter's Seidel sums are a different definition where Zemax's field of an image height (paraxial) against RayCrafter's (real chief ray) explains every term (US005899585), or where Zemax's only field is the axis (relay); no verdict where Zemax's own table warns (the OAPs). Optiland's RMS spot through focus now weights rays by the apodization (SMOD4.5 was 21 % off without it) and meets a moved curved image where it is (the TWINKLE curved images were 0.7 % off).
**Why:** one Optiland bug counted as 7 to 10 Fails because Optiland was scored on more quantities than RayCrafter (PR #241's table). Optiland from_zemax: 44 Fails (37 Failures) to 38 (30); RayCrafter: 4 (1) to 8 (1). The history is not rescored here.

## 2026-12-23: History rescored with the severity tiers and the same quantities (#225, WP4b)
**Decision:** `progress --rescore` applied today's rules to every past commit: the severity tiers, "another view" not counted, and the retired cases. Each tool's counts in `progress/history.json` are now `[match, partial, fail, failure, discrepancy]` (`progress.score`, from `severity.tier_counts`); a refused file is one Failure. `score` raises if the tiers do not add up to the Fails, and a test checks every stored point. The row charts draw Failures (red), Discrepancies (the chip's brown, dashed) and partial; the total of failing rows is the two tiers. No verdict changed (`verdict_rows.json` and the scoreboard identical).
**Why:** Rob asked for it after #249 and #251 merged. The 96 rows #251 added (RayCrafter 66: 59 match, 3 partial, 4 Discrepancies; Optiland 30: 28, 1, 1) need each tool run again (`same_quantities`), which no past commit stored, so they start at 3f14d5f0f; carrying today's numbers back would have invented results. The page's "More detail" says so.

## 2026-12-23: RayCrafter dev 54b0ced7: a geometric MTF only against Zemax's Geometric MTF; a Strehl bound scored one-sided (#225, WP8; pending Rob)
**Decision:** pin moved 492ce4a9 -> 54b0ced7 (raycrafter #551 and the Save ZMX and import work since). Where RayCrafter gives its geometric MTF (`MtfResult.geometric`), it is compared only with Zemax's Geometric MTF made with "Multiply by diffraction limit", with the MTF tolerance (`from_raycrafter/geometric_mtf.py`, `pages/geometric_mtf_rows.py`); never with the FFT or Huygens MTF. Where Zemax has none at a field it made an MTF at, a row with no verdict says "Zemax's Geometric MTF not yet run", and eight designs ask Zemax for one. Where RayCrafter only bounds the Strehl ratio (`PsfResult.strehl_bound`, known below 1), the row is one-sided: Match where Zemax's Huygens Strehl ratio is at most the bound; above it, the excess against the Strehl tolerance, never a Match.
**Why:** the geometric MTF leaves out the diffraction that the FFT and Huygens MTFs model, so scoring it against them would be a false Fail or Match. The bound is an upper bound by construction, so only Zemax above it says RayCrafter is wrong. Both are read from the result's fields, not RayCrafter's wording. Rejected: scoring RayCrafter's reported 0 as a value (a two-sided difference from a bound).

## 2026-12-23: Made-in-RayCrafter index: a drill-down for each group (#225, WP9)
**Decision:** `designs/from_raycrafter/index.html` shows each group of `RAYCRAFTER_GROUPS` as a `<details>` (`section_pages.group_html`) whose summary is the group's title, its number of designs and RayCrafter's rows summed over it (with the Failure / Discrepancy split). A group is open by default only where it has a Fail. Above the groups: "Open all" / "Close all" buttons (hidden without JavaScript, as they would do nothing) and a jump list of the groups, each Fail count beside its group. Each design row has `id="design-<folder>"`; a link to it, or to a group, opens that group (inline script, as `side_by_side.OPEN_TARGET_SCRIPT`). The heading rows inside one table (`landing.group_row_html`) are gone. No verdict or count changed.
**Why:** Rob: the page was one very long table (102 designs in 21 groups). Opening only the groups with a Fail puts the failures first (CLAUDE.md "Failures must be prominent") and leaves the rest one click away. Not done: tabs (`failures/tabs.js`), as they hide all but one group and a reader could not scan the counts of every group at once.

## 2026-12-23: Zemax's Geometric MTF on eight designs: every field of many waves Fails, cause open (#256); the marked source plane (#225, WP8)
**Decision:** the nine designs of eb40f33ac were re-run at the pin (54b0ced7, not moved). (1) "Geometric MTF, every field" is scored as #254 set it up, and Fails on all eight (asphere_AL7560, curved_mirror_sphere_f5, Galilean and keplerian telescopes, ideal_lens_behind_aberrated_singlet, both OAP benches, sct_8in_f10_flat_corrector). Every near-diffraction-limited field is within 0.011. The Fails are recorded as evaluation #256, kind "under investigation". (2) `folds.straight_path` leaves out the export's marked source plane (raycrafter #555, `SOURCE_PLANE_MARKER`), as it does a stop at the source. apodization_gaussian_filled_stop is 19 Match on its new export.
**Why:** (1) RayCrafter's curve is converged (129 to 513 rays across), and at 11 of the 13 failing fields Zemax's own FFT MTF is nearer RayCrafter's curve than Zemax's Geometric MTF is. That points at Zemax's Geometric MTF, which is sampled every 2 to 20 cycles/mm up to the diffraction cutoff. But the mechanism was not found: a window of 1/step does not reproduce it. So the kind is not "zemax". The scored numbers (to 0.73) are inflated because they compare against Zemax's plot series, interpolated between its samples. At Zemax's own frequencies the gaps are 0.044 to 0.28. Scoring at those frequencies, as the pass rule says, would change no verdict. It is a change to how a verdict is reached, so it is left to #256, with a Zemax re-run at a lower `max_per_mm`.

## 2026-12-23: Zemax's Geometric MTF asked for again, to 8 / RMS spot radius with 1024 x 1024 rays (#256; pending a Zemax run)
**Decision:** on the eight designs whose "Geometric MTF, every field" row fails (#256), `sampling.geometric_mtf` now sets `max_per_mm` to about 8 / (Zemax's RMS spot radius at the worst field) and `sample_size` to `S_1024x1024`, with "Multiply by diffraction limit" still on: asphere_AL7560 1830 -> 170 cycles/mm, curved_mirror_sphere_f5 390 -> 100, Galilean_telescope 200 -> 65, ideal_lens_behind_aberrated_singlet 200 -> 44, keplerian_telescope 200 -> 44, oap_built_90deg and oap_stop_pivot_MPD129 830 -> 50, sct_8in_f10_flat_corrector 170 -> 15 (also in `sct_designs.py`). `make_zemax_reference.py --pending` lists exactly these eight ("settings changed since the run"). Each `zemax_analyses.md` says why and what is expected. No comparison code, Zemax output or verdict changed.
**Why:** Rob chose to re-run Zemax before scoring. Zemax's first Geometric MTF went to the diffraction cutoff in steps of 2 to 20 cycles/mm with 128 x 128 rays, so a curve that falls to near 0 within a few steps was sampled only there, and every worst gap was at its first or second step; RayCrafter's curve does not move with its own ray grid. No ZOS-API setting for the frequency step is known here: Zemax picks the smallest 1, 2 or 5 x 10^k that is at least a hundredth of the range (seen in all 12 designs it has run), so the new ranges should give 65 to 100 steps of 0.2 to 2 cycles/mm. The comparison reads no `max_per_mm`: it compares RayCrafter's frequencies up to Zemax's last, and RayCrafter's own geometric MTF goes to at most 8 / its RMS spot radius, so the aberrated fields keep nearly all their frequencies; the axes near the diffraction limit (AL7560, the telescopes, the OAPs) are now checked only up to the new range. Rejected: a range per field (the script takes one per design); `S_2048x2048` or more (only seen accepted by the FFT MTF, not the Geometric MTF).

## 2026-12-23: Geometric MTF scored at Zemax's own frequencies; Zemax's re-run passes six designs, the OAPs' first null stays open (#256)
**Decision:** "Geometric MTF, every field" is scored at the frequencies of Zemax's `geometric_mtf.txt` (`geometric_mtf.at_zemax_frequencies`, read by `zemax_reference.mtf_text`), RayCrafter's curve read between its own points, the size of Zemax's signed number, and only up to RayCrafter's last frequency. Before, it was scored at RayCrafter's frequencies against `geometric_mtf_curves.csv`. On Rob's re-run (b4adadd7b), six designs pass the 0.03 rule (Partial rows, 0.0058 to 0.0194) and their #256 cause is removed. Both OAP benches still Fail at one point, sagittal 3 cycles/mm at 1 degree, the MTF's first null (0.0496, 0.0650); #256 now covers only that. The three other designs with this row (100mm_TL, the two Thorlabs OAPs) were re-run too: no verdict moved.
**Why:** the pass rule in every `zemax_analyses.md` says "at every one of its frequencies"; the plot series is drawn between them and clipped at 0, which inflated the first run's gaps (0.73 scored, 0.20 at Zemax's points). RayCrafter's points are closer together than Zemax's on every design compared, so reading its curve between them adds little. Not done: asking RayCrafter for its MTF at Zemax's frequencies (no public API for it). The re-run removed every other gap, so the coarse sampling explained them; the null is not explained away.

## 2026-12-23: Umbrella #141 split into ten specific issues (#263 to #272)
**Decision:** every row that cited "evaluation #141" (41 rows in 23 designs, none now Match) cites one specific issue, grouped by cause and checked against today's numbers: #263 Zemax's FFT MTF linear pupil mapping (the note rule, `pages/linear_mapping.py`; kind zemax), #264 MTF on a curved image (tangential only, grows with field), #265 MTF of mirror telescopes, #266 seidel_ideal_stop_then_singlet MTF, #267 the ideal-lens path off axis (scan_and_tube_lens), #268 US08964096-2's RMS spot at 10.35 deg, #269 the TWINKLE galvo scans, #270 keplerian_telescope_no_eye's divergence, #271 sct_8in_f10_flat_corrector's stopped rays, #272 Cousa's slopes at the other wavelengths. All but #263 are "under investigation"; all are labelled "Explore further". Only causes changed: `verdict_rows.json` and the scoreboard are identical.
**Why:** Rob: #141 was written against an old pin and had become a catch-all. conic_image_paraboloid_r4 moved from "mirrors" to the curved-image group (its image is curved, and only the tangential MTF drifts). Historical code comments on #141's fixed section A are left as they are.

## 2026-12-23: RayCrafter dev 7d02fc04: rectangular apertures and windows; MTF rows off since raycrafter #558 (raycrafter #23; #260 pending Rob)
**Decision:** pin moved 54b0ced7 -> 7d02fc04, needed to open the new design `rectangular_aperture_and_block`, which waits for its Zemax run. No export changed. The verdicts that moved are all MTF rows, and all from raycrafter #558: RayCrafter's MTF at 54b0ced7, right after #558 and at the pin was compared, and nothing after #558 changes it. They are still scored against Zemax's FFT MTF and carry the cause evaluation #260; which reference to use is not decided here. The note of evaluation #263 (RayCrafter forced onto a linear mapping) and its route (c) no longer apply where the difference has grown past the one that was tested. twinkle_collection's element numbers went up by one: the import now keeps the aperture at its source plane (raycrafter #552).
**Why:** at f/50 RayCrafter is now 0.0094 from Zemax's Huygens MTF and 0.036 from its FFT MTF, so these Fails are of the reference, but changing how a verdict is reached is Rob's choice (#260).

## 2026-12-24: Zemax run of the rectangular aperture and block: pass (raycrafter #23)
**Decision:** the f-number of a beam cut by a rectangle is recorded as a difference of definition: Zemax's is of the entrance pupil, RayCrafter's of the circle with the area of the light that gets through. The comparison drops the export's bare stop at a source in front of an aperture, as it does on a cage cube's face.
**Why:** both programs stop the same rays and every other row matches.

## 2026-12-24: The MTF is scored against Zemax's Huygens MTF wherever it can be trusted (evaluation #260)
**Decision (Rob):** a trusted Huygens MTF is the reference at every field that has one, no longer only where Zemax's pupil mapping is uneven (#86); the cutoff frequency is read from the same curve. The FFT difference stays in the note. The tolerances and the "not comparable" and "Zemax unsure" rules are as they were. New guard: where Zemax's Huygens PSF has its reference sphere reversed (an odd number of mirrors, #84), its Huygens MTF is not used. Eleven designs wait for a run (raycrafter #567); the three folds with one mirror keep their FFT comparison, with that cause.
**Why:** RayCrafter's MTF follows the reference sphere since raycrafter #558, as the Huygens MTF does and the FFT MTF does not. On the designs that already had both, every cutoff agrees better with the Huygens MTF (f/50: 5.9 % to 0.13 %) and no verdict got worse. The transform of the saved Huygens PSFs at 2 degrees is 0.017 to 0.021 from RayCrafter's MTF on the two-mirror folds and 0.066 on the one-mirror ones, which have the same optics. The grids are larger than before because the light outside the window raises the curve by about 0.4 / (cutoff x window), 0.005 on a 1 mm window at 85 cycles/mm.
A model of the f/50 design's sum with the pupil one sample of 128 smaller gives a Strehl ratio of 0.331 (Zemax 0.329, exact 0.317) and halves the MTF difference from Zemax, so its pupil is asked for finer.
**Open:** mtf_far_from_focus_f10's Huygens MTF is 0.054 from the exact curve and no grid tried in a model of Zemax's sum reproduces it. It is not declared untrusted by a rule made for it; it stays a Fail until the finer run.

## 2026-12-24: Zemax's Huygens MTF on eleven designs: ten pass, f/10 is Zemax's sampling (evaluation #260, raycrafter #567)
**Decision:** no scoring rule or tolerance changed. Ten designs pass (within 0.01, cutoffs within 1 %). `mtf_far_from_focus_f10` does not (0.0144) and reads "Zemax unsure" by the existing rule, as do the two periscopes' MTF rows (0.0063 from the Huygens MTF, whose FFT MTF is 0.105 from it). The filled stop's f-number is recorded as a definition: Zemax's is paraxial. What is left (a filled stop's MTF, 0.0092; the evaluation plane's, 0.0067; one Strehl ratio, 0.017) is under evaluation #275, not explained.
**Why:** with a finer grid Zemax's f/10 curve went from 0.054 to 0.017 from the exact one, and RayCrafter is within 0.003 of the exact one, so that difference is Zemax's. RayCrafter's paraxial trace gives Zemax's f-numbers to nine digits. Giving every ray the same amplitude, as Zemax's Huygens sum does, halves the periscopes' MTF difference (0.0063 to 0.0034) but not the filled stop's.

## 2026-12-24: US08964096-2's RMS spot at 10.35 deg is RayCrafter's plain-grid fallback (#268)
**Decision:** the two "RMS spot against field" Partials name raycrafter #568 (kind optics), not the investigation #268.
**Why:** at 10.35 deg a rim cuts about 3e-6 of the pupil and stops RayCrafter's drawn rim ray, but its lit-pupil grid sees no cut, so it measures on the 65-across plain grid (0.16 % of the area missing), 0.36 % low. A converged Gauss-Legendre sum over RayCrafter's own rays gives Zemax's number to 0.001 % on both designs. A ray stopped in one program only, and Zemax's sampling, are ruled out.

## 2026-12-24: keplerian divergence is a difference of definition (#270)
**Decision:** the cause of the extra-field divergence row is kind definition; the row stays scored until it has a note naming both definitions and a like-for-like row (the "different definition" rule).
**Why:** Zemax's afocal RMS spot (RSCE) is the RMS of the projected angles atan(L/N), atan(M/N) about the centroid, Gaussian quadrature 6 x 12; applied to RayCrafter's rays it gives Zemax's numbers to 1e-13, and RayCrafter's angle to the mean direction gives RayCrafter's. Their ratio is the whole difference (0, -0.14, -0.38, -0.72 % at 0 to 1.5 deg). Confirmed by an independent re-run.

## 2026-12-24: sct_8in_f10_flat_corrector's two extra stopped rays are grazing rays (#271)
**Decision:** cause kind definition (each program places the pupil's edge differently); the row stays Partial pending Rob's choice (design-question on #271).
**Why:** at 0.25 deg the points px = +-1, py = 0 meet the corrector's 101.6 mm rim 0.67 nm outside in Zemax and 9.5 nm inside in RayCrafter, whose outer ring is at 1 - 1e-7 of the stop (raycrafter #239). Rims are identical; with that factor at 1 the counts agree at both fields. Confirmed by an independent re-run.

## 2026-12-24: Cousa's slopes at 0.91 and 0.93 um come from the model glass for water (#272)
**Decision:** the slope Partial names raycrafter #569 (kind file), not the surrogate.
**Why:** Zemax's run used the model glass RayCrafter's `model_glass_for` wrote for water (nd 1.333662, Vd 64.31), which misses RayCrafter's water by -6.9e-6 and +7.2e-6 at 0.91 and 0.93 um. Carrying Zemax's rays into RayCrafter's water predicts the slopes ray by ray and leaves 1.5e-10; the surrogate's fit error is 3e-8 mm at all three wavelengths. A fix needs a new Zemax run of Cousa.

## 2026-12-24: keplerian divergence is set aside as a different definition, scored like for like (#270)
**Decision:** every afocal design made in RayCrafter gets a row "Divergence of the leaving light, ..., RayCrafter's definition on Zemax's own rays" (also for the extra fields): RayCrafter's definition (`rms_angle_urad`) on Zemax's committed rays against RayCrafter's at the same pupil points, scored normally. Where it matches or is partial, a divergence row that is not a match reads "different definition" (`definitions.divergence_definitions`) with a note naming the projected angles; where it fails, the divergence row stays scored and says so. Rows that match stay matches. Tolerances unchanged.
**Why:** the 1e-13 fit of Zemax's definition on RayCrafter's rays shows the definition is the whole difference (0, -0.14, -0.38, -0.72 %); on Zemax's own rays RayCrafter's definition agrees with RayCrafter's number to 1e-9 % at every field of keplerian_telescope_no_eye. Only keplerian's two rows changed (Partial to different definition); the other fourteen afocal designs gain a Match row. The scan positions' divergence row has no like-for-like row yet and stays scored.
**Supersedes:** 2026-12-24 "keplerian divergence is a difference of definition (#270)", which kept the row scored until the like-for-like row existed.

## 2026-12-24: grazing points are left out of the stopped-rays row (#271)
**Decision:** Rob's decision of 2026-12-24 (option 2, with limits). In "Rays stopped by apertures and mirrors" a pupil point that one program stops and the other passes is left out of the count only if, in both programs, its ray is within the stop-fill inset (1e-7 of the stop's radius) of the rim of the surface that stops it. A larger miss in either program, or a different rim, still counts. The row's note gives the number left out and the inset. No tolerance changed (`from_raycrafter/grazing_rays.py`, for every design made in RayCrafter).
**Why:** RayCrafter aims its outermost ring 1e-7 inside the stop on purpose (raycrafter #239) and Zemax puts it on the edge, so a ray within nanometres of a rim falls either side. Zemax's output holds no ray positions at the surfaces, so Zemax's ray is RayCrafter's with the inset undone; that reproduces Zemax's own stopped counts per surface in `surfaces.csv` (sct_8in_f10_flat_corrector, 0.25 deg: 0 / 37 / 56 / 60). Not applied where RayCrafter's pupil is not Zemax's (a Gaussian beam on a scanner) or where the stop is not filled (no inset).

## 2026-12-24: RayCrafter dev 1e2e4e03: spot of a rim-cut sliver (#568), water's model glass refitted (#569); Cousa waits for Zemax (#272)
**Decision:** (1) Pin moved to `1e2e4e03` (raycrafter #568 polar rule for the RMS spot of a pupil a rim cuts by a sliver; #569 model glass refitted only where its first fit misses 1e-6; #489 note). Every design re-run; `export_zmx --check` finds all 108 `.zmx` current (the nine water exports within about 2e-8 of the promise, unchanged). Only two rows moved: "RMS spot against field" of US08964096-2 and virtual_stop_US08964096-2, Partial to Match (0.35 % to 0.01 %); their #568 `not_working` entries are removed. (2) Cousa and Cousa_wide_field: `replaced_glass` is the refit (nd 1.3337519, Vd 68.7498, dPgF -0.24013, within 6.5e-7 of RayCrafter's water at 0.91, 0.92, 0.93 um). Both are pending (`--pending --list` names exactly these two); the run of 2026-12-06 (old glass) is retired at every date by the hash of its glass (`replaced_glass_sha256`, as the lenses of WP3e) and the Cousa page waits ("Awaiting a Zemax run of the changed system").
**Why:** the old Cousa run is of a medium that missed RayCrafter's by 7e-6, so its slope Partial (2.57e-6) was the glass (#272), not the surrogate; scoring it again would show a failure that is already fixed. Pass for the new run: slope below 1e-6 at all three wavelengths (predicted 2.6e-7); near 2.5e-6 would mean #272 is wrong. Rejected: moving the old run to `superseded/` now (the run does it, and `reference_guard` allows only additions).

## 2026-12-24: review of round 1: the definitions must account for the divergence; grazing points must be modelled (#270, #271)
**Decision:** (1) A divergence row is set aside as a different definition only if, besides its like-for-like row not failing, Zemax's operand taken over to RayCrafter's definition (times the ratio of the two definitions on Zemax's own rays, `zemax_definition` in `divergence_urad_same_rays`) gives RayCrafter's own number within a match (`definition_leftover`, keplerian 4e-4 and 5e-4 %). Otherwise the row stays scored and says what is left. (2) A grazing point is left out only where RayCrafter's ray with the inset undone stops or passes it as Zemax does. No verdict moved.
**Why:** the like-for-like row compares rays only (RayCrafter's definition on both programs' rays at Zemax's 331 points), so it could not show the definition was the whole difference, and RayCrafter's own number is a different sum (9632 against 9659 urad at 1.5 deg). On three Olympus objectives the inset undone stops 4 to 9 more rim points than Zemax, so the model of Zemax's ray is not exact everywhere.

## 2026-12-24: scan_and_tube_lens_20240508's ideal-lens rows cite raycrafter #510 (#267)
**Decision:** the OPD of every ray, RMS wavefront against field and Zernike Z2 to Z21 rows (RayCrafter) name `raycrafter #510` (kind definition), as keplerian_telescope, Galilean_telescope and fold_SMOD45 do; the lede says so. `evaluation #267` in `causes.json` becomes "found: raycrafter #510", kind definition, as #268 and #272 did. Verdicts stay as they are.
**Why:** swapping Zemax's OPD-mode-1 rule (raycrafter #511) into RayCrafter, nothing else changed, gives every ray to 5e-6 waves at 0 to 6 deg; the RMS wavefront and Zernike rows follow (5e-8 waves, independent review). RayCrafter keeps its own rule (Rob's decision in #510).
**Supersedes:** the "not located" cause of #267 in this design.

## 2026-12-24: equivalent galvo beams are round across the beam (#269)
**Decision:** `compare_galvo` sets `round_across_beam=True` on the equivalent beams. twinkle_scan_lens "Galvo scan: RMS spot" goes from -0.44 % (Partial) to 5e-11 % (Match); twinkle_tube_lens stays a Match (-0.029 % to 1e-9 %). No tolerance changed.
**Why:** Zemax's galvo file defines its beam as ENPD from infinity, round across itself, and RayCrafter's own galvo import does the same; round on the pupil plane the beam is 1/cos wider at the equivalent angle. The wavefront row rises 0.00146 to 0.00196 waves (still Partial) until the reference sphere is settled.

## 2026-12-24: twinkle_scan_lens galvo wavefront: reference sphere about another stop, decision pending (#269)
**Decision:** the row stays Partial, cause evaluation #269 (under investigation), not "definition". Known: the bench's exit pupil is 1422.5 mm from the image, Zemax's galvo file has its STOP on surface 16 (exit pupil about 94 to 96 mm); with that radius RayCrafter leaves 2.3e-11 waves or less. Rob decides: a definition, or a new Zemax run with the STOP on the galvo.
**Why:** Zemax shows the offset on its own (0 deg: galvo 0.072302, field sweep 0.073021 waves, same spot). Nothing is set as a definition before Rob chooses.

## 2026-12-24: twinkle_excitation "As authored: galvo scan: RMS wavefront" cites raycrafter #425 and #510 (#269)
**Decision:** the row names `raycrafter #425`; #510 is named in its note, as a row takes one cause. Verdict stays Partial.
**Why:** the objective's place (#425) and Zemax's ideal-lens phase rule (#510) together explain -8 to +8 deg to 2.5e-5 waves; neither alone does. At +-9 and +-10 deg (rim-cut pupil) 1.6e-4 waves are left, likely which rays the rim passes, not shown.

## 2026-12-24: linear mapping: fold_clipping_mirror and fold_periscope_clipping_mirror leave #263; finite_object_distortion's numbers refreshed (#263)
**Decision:** the two fold clipping-mirror designs are removed from `FORCED_MAPPING`; finite_object_distortion's stored pair is 0.0105 to 0.0036 (was 0.0097 to 0.0040), both at pin 1e2e4e03: the largest difference at its other fields today, and forced onto the plane of the rays' own cosines (investigation on #263, re-run in the PR's review). Nothing else changes: scoreboard `--json` before and after is identical except that note text.
**Why:** the independent review rebuilt all 2300 rows with and without the two designs: no result, route, flag or note changed (RayCrafter's MTF moved since the test, so their notes were already dropped). The "null" kind skips the check that drops a stale note, so the page kept 0.0097. Making that kind check its number was not done: it needs its own rule for which field is compared.

## 2026-12-24: Round 2, RayCrafter pin moved to dev 84d04087
**Decision:** Pin moved from 1e2e4e03 to 84d04087: raycrafter #570, #571, #572, #573 (dev 09470dd1), then two commits that touch only the GUI. Every design re-run: those run at 09470dd1 give the same numbers at 84d04087. The black boxes, oap_MPD129_real_ray_aiming and coordbrk_tilt_order had been left at 1e2e4e03; re-run, only the black boxes' field-sweep Strehl ratio moves (#571), by up to 0.006 (0.012 on LSM54-850-in-system, which waits for a Zemax run), and no verdict. RayCrafter total 2497/105/35 -> 2507/97/33. Exports unchanged. Matches now: curved-image MTF of twinkle_tube_lens and twinkle_scan_lens, US02158507-1 (13/0/0), keplerian_telescope_no_eye Strehl.
**Why:** Each change was reviewed before the move; no Match became Partial or Fail. The rows that now match no longer cite evaluation #264, #235 or #275. `evaluation #235` in `causes.json` becomes "found: raycrafter #572", kind file (the ZMX import), as #268 and #272 did; `raycrafter #572` gets its own entry.

## 2026-12-24: Olympus 20x Strehl: Zemax's sampling (evaluation #287)
**Decision:** objective_olympus_xlumplfln20xw's Strehl row (Partial, 0.008 -> 0.0199 with raycrafter #571) names evaluation #287, kind "zemax". The verdict stays Partial: whether to score against a Strehl ratio converged from Zemax's own OPD is Rob's call.
**Why:** investigation and independent review on #287 (labelled Explained): RayCrafter's 0.23408 on the axis is the Strehl ratio converged from Zemax's own OPD fan (also its Zernike fit, 0.2342); Zemax's Huygens 0.254 is reproduced, with its whole 128 x 128 PSF, by its pupil grid (spacing 1/63 of the radius) leaving out the points within half a spacing of the rim, where the wavefront is steepest. A Zemax run with a finer Huygens pupil would confirm it (predicted 0.237 at 1024). The old 0.008 sat near Zemax only through the sweep's grid error.

## 2026-12-24: US02158507-1 aiming is not "no difference"
**Decision:** Pages say RayCrafter reproduces Zemax's real ray aiming (raycrafter #572), not that aiming makes no difference.
**Why:** Zemax's own aiming-off run differs by 7.09e-4 in ray slope at the image; that difference is the aiming, which RayCrafter now follows.

## 2026-12-24: Zemax's run of Cousa and Cousa_wide_field with the refitted water compared (#272, raycrafter #569)
**Decision:** Rob's run (finished 2026-12-24 16:34, "No step failed") is the reference of both designs; the old runs are in `superseded/`. At the pin (84d04087) Cousa's "Rays at the image, ray by ray: slope" is 7.4e-08, 2.3e-07 and 1.5e-07 at 0.91, 0.92 and 0.93 um (before 2.46e-06 and 2.57e-06 at 0.91 and 0.93), so the finding of #272 stands. Cousa is 15 match, 0 partial, 0 fail (it was 14/1/0 before the refit); `reference_overlap` says OVERLAP PASS. `retired.json` keeps its entry (it retires the old glass by hash) with the reason updated; `failures/causes.json` already holds #272 as found.
**Why:** the slope came from the model glass for the water, not the surrogate; with the glass within 6.4e-7 of RayCrafter's water the slopes fall by a factor of 10 to 30.

## 2026-12-24: Zemax settings for the investigate round's runs, 16 designs in one pull request (#256 #263 #264 #265 #266 #275 #287 #288)
**Decision:** every request in a "Zemax handover" comment that needs only settings is committed to the design's `zemax_analyses.json`, so `--pending` runs them in one go: Huygens MTF on the designs of #264, #265, #266 and #263; a finer FFT pupil on `curved_mirror_parabola_f5` and `cut_cone_object_point`; the finer Huygens grids of #275; the Huygens PSF pupil of #266, #287, #288; the Geometric MTF far from focus (#256). One value per key: #287 asks S_256 and S_1024 for the olympus objective, S_256 is run (the sharper test); #266 and #288 agree on S_256 for `seidel_ideal_stop_then_singlet`. Where a design had `mtf_max_per_mm` 0, Zemax's own default (180 and 100) is written in, because the Huygens MTF's pixel needs it. `zernike_pupil` keeps the Zernike fit at 256 where `fft_pupil` is raised. Left for a new scripted step: the Huygens integral method (#288), US02158507-1 at 300 mm (#572), the galvo stop moved (#269), POP on `evaluation_plane_stop_behind` (#275), the geometric MTF on a curved image (#570).
**Why:** settings alone change no verdict; the verdicts move only when the new run is committed. The `mtf_reference` step (`--only mtf_reference`) would add a Huygens MTF without superseding the run, but nothing scores its output, and #260 scores the MTF against the run's own Huygens MTF.

## 2026-12-24: Zemax run of 16 designs for the investigate round compared (#263 #264 #265 #266 #275 #287 #288 #256 #253)
**Decision:** Rob's run (17:23 to 18:01, no failed step; the three olympus RMSField steps fail as in every earlier run) is the reference of each design; the old outputs are in `superseded/`. At pin 84d04087 RayCrafter goes 2522/97/33 to 2529/90/33 (Optiland unchanged). Match now: both MTF rows of `sct_8in_flat_slower_primary`, `sct_8in_flat_secondary` and `curved_mirror_parabola_f5`, and the Strehl row of `seidel_ideal_stop_then_singlet`. Partial now: `immersion_collimated_from_water` Strehl (was unsure), `mtf_far_from_focus_f10` Geometric MTF (0.0191, new). Unsure: `conic_image_paraboloid_r4` MTF (was Partial): Zemax's Huygens MTF is 0.36 from its own FFT MTF and from RayCrafter at 5 and 10 deg, not the 0.006 predicted. `finite_object_distortion`'s Huygens table ends at 300 cycles/mm on a null (9e-05), which the cutoff reader took for the cutoff (a false Fail, 14.8 %, #293): the reader now declines a table whose curve first reaches nothing at its last sample, short of RayCrafter's cutoff, as it already declined one that ends above nothing (2026-12-02), so that row is not scored, as before.
**Confirmed:** the planar Huygens integral (#288: 0.256 against 0.2563 planar, 0.2451 spherical; seidel 0.497 against 0.4969) and olympus's pupil rule (#287: 0.244 against 0.2444); the parabola's FFT axis factor falls from 0.44 % to 0.20 % short when its pupil is doubled (#265). **Missed, open:** seidel's Huygens MTF is 0.0185 from RayCrafter at 3 deg (predicted 0.005; #266); hubble's 0.0074 on axis (#265); aperture's Huygens Strehl stays 0.468 at a 1024 pupil (predicted 0.454; #275); the 100mm_TL Geometric MTF does not move with its pupil (#253); the f/10 Geometric MTF is up to 0.019 from the exact curve (#256: neither 0.05 nor 0.005).
**Why:** no verdict rule changed (the #293 fix applies the rule of 2026-12-02; it changes no other design: only `asphere_ACL2520U` has a table that first reaches nothing at its last sample, and its table goes past RayCrafter's cutoff). `finite_object_distortion` leaves `FORCED_MAPPING` (#263): scored against the Huygens MTF, the forced-mapping note repeated the new note and made the row's note longer than the page allows; its row keeps its Partial and its cause is now recorded in `design.json`. `causes.json` gains #288 (kind zemax) and #293 (kept so that this pull request's first commit scores). On `conic_image_paraboloid_r4` at 5 deg the transform of Zemax's own Huygens PSF follows its FFT MTF and RayCrafter, not its Huygens MTF (#264).

## 2026-12-24: Six Zemax requests as scripted steps and settings, one pull request (#288 #269 #275 #294, raycrafter #570 #572)
**Decision:** `make_zemax_reference.py` gets (1) `sampling.huygens_integral` (`Auto`, `ForcePlanar`, `ForceSpherical`), set through `SystemData.Advanced.HuygensIntegralMethod` on every load; (2) an added step `finite_object` (US02158507-1 with its object at 300 mm, aiming off and real); (3) an added step `stop_on_galvo` (twinkle_scan_lens' galvo scan with the stop on the galvo, surface 4); (4) the POP setting `array_width_pupil_diameters` (for `evaluation_plane_stop_behind`; the image grid is written whole, as a binned one would lower the MTF worked out from it); (5) the Geometric MTF asked for on `conic_image_paraboloid_r4` (a setting; no new step); (6) `sampling.rms_method` (`RectArray`) for the two Olympus objectives (#294). Every step that changes a system reads Zemax's own status and traces five rays before going on (`zemax_variants.require_okay`). Pending by settings: immersion_collimated_from_water (its pupil back at 128, so the integral is the only change), mtf_far_from_focus_f50, immersion_object_under_coverslip, conic_image_paraboloid_r4, the two Olympus objectives. Added with `--only`, so no old output moves: finite_object, stop_on_galvo, pop. seidel_ideal_stop_then_singlet is not given `ForceSpherical`: #266 needs its Auto result at 256 x 256, and a run has one value.
**Why:** one Zemax session can then run everything still needed. The steps were written without Zemax at hand; none has run. The added steps do not make a design pending (like POP) so that the reference outputs of those designs stay as they are.

- 2026-12-24, late: Olympus objectives (#294): `rms_method: RectArray` hung Zemax in
  `rms_spot_vs_field` on objective_olympus_lumplfln40xw. Both objectives now skip the three
  RMSField steps (#294's fallback) and keep Gaussian quadrature for the other RMS steps; skipping
  supersedes no run, so neither needs a Zemax re-run. Scoring RMS against field from Zemax's
  field scan up to Hy 0.35 is left as a follow-up on #294.

## 2026-12-24: Zemax run of the six new steps compared (#288 #269 #275 #264, raycrafter #570 #572)
**Decision:** the operator's run (19:00 to 20:33, no failed step; the Olympus objectives were stopped, PR #297 skips their step, and their files are unchanged) is the reference of `conic_image_paraboloid_r4` (old output in `superseded/`); `finite_object` (US02158507-1), `stop_on_galvo` (twinkle_scan_lens) and `pop` (evaluation_plane_stop_behind) are added, not scored. The three forced-integral runs of #288 are tests, not references (next entry). Pin unchanged (84d04087); RayCrafter 2529/90/33 to 2529/90/34, Optiland unchanged: the one new row is `conic_image_paraboloid_r4` Geometric MTF, Fail 0.084.
**Findings:** #288's forced integrals gave the predicted Strehl ratios (immersion_collimated_from_water spherical 0.250, mtf_far_from_focus_f50 planar 0.273, immersion_object_under_coverslip planar 0.959), so Auto is planar on the first and spherical on the other two. Zemax's Geometric MTF counts positions across the axis, RayCrafter's lies on the tangent plane (raycrafter #570), the reverse of the handover's assumption (tangential curve at 10 degrees: Zemax(f) = RayCrafter(0.908 f)); a finite object at 300 mm: Zemax's real aiming fills the curved stop (+-1.0163 mm), RayCrafter does not; the galvo with the stop on the galvo: Zemax equals RayCrafter to 3.5e-11 waves on the axis and 1.7e-4 at 8 degrees (0.0020 with the file's stop); POP on `evaluation_plane_stop_behind` can referee, but does not confirm the reversed sphere in Zemax's Huygens MTF (0.0133 tangential at 0.25 degrees, while its FFT MTF is the furthest on the axis).
**Why:** no scoring rule changed. The #84/#278 guard is not extended to an exit pupil beyond the image, as POP does not confirm it.

## 2026-12-24: Zemax references use Zemax's Auto Huygens integral; the forced runs of #288 are kept as tests
**Decision:** (the operator's decision) the forced-integral runs of `immersion_collimated_from_water`, `immersion_object_under_coverslip` and `mtf_far_from_focus_f50` are moved, unchanged, to `superseded/2026-12-24_huygens_integral_test/`, and the Auto run each replaced is moved back to `Zemax_reference_output/` (their settings again: no `huygens_integral`; immersion_collimated's Huygens pupil 256 x 256). Their verdicts are main's again. The `huygens_integral` setting stays in `make_zemax_reference.py` for later tests.
**Why:** a reference must be what Zemax gives a user of the file. Forced, Zemax used an integral its Auto does not choose there; on `mtf_far_from_focus_f50` that turned a Match into an unsure MTF and a 6.5 % cutoff Fail. The tests answered #288 and stay as its evidence.

## 2026-12-24: RayCrafter pin moved to dev 85336285 (new black-box side views)
**Decision:** the pin moves from 84d04087 to dev 85336285 (seven commits: real housings for the TL200-2P2 and FTH100-1064, a small ray trace engraved on black boxes, a tube lens comes flipped, scanners get Gaussian beams on placing, the field colours of a scanner pair, dragging re-measures only the selected field's cut spot, and GUI styling). Every analysis was re-run at the new pin (`compare_zemax`, the blackbox `raycrafter_comparison`, `compare_raycrafter`, `analyze_raycrafter` on SMOD4.5, `configuration_import`); `export_zmx --check` finds every export current, so no Zemax re-run is needed. RayCrafter stays at 2529/90/34 and no verdict or number moved (the drift guard is quiet); only the version stamps in the analyses changed.
**Why:** the 2D bench views of the two boxes are drawn when the comparison runs (`raycrafter_analysis/figs/layout.png`, git-ignored, so they appear on the site at the next publish); the committed bench files and JSON carry the new stamp. A tube lens now comes on the bench flipped, which turned TL200-2P2's rays round and moved every row from Match to Fail; Zemax's run sends the light into the box as the vendor fitted it, so `raycrafter_bench.build` turns a box that comes flipped back, as a user would, and the rows are unchanged.

## 2026-12-24: MTF on a curved, tilted image is scored against Zemax's FFT MTF (#264)
**Decision:** (the operator's decision, a verdict-rule change) where the image surface is curved and the chief ray meets it off its normal (more than 0.1 deg: only a floor against rounding), the MTF rows, and their cutoff rows, are scored against Zemax's FFT MTF, not its Huygens MTF (`huygens_trust.huygens_mtf_unexplained_reason`, decided in `compare_zemax.huygens_mtf_unexplained` from RayCrafter's image normal at its chief point and Zemax's chief ray). The Huygens MTF stays in the figure and in the note, marked unexplained (#264, kept open). On axis, or on a flat image, nothing changes. Only `conic_image_paraboloid_r4` is affected: its two MTF rows go from unsure (0.363) to Partial (0.0146); no other row's verdict moves (its two cutoff rows stay Match, 1.45 % to 1.96 %).
**Why:** Zemax's Huygens MTF there is 0.36 from its own FFT MTF and from the transform of its own Huygens PSF, which agree with RayCrafter; the cause is not found. An unsure row would stay so until it is. Not wired into `from_zemax/compare_raycrafter.py`: its two designs with a Huygens MTF have flat images, and Zemax's frame there can be mirrored against RayCrafter's (#264, review).
**Supersedes:** the unsure verdict of 2026-12-24 (Zemax run of the six new steps).

## 2026-12-24: New bench: galvo pair, SL50-2P2, TL200-2P2 and Cousa (a design added at the operator's request)
**Decision:** adds `designs/from_raycrafter/scan_system_SL50_TL200_Cousa/` (the operator's `black_box_scan_system.raycrafter`, as given, written by RayCrafter 0.1.8.dev95; the pin 84d04087 reads it): two ScannerMAX Saturn 5B-5mm galvos, then three vendors' black boxes, at 920 nm, 11 scan positions. It is listed under "Benches with a vendor's black box" (group `black_box_benches`) as "Zemax not run yet", so no verdict moves (scoreboard identical, one new empty entry). The export now takes several boxes (`black_box_export`), a negative gap in front of the first (the scan lens's back aperture lies between the galvos), and a box turned round (`flipped`: the TL200-2P2 used from its focus side): Zemax is given the vendor's *Forward* archive for it (the surrogate is of the Reverse file, and a turned-round box is its inverse), with its placeholder named "(turned round)" and no gap before its box; `black_box_files` takes `{"design", "zar", "zmx"}` for it. A new check (`zemax_box_check`) reads Zemax's own verdict on a loaded bench with boxes.
**Why:** the bench has three boxes and Zemax must trace the real ones; RayCrafter could export only one box, last on the bench, with room before it. Not run in Zemax: whether the Forward TL200 box is the Reverse one turned round, the splice's geometry in Zemax, and the check are untested; offline, the real vendor files splice with the geometry checks passing and the prescription equals the project's gap for gap. RayCrafter stops every ray at the four corner scan positions (the SL50-2P2 surrogate's fitted field ends at sine 0.2385, the corners are at 0.2420), so Zemax may differ there.

## 2026-12-24: A scan position RayCrafter leaves dark is its own Fail row
**Decision:** where RayCrafter traces no ray to the image at a scan position (its chief ray is NaN), `scan_configuration_rows` gives one Fail row, "Scan positions: RayCrafter traces light at every one", naming those configurations and at how many Zemax's chief ray arrives; the chief-ray, spot and ray-by-ray rows compare the positions with light. No committed design has such a position (scoreboard unchanged).
**Why:** `scan_system_SL50_TL200_Cousa` has four corner positions outside the SL50-2P2 surrogate's fitted field (raycrafter #575). Before, one NaN turned the chief-ray row into a Fail "none" with no reason, and hid how the seven lit positions compare. The Fail stays prominent; it is now named.

## 2026-12-24: RayCrafter pin moved to dev 23c2d9b0 (FTH100-1064 housing)
**Decision:** the pin moves from 85336285 to dev 23c2d9b0 (two commits: the FTH100-1064 housing ends in the curve of its red ring, `box_shells`, drawing only; the lens list shows every black box, faded where the beams cannot use it, GUI and catalogue filters only). Every analysis was re-run (`compare_zemax`, the black-box `raycrafter_comparison`, `compare_raycrafter`, `analyze_raycrafter` on SMOD4.5, `configuration_import`); `export_zmx --check` finds every export current. The scoreboard is identical and no row's verdict or number moved (2938 rows compared); only the version stamps changed.
**Why:** the 2D bench view of the FTH100-1064 (`raycrafter_analysis/figs/layout.png`, git-ignored, published with the site) is drawn with the new housing. The new bench `scan_system_SL50_TL200_Cousa` has no Zemax run yet, so there is no RayCrafter comparison to re-run for it.

## 2026-12-24: Zemax run of scan_system_SL50_TL200_Cousa committed; three comparison bugs fixed
**Decision:** the operator's run (23:17, status empty, all three boxes loaded, 11 configurations) is the design's reference; it is of the pin's export (checked: sha256 of all 165 files equals Dropbox's). Three comparison bugs fixed, no verdict rule or tolerance changed: (1) `folds.compare_mirrors` measured the mirrors from the flat plane in front of a first black box, not the box (37.84 mm off, a false Fail); (2) at a scan position where RayCrafter refits its spot to the opening, the rays did not pair (4 of 7 lit positions): they are now launched at Zemax's own points (`scanned_pupil`); (3) the ray fan and the stopped-field RMS spot took Zemax's pupil points as RayCrafter's, which is narrower than the export's widened pupil (a false Fail 0.009 mm and a false Partial 6 %). Result: 11 match, 2 partial, 6 fail, 1 Zemax unsure; the four corners are lit in Zemax (82 to 84 of 331 points) and dark in RayCrafter (raycrafter #575).
**Why:** the RMSField steps abort on any run with traced rays that carry an `ErrorCode` (evaluation #294), so the design skips them (a longer skip list supersedes no run, PR #297). The MTF difference is evaluation #303, with no cause guessed. The f-number and the Zernike terms are a definition (Zemax's pupil is the export's stop, 1.5 times the beam; RayCrafter's is the beam): Zemax's terms taken over to RayCrafter's circle give RayCrafter's to 1e-4 waves (review of #304). Both rows stay counted Fails: no like-for-like row in `pages/definitions.py` sets them aside.

## 2026-12-25: Zemax causes from the 2026-12-24 runs (#256, #253, #265), and the galvo wavefront as a definition (#269)
**Decision:** (the operator's decisions of 2026-12-24) (1) `evaluation #256` becomes a Zemax cause ("Zemax's Geometric MTF: not the transfer of its own rays"). It is recorded on a Geometric MTF row only where RayCrafter's transfer, summed exactly at Zemax's frequencies, accounts for the row: our straight-line reading of RayCrafter's curve is within the 0.005 match limit of it (mtf_far_from_focus_f10, ideal_lens_behind_aberrated_singlet, keplerian_telescope, sct_8in_f10_flat_corrector), or Zemax's departure alone gives the Fail (the two OAP benches: Zemax fills the null by 0.072, our reading 0.023 / 0.0075 the other way: that remainder is not Zemax's and stays under #253, Explore further, said in the note and in `causes.json`; review of PR #305). Galilean_telescope, 100mm_TL_biconvex, asphere_AL7560 and curved_mirror_sphere_f5 stay under #253: there our reading alone is 0.005 to 0.015. (2) Zemax's FFT axis, 0.435 % short (#265), is a Zemax cause where it explains a row; it explains none of the only one-mirror MTF row that does not match (curved_mirror_sphere_f5, 0.0063 to 0.0065 on Zemax's axis), so no row takes it. (3) twinkle_scan_lens: a row compares RayCrafter's galvo-scan wavefront with Zemax's run with the stop on the galvo (a match, 1.7e-4 waves), and the row against the file's stop is set aside as a different definition while that row matches (`definitions.galvo_wavefront`).
**Why:** a cause is recorded only where the evidence accounts for the row; no tolerance changed, and no verdict except (3) moved.

## 2026-12-25: Optiland's grid distortion read at Zemax's grid points (#232)
**Decision:** (the operator's decision of 2026-12-24, a verdict-rule change) Optiland's "Grid distortion, largest" row compares its distortion at the field points of Zemax's listing (`from_zemax/optiland_grid_distortion.py`: the model `GridDistortion` uses, paraxial f-tan at the primary wavelength, evaluated at Zemax's X and Y fields over Optiland's max field) with Zemax's largest. Optiland's own `GridDistortion` number stays in `zemax_comparison.json` and the row's More detail, not scored. A result from before has no such number and no grid row (`progress.py`). No tolerance changed.
**Why:** Optiland's grid is linear in angle to +-sqrt(2)/2 of the field, so its corner (10.933 deg for 11 deg) lies inside Zemax's, whose grid is even in tan with the corner at the largest field: its largest was that of a smaller field, 1 to 2 % low. At Zemax's points Optiland gives Zemax's numbers to 3e-5 points on every unfolded system, and on SMOD4.5 and scan_and_tube_lens_20240508 unfolded; what is left on those two folded is their fold (#231). Rejected: "different definition", unscored (it drops a check that passes), and Zemax's f-tan curve at Optiland's corner (it scores Zemax's curve, not its grid).

## 2026-12-25: RayCrafter's geometric MTF worked out at Zemax's frequencies, not read between its own points (#253)
**Decision:** each Geometric MTF row compares RayCrafter's own transfer at each of Zemax's frequencies (`geometric_mtf.asked_at` swaps RayCrafter's list of frequencies for Zemax's, as far as RayCrafter's own curve goes), not its curve read by straight lines between its own points. The rows' causes follow: Galilean_telescope, 100mm_TL_biconvex, asphere_AL7560 and curved_mirror_sphere_f5 now name #256 (RayCrafter agrees with the transfer of Zemax's own rays to 0.0013), and the two OAP benches' 0.023 / 0.0075 remainder is gone. No verdict moved.
**Why:** the straight-line reading was a fault of the comparison: up to 0.023 where RayCrafter's step (0.2 to 8 cycles/mm) is coarse where the curve bends or crosses a null, partly hiding Zemax's departure (#256). Sampling RayCrafter finely and still reading between points was rejected: the exact value is as cheap. `Bench.mtf` takes no frequencies at the pin, so the swap is checked (a RuntimeError if RayCrafter ignores it) and goes once it does.
**Supersedes:** in part, 2026-12-25 "Zemax causes from the 2026-12-24 runs": the four rows that stayed under #253, and the OAP benches' remainder.

## 2026-12-25: Tolerance builds against Zemax, stage A (raycrafter #257): designs and conventions
**Decision:** stage A uses `250mm_TL_achro_obj_at_infinity` and a new design `tolerancing_scan_lens_D` (RayCrafter's `tests/scan_lenses.py` DESIGN_D, exported), not `objective_at_infinity_AC254-050-A`: RayCrafter refuses to tolerance a collimated output ("no image to keep sharp"). One file per term at + and - its tolerance (y decentre, x tilt, x wedge, gap, centre thickness, focal length); their errors are frozen in `tolerancing/errors.json`. A lens that holds the stop leaves it behind on a plane: RayCrafter's light is set by its source. Zemax's field points are RayCrafter's grid lights, as Zemax field angles; the diagonals reach 1.0062 of the file's largest field in x and y angle (1.0002 on the achromat), so the step adds a field at the farthest after Quick Focus and normalises by it, and the design's own chief rays must show every point at the largest angle as high as the file's largest field. Every error and the set of points are symmetric under x -> -x, so Zemax's sign of x cannot change a row. The refocus compared is RayCrafter's own run on to 1e-5 mm: it stops at 1e-3 mm, above the 0.87 um match limit on the achromat. The page rows use the site's `RMS_WAVEFRONT` and `BEST_FOCUS`; no tolerance is new.
**Why:** RayCrafter's `evaluate_errors` is what is checked, so the design must be one it tolerances. With the stop on the AC254's front face, Optiland moved the 40 mm beam with a decentred lens (2.6e-4 mm off RayCrafter); with the stop on a plane, every achromat file traces RayCrafter's build to 1e-13 mm. Scan lens D's glasses are model glasses in Optiland, so there each error's effect is compared (within 1e-3 of it).

## 2026-12-25: On-axis Strehl scored against Zemax's converged OPD (#287, #288); Olympus RMS from the field scan (#294)
**Decision:** (the operator's decisions of 2026-12-24) an on-axis Strehl field is scored against the Strehl ratio converged from Zemax's own OPD (`from_zemax/converged_strehl.py`: the OPD fan, both halves equal to 1e-6 waves, fitted to 1e-4 waves and checked against the Wavefront Map to 1e-3 waves, integrated over the rim read from the map; none where Zemax could not trace rays of the field, ErrorCode, #294), with Zemax's Huygens figure and its cause (#287, #288) in the note. Where the rim is known only between two map points and the Strehl ratio moves by more than half the match limit (0.0025) between them, the Huygens figure stays the reference, and the row says so. A field scored against the converged value is never "Zemax unsure" or "not comparable" (#84): those test Zemax's Huygens figure. Off-axis fields keep the Huygens figure. Where RMSField cannot run (failed or skipped), a design with heights for fields scores RMS wavefront against field from Zemax's field scan, cut where rays are first stopped, as FTH100-1064 is.
**Why:** Zemax's Huygens Strehl is not converged on axis (#287 pupil grid, #288 planar integral); the converged value is the same quantity at its limit. The guards are raycrafter #465's review's, as they apply on the axis: a round cut is still a centred disc whose rim is integrated to, but rays Zemax loses are not a rim. The midpoint of a rim bracket is uncertain by half the spread, so the limit keeps the reference to a quarter of the match limit (the usual 4:1 ratio of reference to tolerance). Pupil density (#465's guard d) is not a guard here: the Huygens figure has Zemax's uniform amplitude too, so the definition (raycrafter #236) is the same either way. No tolerance changed.

## 2026-12-25: A Zemax test step for #264: the paraboloid replaced by its tangent plane
**Decision:** `make_zemax_reference.py` gets an added step `tangent_plane_image` (`zemax_tangent_plane.py`, `--only`, like `stop_on_galvo`), asked for on `conic_image_paraboloid_r4`: at 5 and 10 degrees the image becomes the paraboloid's tangent plane at the chief ray (gap shortened by the sag, a coordinate break decentred y 8.656909 / 16.946449 mm and tilted about x -12.4955 / -24.8250 degrees, a flat Standard image), each change followed by Zemax's status and five rays, then Zemax's own geometry checked (vertex at P, axis along the normal, chief ray at the vertex). Zemax's FFT MTF, Huygens MTF and Huygens PSF are taken there, and on the paraboloid at 0 degrees as a control.
**Why:** a test of whether Zemax's off-axis Huygens MTF (0.36 from its FFT MTF) is about the tilt or the curvature; it is not a reference, so it adds a folder and sets no run aside. RayCrafter cannot build a tilted image, so it cannot be a design of its own. The tilt is negative in Zemax's convention (`fold_one_up`'s matrices). No verdict changes.

## 2026-12-25: `--only` sets a step's earlier output aside; Image Simulation's sampling is a reference, not a test (#193)
**Decision:** `make_zemax_reference.py --only <step>` moves the step's earlier `Zemax_reference_output/<step>/` whole to `superseded/<date>_<step>_settings_changed/` before writing the new one (`set_old_step_aside`; `<date>` is the old output's own), unless the new run wrote nothing but its log. Image Simulation's raised `ImageSampling` on the four blurred designs of #193 makes the new run their reference, not a test kept in `superseded/`.
**Why:** before, `--only` wrote over ground truth, and `reference_guard.py` then refused the commit until someone moved the old files by hand. The test rule (a run forced off Zemax's own choice, e.g. a planar Huygens integral where Auto picks spherical) does not apply: the PSF window has no Auto, a window that holds the blur is Zemax's own advice, and Image Simulation is not scored.

## 2026-12-25: Zemax's MTF read from its printed table where that is its plot, only finer (#263, #275)
**Decision:** (a verdict-rule change; the operator allows these after review) every comparison of an MTF with Zemax's FFT or Huygens MTF (`zemax_reference.mtf_to_compare`) reads Zemax's printed table (`fft_mtf.txt`, `huygens_mtf.txt`) in place of its plotted series (`*_mtf_curves.csv`) only where the table is at least 3 times finer (`TABLE_FINER`) and every point of the series lies within 1e-3 (`TABLE_AGREES`) of a cubic spline through it; else the series, as before. Each field records which was read (`zemax_curve`, `mtf_zemax_curve`), and the row's More detail says it. The MTF's cutoff is still read from the plotted series (`Comparison.mtf`'s `cutoff_from`). No tolerance changed.
**Why:** the series is the table resampled for drawing; read by straight lines it runs across the MTF's nulls (finite_object_distortion 4 mm: 0.0117 where the table gives 0.0038). Both reviews asked for the guard. Where the series is off the table (oap_built_90deg, oap_stop_pivot_MPD129, curved_mirror_sphere_f5: 1.3 to 1.4 times finer, 1e-3 to 0.04 apart) they are not one curve sampled twice, and `TABLE_AGREES` alone keeps the series. `TABLE_FINER` is a margin, not a line the data draws: the 113 tables 1.5 to 3 times finer lie within 5e-4 of their series too; read there, curved_mirror_parabola_f5's MTF would go 0.00497 to 0.00508, over the 0.005 match limit (left to the operator, #316). The cutoff stays on the series because its rules (`mtf_cutoff`) were set there: on the table, finite_object_distortion's 300 cycles/mm end has two samples at nothing, not one, and #293's check misses it (a false Fail of 14.9 %). Rejected: measuring #293's run at nothing in frequency (at nothing over less than 0.5 % of RayCrafter's cutoff); it also declined refractor_achromat_12in_f4's matching cutoff (two samples of its series over 1.4 cycles/mm, the table ending 0.07 % short of RayCrafter's 425.3), and a rule fitted to tell those two apart would be fitted to two designs. The cutoff is good to about 1 % and a step of the series is 0.3 to 0.5 %, so the table adds nothing to it.

## 2026-12-25: Zemax request: front stops with a finite object, POP past a rim, Relative Illumination (raycrafter #572, #581; #194)
**Decision:** three new probes `designs/from_zemax/front_stop_*` (object NA 0.3 on a curved front, a flat front, an image-space F/# on a curved front; no page, not scored), POP of fold_periscope's field 2, and a new added step `relative_illumination` (`--only`) on `cousa_with_paraxial_scan_engine` and `FTH100-1064`. No committed run becomes pending and no verdict changes.
**Why:** the probes' curved fronts are strong enough (R 30 mm) that every answer is at least 0.07 mm apart on the stop. POP starts at the entrance pupil, as the step does, because that is surface 1's vertex plane here; its array is 6 pupil diameters wide, as Zemax's own choice (28 to 40) leaves 51 to 73 points across the pupil; the sagittal curve and the share of light (0.711) are its controls, so field 1 is not asked for. Relative illumination is a step of its own, not `sampling.relative_illumination`, which would make both designs pending. On the Cousa bench Zemax's solid-angle rule and RayCrafter's light-per-area rule differ (1.008 and 0.982) because ideal lenses do not conserve etendue; on FTH100-1064 they agree.

## 2026-12-25: Zemax run of the added steps compared: tangent plane (#264), Image Simulation's window (#193), tolerance builds (raycrafter #257)
**Decision:** no verdict rule changes. `conic_image_paraboloid_r4`: on the flat tangent plane Zemax's Huygens MTF is within 0.0089 (5 deg) and 0.0199 (10 deg) of its own FFT MTF, against 0.363 and 0.395 on the paraboloid, so by the pass rule (0.02) the anomaly comes with the curved surface, not the tilt; the rows there stay scored against the FFT MTF. Image Simulation with a PSF window that holds the blur (at least 99.8 % of its rays) gives a board contrast of 0.05 to 0.07 on all four designs of #193 (1.00 at its default, S_32x32), as Geometric Image Analysis and RayCrafter do: every chessboard's caption now says so. The achromat's 11 tolerance builds match (RMS wavefront within 4e-7 waves, refocus within 0.10 um): 7 new Match rows.
**Why:** the 10 degree margin is thin (0.0199 against 0.02), but the tilt predicted about 0.39 there. The 0.0199 is not left over from the anomaly: RayCrafter, laid out as a Huygens MTF is, is within 0.007 of Zemax's Huygens MTF on the plane, so Zemax's FFT MTF is the one apart there, and most of the row's 0.0146 is Zemax's own (`causes.json`: #264 is now kind `zemax`). Shown on one surface (R -40 mm, conic -1, with a fourth-order term); a sphere was not run, and what Zemax's Huygens MTF does on a curved surface is still not known. The first Image Simulation runs are in `superseded/2026-12-22_image_simulation_settings_changed/`.

## 2026-12-25: Settled issues are closed, and minor ones are asked about first
**Decision (operator):** an `Explained` issue is closed once its page gives the cause. A very minor
problem gets one issue labelled `question` and `minor`, and nobody works on it until the human has
chosen between fixing and closing it.
**Why:** the list stayed near 50 open issues for weeks, though more were closed than opened:
settled ones stayed open, and small finds became issues of their own.

## 2026-12-25: Zemax run of nine designs; two faults of the comparison fixed, two filed
**Decision:** the operator's run is committed as Zemax wrote it (no failed step, no warning). Two faults of the comparison that showed as Fails are fixed: (1) `zmx_round_trip` took an afocal system's rays where Zemax ends them, on the exit pupil, not on the image (`partly_filled_stop_oap_disc`, 1.13 mm; now 1.1e-6); (2) `compare_prescription` compared a partly filled stop's rim with the export's DIAM, which is the filled part (raycrafter #564): now the DIAM is compared with the filled part and the CLAP with the rim. No tolerance changed. Two more are filed and stay counted Fails, with their cause on the page: the wavefront scan read on the wrong side of an off-axis parabola (#319), and Seidel rows not paired with a flat stop (#320).
**Why:** the pass rule of raycrafter #564 needs both fixed rows. The two Seidel sums also fail, as predicted: the pin (23c2d9b0) is older than raycrafter #539's fix, and the pin is not moved here. #303's MTF rows become Zemax unsure because the new Huygens MTF disagrees with Zemax's FFT MTF by 0.063; what is left (0.0084) keeps #303 open.

## 2026-12-25: No known-answer gate in code; one rule instead (#107 closed)
**Decision (operator):** a new kind of Zemax analysis is first run on a design whose answer is known,
with the prediction written beforehand; that is a rule in `CLAUDE.md`, not a `reference_gate.py`.
**Why:** the exact value from Zemax's own rays checks Zemax on the design itself. A strict gate per run
doubles the Zemax runs. An offset measured on simple designs and allowed elsewhere could hide a
RayCrafter fault, as Zemax's error varies with the lens, the field and how the beam is cut.

## 2026-12-25: Zemax run of the front stops, POP past a rim and Relative Illumination (raycrafter #572, #581; #194)
**Decision:** no verdict, tolerance or rule changes. Real aiming fills a curved front stop to the real marginal height for an object NA and an F/# too, and does nothing on a flat front (within 1e-6 mm of the prediction). POP shows the diffraction at fold_periscope's far rim (tangential MTF 0.014 at 17.8 cycles/mm; a sharp edge gives 0.042): on the page as RayCrafter's shortfall, not scored, as Zemax's MTFs share it. Zemax's relative illumination is a solid angle (1.008 on the Cousa bench) and equals RayCrafter's light per image area on a real lens (within 0.0008 to 16 degrees, FTH100-1064), so the mid-field darkening there is Zemax's Image Simulation's own.
**Why:** Zemax gave one curve at 50, 100 and 200 rays, so "two densities agree" is no evidence of convergence; the verdict rests on the curve's smoothness and on values worked out from Zemax's own rays. Five pages now say why their chessboard darkens: the pin is older than raycrafter #582. Take that entry (`"ref": "evaluation #194"`) off them when the pin moves past it, except what is Zemax's own on the first two.

## 2026-12-25: A user's double-pass file becomes a design; waiting pages for designs made in Zemax (#5)
**Decision:** `double_pass_relay_1300nm` is the user's `.zmx` unedited, in both of its configurations
(`own_fields.also_each_configuration`, no new script code). A design made in Zemax that has nothing
compared yet is listed as waiting for Zemax, and its page says so, with no counts. A crash inside
Optiland's own reader is recorded as Optiland not reading the file, as a `ValueError` is (#225); an
error of our code is still raised.
**Why:** without output from Zemax there is no verdict to give, and Optiland crashes on this file.
Rejected: an Optiland comparison on a copy without the conic pickups, which would not be the file as
authored. The crash has no `Upstream` issue: it is an error, not a wrong number.

## 2026-12-25: Off-axis Strehl scored against Zemax's converged OPD too, behind five guards (#275, raycrafter #465)
**Decision:** (a verdict-rule change, specified by raycrafter #465's review) an off-axis Strehl field is scored against the Strehl ratio converged from Zemax's Zernike fit to its OPD, on its Huygens pixels (`from_zemax/converged_strehl_off_axis.py`), only where (a) no ray is stopped or lost, (b) Zemax's fit error is at most 1e-3 waves, (c) the same sum on Zemax's own pupil grid, every ray the same, gives its whole Huygens PSF back (RMS 3e-4 of the peak, peak 1e-3), (d) the pupil's density varies at most 1.05 times and (e) the design has no ideal lens; else its Huygens figure stays the reference. The row counts the fields each way and shows the Huygens figures (`pages/strehl_reference.py`). No tolerance changed.
**Why:** Zemax's Huygens grid leaves out the rim, where an off-axis wavefront is steepest (0.004 to 0.014 high on the refractors). The limits' reasons are beside them in the code. With a pupil more uneven than (d) allows the weight would decide. (e) is raycrafter #510: off the axis Zemax's OPD at an ideal lens does not fit its own rays (fold_SMOD45 at 10 deg: 0.305; the phase that fits them, and RayCrafter, 0.354; raycrafter #199). It applies to every design with one, not to a list, though (c) passed on some.

## 2026-12-25: The converged Strehl reference conserves the light: sqrt(J) of the reference sphere (#266, #287, raycrafter #580, #583)
**Decision:** the converged reference, on the axis and off, counts each part of the pupil by sqrt(J) of the exit-pupil sphere (`from_zemax/pupil_weight.py`), no longer every ray the same as Zemax does; that value is kept beside it (`zemax_converged_even_weight`) and shown in the row's detail. A field whose run has no rays, or whose rays are not round the axis, gets no value.
**Why:** a diffraction integral from the plane of the exit pupil, from Zemax's rays alone (no sphere, no weight), each ray's field turned with the ray as light's is, agrees with it to 0.0001 on 16 of 18 on-axis designs and 0.0006 on the rest; every ray the same is up to 0.009 off (Galilean_telescope: 0.1684, 0.1684, even 0.1726). Rejected: sqrt(J / N), exact for a scalar wave only; light being a vector wave nearly cancels the N (raycrafter #583, checked twice). It would have charged RayCrafter with a scalar-against-vector difference of 0.008 on cousa_with_achromat_scan_engine. This is RayCrafter's own weight (raycrafter #236), taken because the integral supports it. Not settled: immersion_object_under_coverslip, whose exit pupil is 1.4 mm from the image (Fresnel number about 3), where the integral moves 0.959 to 0.964 with the plane chosen.
**Supersedes:** the even amplitude of "On-axis Strehl scored against Zemax's converged OPD" (2026-12-25), not its choice of reference.

## 2026-12-25: What the two Optiland pull requests hold (evaluation #14, #202)
**Decision:** #14 only turns the print into a Python warning; it adds no property. #202 covers the
order flag in the reader (tilts and decenters) and the writer. The writer's misplaced surfaces behind
a tilted one are a separate fault, to be reported by itself if at all.
**Why:** `spectral_range("n"/"k")` and `coefficients` are already public (0.7.1) and say what we read
privately; a first draft added `MaterialFile.dispersion_formula`, dropped at the second reading.
Changing only the reader's tilt order would break order-flag-1 breaks and Optiland's own save and load.

## 2026-12-25: Pin to RayCrafter 082c8a17; collimated Zernike terms are a different definition (#5)
**Decision:** the pin moves from 23c2d9b0. Rows that got worse stay as they score, each with its cause: five designs where Zemax's own MTF or Huygens PSF is off its own rays (#312, raycrafter #580). On `double_pass_relay_1300nm` the Zernike terms are not scored: RayCrafter measures collimated light from a plane, Zemax, on the file as written, from a sphere on the image. A new row scores them against Zemax's run with "Afocal Image Space" ticked, and only its match sets the other aside (`definitions.collimated_zernike`, and only where Zemax's own terms are smaller from the plane (`same_quantity_rows.nearer_a_plane`: that the light is collimated is not left to RayCrafter's word)). That RayCrafter gives no PSF there stays a Fail. `configuration_import` reads an object at infinity as the 1e10 mm Zemax's editor shows.
**Why:** RayCrafter now weighs the pupil by the reference sphere and counts an edge cell by its share, which brings it nearer to Zemax's own rays and further from Zemax's shortcuts. The two Zemax runs differ in that one setting, so what is left (2e-9 waves of 0.356) is all the reference does not explain.

## 2026-12-25: RayCrafter's MTF scored against the exact MTF of Zemax's own rays, behind guards (#265)
**Decision:** (the operator's, a verdict-rule change) where its guards hold, a field's MTF is scored against the overlap integral of the pupil Zemax saved (ray directions, OPD, apertures; `from_zemax/exact_mtf.py`), not Zemax's Huygens or FFT MTF; the row shows how far those are from it (`pages/mtf_reference.py`). Guards: flat image, no ray lost, no ideal lens off the axis, the saved apertures agree with every ray and the Wavefront Map, the OPD's slope gives the rays (1 % of the RMS spot, or of the Airy radius), counting every ray the same moves it by at most 0.005, not far from focus, converged to 0.0005. Used at every field where they hold, matching or not. No tolerance changed; the cutoff and Optiland's column are as before.
**Why:** Zemax's own MTFs are up to 0.02 from its own rays' (review on #265). The limits' reasons are beside them in the code; none looks at RayCrafter. Off the axis with an ideal lens it is not used (raycrafter #510). Rejected: using it only where a row did not match (picks verdicts).

## 2026-12-25: Two false Fails of the comparison: an off-axis parabola's side, a flat stop's Seidel row (#319, #320)
**Decision:** (1) where Zemax's object heights are above the axis, RayCrafter's own wavefront and vignetting sweeps are run with each object point put above it (`from_raycrafter/sweep_side.py` turns over the angle `swung_to_angle` is given). (2) Zemax's Seidel rows of flat `Standard` surfaces with air on both sides are left out of the pairing, only if zero in every term. No tolerance changed.
**Why:** RayCrafter sweeps object points downwards only and takes no negative angle. Rejected: a mirrored copy of the design (another file for each fold), and `Bench.zernike` at each height (it gives nothing for a cut pupil). RayCrafter itself lists no row for a flat surface in air. A design with no ideal lens now names its Seidel rows without "Ideal-lens design" and has no repeated sums row.

## 2026-12-25: Black boxes sampled wider, and one command for the Zemax PC (raycrafter #575)
**Decision:** SL50-2P2, Cousa (both bands), TL200-2P2, LSM04-BB and LSM54-850 are sampled further (`blackbox/sampling_domain.py` has each limit and its reason); FTH100-1064 is not. Zemax's own rays near the new edges are an added step, `wide_fields`, not fields of the run. `run_zemax_session.py` works out what waits for Zemax and runs it; it replaces `run_new_boxes.py`. A new fit replaces the old one only if it passes #33's limits and is no worse within the old range.
**Why:** 91 to 100 % of each lens's own beam still passed in the last tenth of the field, so the limit was ours; on FTH100 59 % did. Extrapolating was rejected: the rays extrapolate well, where the lens cuts them does not. Fields added to the run itself would replace a good reference run, and where a lens cuts the beam Zemax's analyses against field give up (FTH100-1064). Cousa's visible band is widened with the infrared: the two are fitted together only if they have one domain.

## 2026-12-25: A Gaussian beam on a scanner is compared with the bench as saved, at rest (#303)
**Decision:** where a design made in RayCrafter sends a Gaussian beam onto a scanning mirror, its wavefront, PSF, Strehl ratio and MTF come from the bench as saved, at the scan position at rest (`scan_configurations.scanning_fields_at_rest`), not from the bench with its scanners stopped. An afocal bench's Strehl ratio, the Zernike terms and the f-number stay with the stopped bench.
**Why:** stopping the scanners makes RayCrafter cut the beam at its 1/e^2 radius; the bench as saved, like the exported file, launches it to 1.5 radii and lets the apertures cut it. Shown without any MTF: Zemax's Wavefront Map and RayCrafter's light the same 1389 nodes on the bench as saved, and 592 differ with the scanners stopped. No verdict or tolerance moved. The three exceptions: the afocal sweep swings field 0, which is not at rest; RayCrafter gives no Zernike terms for a cut beam; the f-number is a definition either way.

## 2026-12-25: A second Zemax session by name; what decides out of focus (raycrafter #588, #558)
**Decision:** `run_zemax_session.py <design> ...` does only what is waiting for the designs named. On
`immersion_object_under_coverslip` the planar Huygens integral and the stop moved to the lens decide; Zemax's Auto on the
file as exported is recorded and not judged. `send_light_back_tilted` is at its own best focus, not the other design's.
**Why:** the first session (the black boxes) may still be waiting and must neither be repeated nor started by this one. Auto
sums on the sphere of an exit pupil 1.4 mm from the image, the very fault #558 is about. At the other design's image plane
the tilted one would be 1.8 mm out of focus, and its Strehl ratio and MTF would test little.

## 2026-12-25: The off-axis Strehl guard (c) accepts Zemax's planar Huygens sum (#275)
**Decision:** guard (c) holds if Zemax's PSF is given back by the sum over the reference sphere or over a plane, at the same limits; the reference stays the sphere's converged value.
**Why:** Zemax's Auto setting may sum over a plane (#288); the guard checks that wave, directions and units were read right, and either sum does. Guard (a) was deliberately not widened to cut pupils: an aperture 0.5 % too small at 4 degrees puts no ray on the wrong side, yet moves the Strehl ratio by 0.0053.

## 2026-12-25: `wide_fields` is not a step of the Zemax run any more
**Decision:** `wide_fields` stays in the black boxes' settings, read by `sample_blackbox.py` alone; the step of
`make_zemax_reference.py` is gone, and nothing waits for it.
**Why:** it failed for all five boxes: a ray at a field beyond the file's own has a normalised field above 1, which is
refused. The sampling widens the largest field first and traces the same fields already. Rejected: widening in the run
too, as the results of a run are of the vendor's file as it is.
**Supersedes:** in part, 2026-12-25: Black boxes sampled wider, and one command for the Zemax PC (raycrafter #575).

## 2026-12-26: Five black boxes fitted again, one polynomial order higher (raycrafter #575)
**Decision:** the new fits of SL50-2P2, Cousa, TL200-2P2, LSM04-BB and LSM54-850 replace the old ones, over the whole of each new range. They use `--transfer-order 8` (Cousa 12), one above the automatic choice. For every fit the clipping polynomial is now of order 7 (was 4), with the edge of the domain labelled as the sampled rays around it (`edge_rays`).
**Why:** the automatic orders passed #33's limits but were up to 2.3 times worse (RMS) than the old fits inside the old range. One order higher is 3 to 10 times better there. A higher clipping order alone passed stray rays in the corners of the domain, where few rays are sampled. The orders were chosen on the same test rays the errors are quoted from; the margins are far larger than such a choice can explain.

## 2026-12-26: Whole tolerance builds are compared one by one; Zemax's tolerancer only on one axis (raycrafter #257)
**Decision:** stage B gives Zemax 40 of RayCrafter's own Monte Carlo builds, two shimmed gaps and a return path as files written from the geometry (`build_files.py`), and compares chief rays as well as RMS and refocus. Zemax's own tolerancer is asked for one sensitivity table, one lens, one field on the axis, the image distance as compensator.
**Why:** builds that agree one by one need no comparison of statistics; Zemax's Monte Carlo draws, criterion and mean over fields differ from RayCrafter's, so a difference there would say nothing. A tilt that hardly moves the RMS moves the chief ray by micrometres. RayCrafter's tilt of the source adds to each field's angles, not one turn of the whole source: a Partial of 2.4 µm is predicted on scan lens D and shown, not worked round.

## 2026-12-26: A tilted source needs no allowance; MTF at Zemax's printed frequencies; cubes (raycrafter #257, #440, #592)
**Decision:** (1) a tolerance build with a tilted source is compared like the others; the predictions stay as written before Zemax's run. (2) Where Zemax's own FFT or Huygens MTF is the reference, RayCrafter's is worked out at the frequencies Zemax printed. (3) A cube that turns the light is judged by its place in Zemax's global frames (`cube_pass_check`), as well as by its light; `cube_turns_*` and `cube_return_*` get a layout run as `fold_*` do.
(4) Where RayCrafter's curve ends while its diffraction limit is still above 0.01, no cutoff is compared.
**Why:** (1) RayCrafter now turns the source as one body, and its chief rays are Zemax's to 2.4e-13 mm (2.4 µm before). (2) Its curve now has points where it bends, and a straight line between two of Zemax's points there would be scored as a difference. (3) A cube turned to the wrong side changes no spot and no light, and half widths too large change no light: only the global frames and Zemax's own outline show them. (4) Far from focus its curve now ends at a few percent of the cutoff; read as the cutoff, that is 97 % off (today only at fields whose diffraction rows are not scored).
**Supersedes:** in part, 2026-12-26: Whole tolerance builds are compared one by one (the Partial predicted on scan lens D).

## 2026-12-26: Footprints where an aperture stops light: the rays that get through, one by one (raycrafter #592)
**Decision:** at a surface where some rim rays are stopped, at it or before it, both programs' limits and rim rays are those that get through it; a ray that only one program stops fails the row. The limits each program prints stay as a row of their own, a different definition, scored unless the same rays match and Zemax's limits lie within RayCrafter's. No tolerance changed.
**Why:** RayCrafter's limits are of every ray that arrives (its docstring), Zemax's leave out each ray stopped anywhere in the system, also behind the surface: a fine trace of the rays that reach the image gives its printed numbers at all eight surfaces concerned. A round rim never avoided this: the front faces of four objectives failed for it (10 rows, now Match), as did the two cubes (8 rows). The rim rays that only one program gets to a front face are ones it finds no aim for; none gets through in either.
**Supersedes:** in part, the two entries of 2026-12-13 on the dry objective (its front-lens footprint left as Fail).

## 2026-12-26: Review of the pin move to 8cec5499: the MTF far from focus (raycrafter #440)
**Decision:** (1) where RayCrafter's own curve ends long before the cutoff it is asked for its MTF at all of Zemax's frequencies, not only up to that end, and no number there is a Fail. (2) The page says where no cutoff is compared, and why. (3) How far Zemax's own MTF is off is taken at Zemax's frequencies. (4) A mirror with no aperture in Zemax's file is a Fail.
**Why:** (1) up to its end, a field was compared at 8 of 299 frequencies. (3) Read between Zemax's points where RayCrafter's now lie closest, a straight line was counted as Zemax's error (0.016 for 0.002 on the f/5 sphere).

## 2026-12-27: Light that leaves parallel is compared with Zemax's afocal run; an unmade Zemax number has no verdict (raycrafter #596)
**Decision:** for a design made in Zemax whose light leaves parallel, RayCrafter's RMS wavefront and Strehl ratio are compared with Zemax's run of the same file with Afocal Image Space ticked, never with the file as saved. Where Zemax has not made the number, the row says that it waits for Zemax and is not counted. On `double_pass_relay_1300nm` the row "Wavefront, PSF and Strehl" was a Fail, as RayCrafter gave nothing: its RMS wavefront is now scored, and its Strehl ratio waits, with the prediction written before the run.
**Why:** RayCrafter measures from a plane, as Zemax does only with that setting; in the file as saved Zemax takes a sphere about an image 500 mm on. RayCrafter's number alone is no evidence for a Match, and it is no longer missing, so it is not a Fail.

## 2026-12-27: f-number and Zernike rows that differ by definition are shown, not counted
**Decision:** where the f-number row does not match, `zemax_beam.py` works RayCrafter's definition (focal length over the light that gets through) out from Zemax's own output. If that gives RayCrafter's number within 0.01 %, the f-number is "different definition", and the focal length and the like-for-like f-number are counted in rows of their own. The Zernike terms of a Gaussian beam likewise, Zemax's terms taken over to RayCrafter's circle (evaluation #303).
**Tolerance:** a beam cut by apertures may leave up to 1 % (a Partial), counted in the like-for-like row, and only as a width too small by less than one step: RayCrafter finds an edge that is not round in steps of 1/100 of the beam's radius. With its 36 lines of 201 places, Zemax's rays give RayCrafter's f-number to 1e-13 on `send_light_back_tilted` (0.14 % left) and `cube_return_pass_tilted_mirror` (0.07 %).
**Not set aside:** `rectangular_aperture_and_block`: that step leaves 1.08 %, a Fail like for like, so its row stays counted until RayCrafter finds the edge more finely.
**Supersedes:** in part, 2026-12-03: f-number against Zemax's Working F/# ("Kept as a Fail").

## 2026-12-27: Review of the pin move to 8cdfa915 and of the rows set aside by definition
**Decision:** (1) At Zemax's Wavefront Map nodes, RayCrafter's phase is measured from a plane where RayCrafter says the light leaves collimated, also at a field whose own rays do not look it. (2) A Gaussian beam's width counts as shown only if Zemax's ray fans, not just its rings, get through within it. (3) `progress.py` reads Zemax's rays, or the history would count as Fails what the page sets aside; rescored. (4) A page may not record a cause for a row that matches (a test). (5) Parallel light is run in Zemax in every configuration (`own_fields_afocal_configurations`).
**Why:** (1) `oap_stop_filled_collimating` at 0.5 mm was 363 waves from Zemax's map at its nodes, so the nodes counted as not found and the whole map was compared with a converged RMS: Partial. From a plane the two agree at all 2386 nodes to 1.2e-6 waves, and the RMS is 11.3588 in both: a Match by the existing rule. (2) The rings are 0.1 of the pupil apart, the fans 0.02.

## 2026-12-27: The allowance for a coarse edge of a cut beam is dropped (pin b489e0ef)
**Decision:** a like-for-like f-number must match within 0.01 % for a cut beam too, or nothing is set aside: the step of 1/100 of the beam's radius is no longer allowed for. `parabolic_scan_engine_catalogue` is no longer written by `scanner_catalogue_designs.py`.
**Why:** RayCrafter finds the edge between two rays since raycrafter 20accdff, so the step's error is gone. RayCrafter's example of the scan engine has got a scan lens and turns the light the other way; written again it would no longer be the file Zemax ran.
**Supersedes:** 2026-12-27, "f-number and Zernike rows that differ by definition are shown, not counted": its tolerance and "Not set aside".

## 2026-12-27: The Diesel2p and a tissue phantom's emitter as designs; Huygens sums over a plane for the Diesel2p
**Decision:** `diesel2p` (RayCrafter's instrument at its defaults) and two `tissue_emitter_*` benches are designs made in RayCrafter, with RayCrafter's numbers written down before any Zemax run. The Diesel2p's first run asks for a planar Huygens integral (`huygens_integral: ForcePlanar`) instead of Zemax's Auto.
**Why:** the Diesel2p's exit pupil is 0.79 mm from the image, as its stop is the source plane, 100 mm in front of the first galvo. Where the exit pupil was 1.4 mm away Auto summed over that small sphere and was wrong out of focus (raycrafter #558). Moving the stop onto the galvo was rejected: the file would no longer be what RayCrafter writes.
**Also:** Zemax is asked to say whether it took the telecentric object space from the file, which no run had asked before.

## 2026-12-27: Rays of a telecentric cone differ by definition; the tissue's top surface is compared
**Decision:** on the two `tissue_emitter_*` designs the rays one by one, the ray fans and the RMS spot against focus are shown as a different definition, each with a counted row of RayCrafter's rays launched at Zemax's angles, which must match or nothing is set aside. The tissue's top, a surface of the file only, is compared with what the project says it must be, and so is the object's depth.
**Why:** RayCrafter fills the cone evenly in the sine of the angle, Zemax in the tangent: a plain trace started evenly in the tangent gives all 1278 of Zemax's rays that get through to 4e-11 mm. Skipping the surface would have hidden a wrong one.
**Also:** a match of the like-for-like row is not enough: the rays it launches must also give RayCrafter's own numbers when spread evenly in the sine, and the same rays must get through, or a fault of one analysis would pass for the spread. The Diesel2p's MTF at rest stays Partial: the programs sum the light from different places and neither is exact (raycrafter #601).

## 2026-12-27: The LSM54-1050 is sampled to 24 degrees, past its sister lens's fall-off
**Decision:** the new black box is sampled to 24 degrees, a 6 mm beam radius and 0.75 to 1.20 um; one session (`run_zemax_session.py LSM54-1050`) does the samples and the reference run. The predictions and the pass are in its `zemax_analyses.md`, written before the run.
**Why:** the LSM54-850, alike in every length of the vendor's file but the working distance, passes all of its 6 mm beam to 17 degrees and 57 % at 20.5; 21 degrees holds only half of the fall-off. Too wide costs a minute and can be cut down without Zemax; too narrow costs a second session.

## 2026-12-27: The LSM54-1050's fit keeps its full range; its file's optics are the LSM54-850's
**Decision:** the fit is used to 24 degrees, with no ray left out and no tolerance changed. Both lenses keep a page.
**Why:** it passes every limit of evaluation #33, the drop-off included. On the rays both runs have, Zemax's directions through the two boxes are equal to the last digit; the files differ in the image plane (0.124 mm) and the wavelengths. The page and RayCrafter's catalogue note say so.
**Also:** the shares the LSM54-850 passes, in the entry above, are a little high (54 %, not 57, at 20.5 degrees): the samples' angles are spread evenly in the angle, not in its tangent.

## 2026-12-28: Remote focusing as three designs, one for each position of the mirror
**Decision:** RayCrafter's example "Remote focusing" (raycrafter #603) is `remote_focusing`, and the same bench with its mirror at 0.6 and 0.8 mm is `remote_focusing_mirror_0p60mm` and `_0p80mm`. The predictions are in the first one's `zemax_analyses.md`, written before any run.
**Why:** RayCrafter writes a Zemax configuration only for each scan position. Adding the mirror's gap to the exported file by hand would make it a file RayCrafter does not write, and `export_zmx --check` refuses that.
**Also:** Zemax's Huygens PSF is asked for at the smallest spot and at the least RMS wavefront, over the exit pupil's sphere and over a plane, with the existing step `huygens_defocus`.

## 2026-12-28: Replaced Zemax runs are left to the git history
**Decision:** the replaced runs in `superseded/` are removed from `main` (commit ce244c057 has them), but for the few a test, a page's number or a probe's note needs; each of those has a `WHY_KEPT.md`. From now on a run that git has whole is replaced in place; one it does not have, or if git cannot be asked, is set aside as before.
**Why:** they were 2.9 GB of a 5.1 GB checkout, and no verdict reads them. Rewriting the history was rejected: the runs must stay retrievable.
**Also:** an old export stays in `superseded/` until its new run is compared: that folder is what says that a design waits for Zemax. A mark in the export's record was rejected, as the waiting design's tests also read the old run.
**Supersedes:** 2026-12-03, "Zemax batch 2", its last paragraph; 2026-12-25, "`--only` sets a step's earlier output aside", for a committed output.

## 2026-12-28: TWINKLE excitation's chief rays stay a Fail; rows that show why are not counted
**Decision:** on `twinkle_excitation` the two chief-ray rows stay Fail and the RMS wavefront Partial. After them, under a heading that says it is not the file as authored, the same rows with RayCrafter's objective and image moved sideways by what Zemax's `surfaces.csv` gives (1.148 mm), the wavefront also with Zemax's phase rule: "another view", not counted. #425 becomes a cause of kind `file`; the wavefront row names #510.
**Why:** the step and the plate's -0.37 mm are in the authors' file and the import leaves them out. That is another system, not another definition of where a ray lands. "Different definition", first proposed in PR #357, was rejected: its like-for-like rows are of an adjusted system, whose matches do not replace a failure. That RayCrafter keeps the parts on one line on purpose (raycrafter #425) says why it differs, not that it traces the file.
**Evidence:** a separate trace in Zemax's own surface frames gives the 1.138 um at all 20 angles, -10 and +10 included. For the wavefront, the phase alone leaves 0.0005 waves from -8 to +8 degrees and 0.0017 at +10, the move alone 0.0024, both 2e-5 and 0.00025; at +-10 degrees Zemax's 64 x 64 map has 144 lit points, and placing such a grid elsewhere moves its RMS by up to 0.0006.
**Supersedes:** 2026-12-24, "twinkle_excitation ... cites raycrafter #425 and #510": its cause for the row.

## 2026-12-28: RayCrafter's instruments as designs, at their defaults
**Decision:** `twinkle` and three of the remote focusing microscopes (raycrafter #606, #605) are the instruments as the menu gives them, their scan included; a moved mirror is a design of its own, as for `remote_focusing`. RayCrafter's numbers are in each design's `predictions.json`, written before any run and refused afterwards.
**Why:** the pages must say what a user gets. Scanners at rest would have been quicker to run but are not the default. Uncoated, unpolarised files say nothing of the light left, so that is not compared.
**A glass or a fault:** E-FKH1 is used at 0.92 um and its formula ends at 0.7 um. Zemax's own index of every glass goes into a plain trace of the file; if that gives Zemax's numbers, the glass explains the difference. No tolerance is widened for it.
**Also:** RayCrafter's example "Remote focusing" has a Gaussian beam since 0b3a81ad; the three designs made from it keep the evenly bright beam that Zemax was run on, and their script now sets it.

## 2026-12-28: Zemax run of the seven instrument designs (raycrafter #605, #606)
**Decision:** the output is committed as Zemax wrote it. On the six remote focusing designs every prediction held, none changed and no limit moved. Zemax refused `twinkle` (E-FKH1 at 0.92 um), so that design is one Fail row with Zemax's message (`zemax_refusal.py`), taken from `run.log`, which git ignores.
**Why:** a file Zemax does not open is a fault of the export for a user, whatever the reason; a row for each number never computed would count one refusal many times.

## 2026-12-28: A scanned Gaussian beam's rays also come from the bench as saved
**Decision:** the rays at the image, the spot, the ray fans and the share of rays let through of a Gaussian beam on a scanner are compared with the bench as saved, at the scan position at rest (`Comparison.ray_field`), as the wavefront, PSF, Strehl ratio and MTF already were (2026-12-25, #303). Light that leaves parallel keeps the stopped bench.
**Why:** the stopped bench cuts the beam at its 1/e^2 radius (127 of 331 rays), which neither the file nor RayCrafter's scan does; it gave three false Fails on each remote focusing design. Shown apart from this: configuration 5, at rest on the bench as saved, pairs all 331 rays. `scan_system_SL50_TL200_Cousa` is the one older design it touches; no verdict of it moved.

## 2026-12-29: Two LSM54-850 back to back; the Diesel2p's run with an even beam is kept; Twinkle exported again (pin 77055fa0)
**Decision:** the pair RayCrafter's relay search holds up to its user (raycrafter #608) is a design, with evenly lit beams and its source plane at the first mirror. Its placeholders have the vendor's own plane beside the lens, the mount's thread (`PLANE_BEFORE_LENS_MM`). The Diesel2p's first run stays in `superseded/`, with its project.
**Why:** RayCrafter writes a stop that the beams do not fill as an opening and has the beams turn about the source plane: with that 100 mm in front, as in the search's project, the file's beams at 6.5 and 13 degrees missed the opening. The vendor's Reverse file is 53.0 mm long where the lens is 48.3; Zemax's own rays through it show that the 4.7 mm are air behind it (`turned_round_check.py`). `diesel2p_wave_check.py` needs the old run: it is the evidence for raycrafter #601, which a Gaussian beam does not show.

## 2026-12-29: Zemax run of Twinkle, the Diesel2p with a Gaussian beam and the pair of LSM54-850
**Decision:** the output is committed as Zemax wrote it; no limit and no verdict rule changed. The pair's Strehl ratio with one focus for all angles, which Zemax was not asked for, is worked out from its own rays (`scan_lens_pair_check.py`) and shown, not counted. The Diesel2p's Zernike row stays a Fail, its cause of kind definition.
**Why:** a plain trace fitted over each program's circle gives both programs' Zernike terms to 1e-5 waves, so the circle is the whole difference. But the like-for-like row reads Zemax's 37 printed terms, which leave out up to 0.022 waves here, and is 0.0023 off, not a match. Reading Zemax's own wavefront inside the circle instead would settle it; that changes how a verdict is reached, so it was left for a decision.
**Also:** the pair's rays are listed 0.663 mm behind the image. That is Zemax's exit pupil, where every afocal trace ends, not a plane in the wrong place.

## 2026-12-29: The like-for-like Zernike row of a Gaussian beam is read from Zemax's Wavefront Map
**Decision:** Zemax's terms inside RayCrafter's circle are fitted to its own wavefront (the map's points in the circle, 37 terms), no longer to the sum of its 37 printed terms. Limits are unchanged. The map is used only where it is the printed terms' wavefront to within Zemax's printed "Maximum fit error"; otherwise the printed terms are used, as before.
**Why:** the printed terms leave part of the wavefront out. Expected beforehand: within 1e-4 waves for the Diesel2p, the other eight still a match. Found: 1.8e-6 (was 0.0023), the others 9e-6 to 2.7e-5 (were 5e-6 to 1.6e-4). The method's error on a plain trace of the Diesel2p, whose terms are known, is 1.5e-6 with 37 terms and 1.6e-4 with 21. Off the axis the map's columns have another spacing, and the check refuses it.
**Supersedes:** in the entry above, that the Diesel2p's Zernike row stays a Fail. It is now a different definition, with a match like for like.

## 2026-12-30: A beam expander's two black boxes are sampled and fitted one at a time
**Decision:** the GBE02-B's input and output groups each get a surrogate. The sampler takes one box at a time out of the maker's file, in memory (`box_groups` in the settings), and checks that it still sends the same rays. The maker's whole file, in both its configurations, is the check of the two together.
**Why:** the focus ring changes the gap between the groups (raycrafter #628). One fit of the whole expander would hold one setting of it only.

## 2026-12-31: The Olympus 40x run with a rectangular array finished, and is the reference (#294)
**Decision:** the run of `objective_olympus_lumplfln40xw` that ended on 2026-12-30 (`RectArray`, no failed step) replaces the one of 2026-12-22. Its Fail, Zemax's aborted RMS analyses, is gone. "RMS wavefront against field" goes too: it was scored from the field scan only where RMSField cannot run. No verdict rule changed; the pin stays f5b170a9.
**Why:** the file is the same one, and Zemax now gives the whole curve (0.27434 waves at 0.33 mm, RayCrafter 0.27433). The new curve is not scored: object-height designs are compared field by field.
**Supersedes:** in the entries of 2026-12-24, that `RectArray` hangs Zemax on this file. It takes about 3.5 hours a step, and days for RMS spot against focus; a later run skips all four for that reason.

## 2027-01-01: The Avocado objective: two black boxes sampled as one lens, to 14 degrees
**Decision:** the new design `designs/blackbox/Avocado/` gets one surrogate for both its boxes (`boxes_as_one`). For the sampling only, the stop between them is moved in front, in memory, and the script checks that the same rays come out. Where each ray crosses the stop inside is recorded, so that its edge is applied exactly later. Sampled to 14 degrees, 3.5 times the file's own field (Rob: wide, so as not to sample again).
**Why:** nothing between the boxes is moved in this file, so two surrogates, as for a beam expander, would only add their errors; the second would also have to cover a beam 34 mm across at steep angles. Fitting the stop's edge with the lens's rims would blur it, as the clipping polynomial is not exact at an edge.

## 2027-01-01: The Avocado is scored on the same rays in both programs; rows that only differ in filling are set aside
**Decision:** for a lens with its stop inside (`boxes_as_one`), RayCrafter's light is also sent in along Zemax's own rays (`blackbox/same_rays.py`) and scored. A row of each program's own numbers becomes "different definition" only if it is a match there, the rays' position, slope and path are too, and RayCrafter's own spots are those of the filling described to 2 % (`pages/same_rays_rows.py`). Slopes are tested on rays whose entry is known (the stop's edge, and rays held out of the fit), as the other entries are solved from slopes. What is left of those spots, 1.1 % from RayCrafter's 65-point grid on a trimmed beam, is a scored row (Partial). No tolerance changed.
**Why:** Zemax spaces rays evenly over the stop inside and re-centres each beam on it; RayCrafter spaces them over a round beam at the front that turns about one point. That gave 3 Fails (RMS spot 11.6 %) on a lens that agrees to 2e-7 mm. Rejected: leaving the Fails with a note (makes a good model look bad).
**Also:** a surrogate's edge may put up to 2 % of a sampled beam's rays on the wrong side, and none in a whole beam (`RIM_LIMIT_PERCENT`; each wide field and the held-out rays too); a limit of none failed on rays within 0.006 mm of the edge.
**Pin:** moved from f5b170a9 to dev b74faa9e (the Avocado in the catalogue, work shared between cores). Every design re-run; no verdict moved and every export is current. The Avocado's MTF row stays Partial, cause #263, checked from Zemax's own rays.
