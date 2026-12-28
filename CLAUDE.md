# evaluation: instructions for coding agents (and humans)

This repository holds the evidence for how well Optiland, and then RayCrafter, reproduce Zemax
OpticStudio, one optical design at a time. It is a support repository for RayCrafter. The code
is written mainly by coding agents, but it must be readable and maintainable by people who use
little or no AI. The site (the HTML summaries and their figures) is generated, not committed:
`publish_pages.py` pushes it to the `gh-pages` branch, which GitHub Pages serves.


# Who owns what

Each thing is written once, so that nothing can drift between this repository and RayCrafter.

- **RayCrafter owns the calculations.** Its numbers come from calling `raycrafter`
  (`from_zemax/analyze_raycrafter.py`), pinned to a commit in `pyproject.toml`. Never reimplement a
  RayCrafter analysis or workaround here.
- **This repository owns the evidence:** Zemax files, reference output, tolerances, verdicts and
  pages.
- **Two tools, separately:** the Optiland column is Optiland as released (plus the local patches
  needed to run it), the evidence for upstream; the RayCrafter column is what a user gets.
- **One description per problem:** what was found, with a reproduction and the upstream link, goes
  in `upstream/optiland_issues_found.md`. RayCrafter's `optiland_fix.md` lists only what RayCrafter works
  around, and links here.
- **Who files reports.** For Optiland, and any other outside project, the human coder files
  every report (issues, pull requests and comments); agents search for existing reports and draft
  the text, but never post it. In our own repos (RayCrafter and this `evaluation` repo), agents may
  file, comment on, edit and close issues and comment on PRs themselves, after searching for an
  existing one, and give the human the link.
- **Filing upstream** (an issue, PR or comment for Optiland or another outside project, its
  patches and repro, and the evaluation issue labelled `Upstream` that goes with it) follows
  `upstream/FILING.md`. Read it before doing any of that; it is not needed otherwise.
- **An `Upstream` issue is not closed when Optiland merges or releases the fix.** It is labelled
  `Fixed on main`, then `released`, and closed only once RayCrafter and this repository use that
  release without our workaround, evaluation is re-tested and the site is published
  (`upstream/FILING.md`, "After filing").
- **An issue about a difference from Zemax is labelled by what happens next:**
  - `Explore further`: the cause is not known (e.g. #275). The rows it explains name that issue
    as their cause (`"ref"` in the design's `not_working`, with kind `under investigation` in
    `failures/causes.json`); no cause is guessed.
  - `Develop solution`: the cause is known and something must change (RayCrafter, this
    repository, or a patch for Optiland, which also takes `Upstream`).
  - `Explained`: the cause is known and nothing on our side will change (a definition, or
    Zemax's own shortcut); the page says why. **Then close it.** The label and the page keep the
    record, and the rows still name it as their cause.
  - `design-question`: a decision is needed first; then `Develop solution`.

  Relabel as the issue moves on: once the cause is found, `Explore further` comes off.
- **Do not file an issue without good reason.** The aim is a shorter list. Fix a small thing in the
  change at hand, or add it to an open issue it belongs to. A very minor problem (it changes no
  verdict and no user would notice) that needs work of its own gets one issue labelled `question`
  and `minor`, with the cost of a fix: the human says whether to fix it or close it. Do not
  start work on it before that.
- **Preparing Zemax files** (tilts, pickups, configurations, unfolding) is done here
  (`from_zemax/load_system.prepare_zmx`) until RayCrafter needs it; then it moves there and is deleted here.


# Failures must be prominent

These pages exist to show where Optiland and RayCrafter fall short of Zemax. **A failure is never
hidden, worked round or left to the reader to piece together.**

- **Compare the file as authored.** If a tool cannot represent something in it, run it anyway,
  score the difference, and show the **Fail** rows and plots first. If the tool refuses the file,
  that is one Fail row with its message, and no other row: never score an older version's numbers.
- **An adjusted system is extra, never a substitute.** A comparison on a simplified or altered file
  (an image made flat, a mirror unfolded, a lens widened, equivalent beams) tests the rest of the
  tool. It comes after the as-authored result, says that it is not the file as authored, and its
  matches do not replace the failures.
- **A different definition is shown, not scored.** Where a tool defines a quantity differently
  from Zemax, the row gets "different definition" and is left out of the counts
  (`pages/definitions.py`). Only if its note says how, the same quantity is scored like for like
  and does not fail there, and a check has shown that the definition explains the whole
  difference. A bug, a refusal or an unexplained difference stays a Fail.
- **Say it where it is seen:** in the "Not working on this page" box and the page's lede, as well
  as in the tables, so that the counts on the landing page include it.
- **Example (what went wrong).** The TWINKLE scan lens file has a curved image surface, and
  RayCrafter's image was flat. The page compared RayCrafter only with a Zemax run on an image made
  flat, and showed RMS spots matching to 2e-7 %. On the file as authored the spot at 11 deg was
  22 µm in RayCrafter against 7.5 µm in Zemax, and nothing on the page showed it. One sentence
  saying the comparison used a flat image was not enough.


# Kinds of design

Which folder a design is in says what it is evidence for.

- **`designs/from_zemax/<name>/`: made in Zemax.** A `.ZMX` exported by Zemax. Optiland, and
  RayCrafter where it can load the file, must read it and give what Zemax gives.
- **`designs/from_raycrafter/<name>/`: made in RayCrafter.** A `.raycrafter` project. RayCrafter
  must export it as a `.zmx` that Zemax traces to the numbers RayCrafter gives. A person runs
  Zemax (see "Running Zemax"), as reloading the export in RayCrafter or Optiland proves little.
  `from_raycrafter/compare_zemax.py` compares, `pages/raycrafter_page.py` writes the page (rows in `raycrafter_rows.py`, `raycrafter_image_rows.py`).
- **`designs/blackbox/<lens>/`: a vendor's black-box lens** (evaluation #26). Zemax traces it
  without showing what is inside; a surrogate fitted to rays through it must give what Zemax gives.
  The vendor's archive goes in the design's git-ignored `vendor/` and is never committed.
  **A black-box page puts RayCrafter first**, and compares RayCrafter alone, in this order:
  1. Near the top, the 2D layout plots from Zemax and from RayCrafter, one above the other, at
     the same scale. People look at these first and care most about them. Zemax's picture is
     a whole page: `pages/crop_layout.py` crops its blank rows at build time into
     `HTML_summary/cross_section_cropped.png` (never edit `Zemax_layouts/`); all columns are kept
     so z matches RayCrafter's plot. RayCrafter's ray diagrams are drawn by `ray_diagram.py`,
     coloured by angle for a one-wavelength scan.
  2. RayCrafter's comparison with Zemax (its rows and stats).
  3. After that, one line, not scored: "Optiland cannot read a vendor's Zemax black box (no
     program other than Zemax can), so it is not compared." The surrogate in Optiland tested
     our ray-transfer plugin inside Optiland, not Optiland, so it is not scored at any date
     (`progress/retired.json`; evaluation #225, WP3f). `blackbox/compare_zemax.py` still runs:
     it checks the surrogate's fit against Zemax and keeps Zemax's numbers RayCrafter's rows use.

  The failures still go in the "Not working on this page" box and the lede (see "Failures must
  be prominent"). RayCrafter cannot read the vendor's file, so its side is built from parts, as a
  user would (`blackbox/raycrafter_bench.py`: the box from its "Whitebox" catalogue entry, any
  lenses behind it, Zemax's beam and image plane); anything a user could not do there is a Fail
  row, not a workaround.


# Layout

The layout of the repository and of each design's folder is described once, in `DEVELOPING.md`
("Layout"). Read it before starting work, and keep it up to date in the same commit when you
add, move or remove a file or module. In short: `designs/from_zemax/`,
`designs/from_raycrafter/` and `designs/blackbox/` hold the designs, `evaluation_tools/` the code, `upstream/` the
Optiland problems and their reproductions, and `log.md` the decisions.


# Rules

- **Zemax reference files are ground truth.** Never edit or regenerate them. Values read off a
  plot (digitised) are labelled as such wherever they are shown. A pre-commit hook
  (`reference_guard.py`) refuses a commit that modifies or deletes a file in a
  `*_reference_output/` folder. Adding files, moves into `superseded/`, and a whole run replaced by a
  new one (its `run.json` has another date or time) are allowed. For anything else done on purpose it may be
  skipped (`SKIP=reference-output-unchanged git commit`), with the reason in the commit message.
- **A replaced run is not kept twice.** Git has it (`DEVELOPING.md`, "An old Zemax run"); the scripts
  remove it from `superseded/` only if every file of it is committed. A note that names an old run gives
  its commit. The few that a test or a page still needs stay, with a `WHY_KEPT.md`.
- **Tables, charts and chips come from files** in `optiland_analysis/`, `raycrafter_analysis/`
  or the `*_reference_output/` folders. Do not type results into them. Explanatory prose in a design's
  `template.html` may quote numbers; re-check them when the analysis is re-run. Status chips (match / partial /
  fail) are computed by `build_summary.py` from `comparison.json` tolerances.
- **Descriptive file names** in `optiland_analysis/`, and keep its README.md listing every file.
- **Keep page text short.** A row note, box paragraph, lede, finding or caption is at most 3 or 4
  short sentences and 400 visible characters: what is compared, the result (key numbers only) and
  the cause in one sentence with an issue link. Derivations, secondary numbers and method go behind
  `<!--more-->` in a design's prose (`pages/concise.py`) or `DETAIL_MARK` in a generated row note
  (`pages/rows.py`), shown collapsed as "More detail"; the verdict, key numbers and cause stay
  visible. `tests/test_unit/test_note_length.py` fails on a longer block.
- **The site is generated, not committed.** The figures (drawn by the comparisons) and the pages
  (`build_summary.py`) are git-ignored. After changing analysis output or a template, commit the
  data to `main`, then run `publish_pages.py`: it builds the pages, refuses if a page links to a
  missing file, and replaces `gh-pages` with one commit (no history). Publish only from a
  checkout where the analyses were run at the pin committed. CI builds the pages for the tests
  only.
- **Optiland** is pinned to the same minor version as RayCrafter. Local patches to Optiland live
  only in `from_zemax/load_system.py`, each with a comment linking the upstream issue. Every problem found
  goes in `upstream/optiland_issues_found.md`, with a stand-alone `upstream/repro_*.py` for every
  problem (see "Who files reports").
- **Always use the latest RayCrafter.** It is a moving target, so results from an older version
  are of little use. Before running or publishing any RayCrafter analysis, move the pin in
  `pyproject.toml` to the latest commit of the branch RayCrafter is developed on (currently
  `dev`; check `git log origin/dev`), not only when something breaks.
- **A newer RayCrafter** means a new commit in `pyproject.toml` and the re-run analyses' data,
  committed together, then the site published (`publish_pages.py`). Never commit results made from an unpinned checkout.
  Re-read the prose (`lede`, `not_working`, `findings`, `template.html`) of every design whose
  verdicts moved: `tests/test_unit/test_design_prose.py` catches a stale number or a closed issue
  called open, not a changed story.
- **Adding a design made in Zemax:** make `designs/from_zemax/<name>/`, drop in the ZMX/ZDA
  (Zemax output that came with it goes in `Authors_reference_output/`), write
  `zemax_analyses.md` and `.json`, have a person run `make_zemax_reference.py`, write
  `design.json`, run
  `python -m evaluation_tools.from_zemax.analyze_zmx designs/from_zemax/<name>`, then
  `build_summary.py`.
- **A Zemax output is of one exported file.** For a design made in RayCrafter, if a newer
  RayCrafter writes a different `.zmx`, `export_zmx.py` moves the old one and its Zemax output to
  `superseded/` (named by commit) until the new export is run and compared. The design has no verdict until a person has run Zemax on the
  new file.
- **The `.zmx` must not drift from its `.raycrafter`.** Run `export_zmx.py` after changing either the
  design or the RayCrafter pin. pytest, a pre-commit hook and `make_zemax_reference.py` check it.
- **RayCrafter** is run on a design only where it can load it, and is compared with
  `Zemax_reference_output/`. Only designs that largely work in Optiland are worth processing.
- The pages use the shared RayCrafter theme (raycrafter.org/theme/theme.css, linked before
  `style.css`): EB Garamond, warm paper and sepia ink, light only, as the software and its
  documentation; figures sit on white plates. Colours go through the variables at the top of
  `style.css`, and a program's colour in a figure through `plot_style.py`.
- Files under about 1000 lines.


# Code style

- Use descriptive variable names; avoid abbreviations that a newcomer would have to guess.
- Use white space well, including blank lines between functions and between logical blocks.
- Aim for lines of at most 100 chars. Up to 120 is allowed where it helps readability.
- Every public module, class and function gets a docstring in the NumPy style.
- Add type hints to public functions and methods.
- Where the intent of a piece of code is not obvious (physics, Optiland workarounds), explain it
  in a comment. Physical units go in names or comments (`_mm`, `_um`, degrees, waves).
- Once a feature is complete, remove any dead code.


# Tests

- Run them with `uv run pytest`. `tests/test_unit` uses small synthetic data and needs no Zemax
  files. A bug fix comes with a test that would have caught the bug.


# Workflow

More than one person works here, each with their own coding agent. "The human" below means the
person you are working with in this session; they approve what needs approval.

- **Branches.** There is only `main` (and `gh-pages`, written only by `publish_pages.py`, which
  publishes a commit that is on `main`). There is no `dev` branch: nothing is released from here, so it would only make the
  site lag. Small changes (a typo, a page's wording, a link, a log entry) go straight onto
  `main` and may be pushed without asking. Anything larger goes on a short-lived branch, named
  for what it does, with a pull request into `main`; delete the branch once it is merged. Always
  use a branch and pull request for a change listed under "Review" below.
- **Before committing**, run `uv run pre-commit run --all-files` and `uv run pytest`.
  **Exception:** for a small change to a page's wording, labels or styling that touches no number,
  verdict or calculation, run pre-commit and only the tests of the pages it touches (e.g.
  `tests/test_unit/test_site_pages.py`); CI runs the rest.
- Use GitHub issues for substantial work, bugs and design questions. Reference them in commits
  and pull requests.
- **Ask the human** before merging a pull request, adding or removing a design, changing Pages
  or repository settings, or deleting anything published (including Claude Artifacts).
  Exception: a `/zemax-loop` session (the skill in `2026_RayCrafter/.claude/skills/zemax-loop/`)
  has the human's standing approval to merge pull requests into `main` once tests pass and the
  round's single review has been answered.
- **Hand off.** At the end of substantial work, post a short comment on the issue: what was
  done, what was tried and rejected (and why), what is left, and the test results. The other
  person picks up from there.
- Expect that people may have changed files you recently worked on. Re-read a file before
  modifying it, and `git pull` before starting.


# Review

Code review is not required for every pull request: it is slow and costly, and CI (lint and
tests) runs on each one. Instead, review is tied to risk, and the human decides. A review is done
by the other person, or by a fresh coding-agent session that did not write the change (e.g.
`/code-review`), and its findings are answered before the pull request is merged.

- **Suggest a review when a change is large or significant.** Do not start one yourself: tell
  the human and let them decide. Suggest it in particular for:
  - **A change to how a verdict is reached:** tolerances in `comparison.json`, the
    `pages/comparison.py`, `pages/zemax_run.py` and `pages/zemax_run_raycrafter.py` verdict code, `compare_*.py`, and the readers
    of Zemax output (`zemax_reference.py`, `zemax_text.py`). A mistake there quietly turns a fail
    into a match, or the reverse, on every page. Give each new or changed tolerance its reason.
  - **A move of the RayCrafter pin.** Review the change in the verdicts rather than the code:
    for every row that went from match to fail (or back), say why in the pull request.
- **Suggest it once.** If the human declines, go ahead without one. Fixes made in answer to a
  review do not need another review: check them yourself (tests, and a before-and-after of the
  verdicts) and say what changed in the pull request.
- **Every Optiland (or other outside) report is still checked before the human coder files it**,
  by someone who did not write it (`upstream/FILING.md`). A wrong report costs us credibility
  upstream.


# Running Zemax

The Zemax numbers of every design, of both kinds, come from one script, run by a person:
`evaluation_tools/from_zemax/make_zemax_reference.py` (how: `RUN_ZEMAX.md` beside it). It does the
same for every design; what differs is in the design's `zemax_analyses.json`. Do not add analyses
by hand to a `Zemax_reference_output/`.

Before work that needs Zemax, **ask whether Zemax can be run on this machine**, as that decides
the workflow.

- **If not:** a person runs it, at present on another PC without an agent, which sees this
  repository through Dropbox. Make the check a design here, merged into `main`, and give the one
  command to run. There is no exchange folder outside the repository.
- **Everything is scripted.** Never ask a person to read, set or save something in OpticStudio by
  hand: if a check needs a step the script lacks, add it to the script. (Pictures of the 3D layout
  are `save_zemax_layouts.py`.)
- Never say a file works in Zemax unless a person, or a run of Zemax itself, has shown it.
  Reloading a file in Optiland proves little: its reader and writer can share a mistake.
- **A new kind of Zemax analysis is first run on a design whose answer is known**, with the
  prediction written down beforehand. Only then is it used as a reference (#107). Where Zemax's
  method is itself in doubt on a design, the referee is the exact value worked out from Zemax's own
  rays there (#265, #287), never a fixed allowance for Zemax's error: that could hide a fault of
  RayCrafter's.


# Environment

- Use `uv`. The virtual environment lives **outside Dropbox**, because a venv cannot be shared
  between machines or operating systems. On the Mac, run:
  `export UV_PROJECT_ENVIRONMENT=~/uv_venvs/evaluation_mac` and then `uv sync --extra dev`.
- `uv.lock` is committed so that every developer gets the same environment.
- `rm` and `mv` are aliased to interactive versions on Rob's machines, so use `rm -f` / `mv -f`.


# Decision log (`log.md`)

`log.md` records significant decisions and why they were made. Keep it short.

- **Before starting work**, search the log for the topic, e.g. `grep -n -i -A6 "strehl" log.md`.
- **Add an entry** for a decision someone might later ask "why?" about. Do not log routine work.
- **Append only.** If a decision is reversed, add an entry saying which one it supersedes.
- **Format.** Each entry is at most about 8 lines:

  ```
  ## YYYY-MM-DD: Short title
  **Decision:** what was decided.
  **Why:** the reason, including alternatives rejected.
  **Supersedes:** (optional) the date and title of the earlier entry.
  ```
