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
