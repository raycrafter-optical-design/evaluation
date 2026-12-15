# evaluation: instructions for coding agents (and humans)

This repository holds the evidence for how well Optiland, and then RayCrafter, reproduce Zemax
OpticStudio, one optical design at a time. It is a support repository for RayCrafter. The code
is written mainly by coding agents, but it must be readable and maintainable by people who use
little or no AI. The generated HTML summaries are served by GitHub Pages from the repo root.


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
- **Filing workflow for Optiland (and other outside projects).** The agent prepares everything;
  the human coder reviews, edits and sends it. In order:
  1. **Search upstream first, and again just before handing over.** Open and closed issues and
     PRs, with the search terms in part 2 of the evaluation issue, and check that `main` has not
     moved (fetch it). Someone may have filed or fixed it since the report was written. If so,
     stop and say what was found. Never skip the search because it is blocked (see below).
  2. **Draft the issue text** in the upstream project's own template (read
     `.github/ISSUE_TEMPLATE/` on its `main`): short, with a stand-alone repro, for the human
     to copy, paste and lightly edit. **Write it as a `.md` file on the human's Desktop**, with
     the template's checklist boxes ticked (tick only what is true: the search done, the
     latest release checked on PyPI, the repro run). If a PR is planned, the issue says that a
     PR is ready. The human files the issue and gives you its number.
  3. **Then create the PR branch in our fork** (`raycrafter-optical-design/<project>`; the
     local clone is `2026_RayCrafter/optiland`, remotes `origin` = fork, `upstream`): a branch
     off the project's current default branch (Optiland's is `master`), **named with the
     upstream issue number** (e.g. `fix/zemax-small-parm-1360`), with the diff and test, one
     commit that names the issue (`Fixes #N`), the test run on the branch, and ruff clean.
     Push the branch to our fork only. Open nothing upstream.
  4. **You draft the whole PR; you wrote the code.** Write the title and the complete body to
     the project's `PULL_REQUEST_TEMPLATE.md`, and **tick its checklist boxes yourself**,
     including "I have read the entire diff" and the AI-assistance box with the tool name. Hand
     over GitHub's PR form already filled in, so the human only checks it and presses create.
     **The form must be a PR into the upstream project, never into our fork:** the compare link
     is on the upstream repository with our fork's branch as head,
     `https://github.com/optiland/optiland/compare/master...raycrafter-optical-design:optiland:<branch>?expand=1&title=...&body=...`
     (URL-encoded; open it in the browser). A link of the form
     `github.com/raycrafter-optical-design/optiland/compare/...` opens a PR from our branch into
     our own `master`, which is wrong (this went wrong once). Use `expand=1`, not
     `quick_pull=1`: with `quick_pull=1` GitHub ignores `body` on a one-commit branch and
     fills the form from the commit message and the empty template (2026-12-14). Never hand
     over the empty
     template, or leave boxes or text for the human to fill in.
     Tick only what you did and ran: do any missing check first, and leave a box unticked, with
     the reason, only if it cannot be done. Say briefly what each tick rests on.
  5. **The human checks and sends** the PR (they may edit it in the form first), then gives you
     its number. Then add the issue and PR links to the evaluation issue (a comment, and the
     "Read this first" box), to `upstream/optiland_issues_found.md` and to the evaluation
     website's page for the problem, so that it shows as filed, and give the evaluation issue the
     `Issue/PR filed` label (it marks every problem with an upstream issue or PR, ours or another
     user's, so they can be found on GitHub).
  **If an upstream search or fetch is blocked** (a denied `gh` or `git` command, or the
  permission classifier), do not work round it and do not guess that nothing exists. Say which
  command was denied, quote the denial text, and ask the human to approve the command or run the
  search themselves and give you the result. On 2026-12-06 `gh search issues` and `gh api` against
  `optiland/optiland` and a `git clone` of it were denied (the classifier gave "Undermining
  Oversight" for the clone, and no reason for the `gh` calls), while `gh issue view` on this repo,
  `git fetch upstream` in an existing clone and `git push` to our fork were allowed. The cause
  was not found. A permission rule for read-only `gh search` and `gh api` calls on the upstream
  repo would stop it recurring.
- **Every distinct Optiland problem has an evaluation issue labelled `Upstream`, and that issue
  is ready for the human coder to act on without reading anything else.** Put a box at the top,
  headed "Read this first", before any history. It has five numbered parts, always in this order:
  1. *What happened*, in two or three sentences.
  2. *What to file, and where*: a new Optiland issue, a comment on an existing one (name the
     issue and give search terms to find it), or a PR. Always give the search terms and say
     that the human coder searches upstream (open and closed issues and PRs) for a duplicate
     before filing. For a PR: the exact diff against the pinned version and against `main`
     (`upstream/patches/<name>.master.patch` and `<name>.<pinned version>.patch`, each checked
     with `git apply --check` / `patch -p1`), the commit of `main` it was made against, the
     test that fails without it and passes with it, and the PR title and body. If a PR is not
     appropriate (cause not located, or the fix is the maintainers' choice), say so. Before
     handing over, check that `main` has not moved past it (fetch it: a PR may have been
     merged since).
  3. *Ready to paste*: the title and body, complete (or "nothing to file" with the upstream link).
  4. *Reproduction*: a minimal stand-alone `upstream/repro_*.py` that needs only Optiland, with its
     output on the pinned version and on `main`, and with the diff applied where there is one.
  5. *Affects*: the evaluation designs and rows it touches (the verdict labels), and what
     RayCrafter does about it (the raycrafter issue or the `optiland_fix.md` entry).
  Update an existing issue rather than opening a duplicate, and keep `upstream/optiland_issues_found.md`
  in step: one entry per problem, with the issue link. Re-run every repro from scratch before the
  issue is handed over (the output in the box must be what the script prints).
- If we find an issue in Optiland (or other upstreams) that has a fairly easy clear fix, flag it as
  a PR in part 2 and prepare the diff and test (in a scratch copy of Optiland, never in the
  evaluation's own code). Do not file it: the human coder does, after the check described below.
- **Preparing Zemax files** (tilts, pickups, configurations, unfolding) is done here
  (`from_zemax/load_system.prepare_zmx`) until RayCrafter needs it; then it moves there and is deleted here.


# Failures must be prominent

These pages exist to show where Optiland and RayCrafter fall short of Zemax. **A failure is never
hidden, worked round or left to the reader to piece together.**

- **Compare the file as authored.** If a tool cannot represent something in it, run it anyway,
  score the difference, and show the **Fail** rows and plots first. If the tool refuses the file,
  that is a Fail row with its message.
- **An adjusted system is extra, never a substitute.** A comparison on a simplified or altered file
  (an image made flat, a mirror unfolded, a lens widened, equivalent beams) tests the rest of the
  tool. It comes after the as-authored result, says that it is not the file as authored, and its
  matches do not replace the failures.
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
  **A black-box page puts RayCrafter first**, in this order:
  1. Near the top, the 2D layout plots from Zemax and from RayCrafter, one above the other, at
     the same scale. People look at these first and care most about them. Zemax's picture is
     a whole page: `pages/crop_layout.py` crops its blank rows at build time into
     `HTML_summary/cross_section_cropped.png` (never edit `Zemax_layouts/`); all columns are kept
     so z matches RayCrafter's plot. RayCrafter's ray diagrams are drawn by `ray_diagram.py`,
     coloured by angle for a one-wavelength scan.
  2. RayCrafter's comparison with Zemax (its rows and stats).
  3. After that, Optiland's comparison: the surrogate in Optiland, and the Fail row for the
     vendor's file as authored. Black boxes are new, and few will expect them to work in
     Optiland.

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
  `*_reference_output/` folder; adding files, and moves into `superseded/`, are allowed. Only when
  a person has deliberately re-run Zemax over an existing output may it be skipped
  (`SKIP=reference-output-unchanged git commit`), with the reason in the commit message.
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
- **Generated HTML is committed.** After changing analysis output or the template, run
  `build_summary.py` and commit the result. CI does not build anything.
- **Optiland** is pinned to the same minor version as RayCrafter. Local patches to Optiland live
  only in `from_zemax/load_system.py`, each with a comment linking the upstream issue. Every problem found
  goes in `upstream/optiland_issues_found.md`, with a stand-alone `upstream/repro_*.py` for every
  problem (see "Who files reports").
- **Always use the latest RayCrafter.** It is a moving target, so results from an older version
  are of little use. Before running or publishing any RayCrafter analysis, move the pin in
  `pyproject.toml` to the latest commit of the branch RayCrafter is developed on (currently
  `dev`; check `git log origin/dev`), not only when something breaks.
- **A newer RayCrafter** means a new commit in `pyproject.toml`, re-run analyses and rebuilt
  pages, committed together. Never commit results made from an unpinned checkout.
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
  `superseded/` (named by commit). The design has no verdict until a person has run Zemax on the
  new file.
- **The `.zmx` must not drift from its `.raycrafter`.** Run `export_zmx.py` after changing either the
  design or the RayCrafter pin. pytest, a pre-commit hook and `make_zemax_reference.py` check it.
- **RayCrafter** is run on a design only where it can load it, and is compared with
  `Zemax_reference_output/`. Only designs that largely work in Optiland are worth processing.
- The page style matches the original Artifacts (IBM Plex, teal accent, white figure plates,
  light and dark), not the RayCrafter docs site.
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

- **Branches.** There is only `main`, and GitHub Pages serves it, so whatever is on `main` is
  published. There is no `dev` branch: nothing is released from here, so it would only make the
  site lag. Small changes (a typo, a page's wording, a link, a log entry) go straight onto
  `main` and may be pushed without asking. Anything larger goes on a short-lived branch, named
  for what it does, with a pull request into `main`; delete the branch once it is merged. Always
  use a branch and pull request for a change listed under "Review" below.
- **Before committing**, run `uv run pre-commit run --all-files` and `uv run pytest`.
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
- **Every Optiland (or other outside) report is still checked before the human coder files it.** Someone who did not
  write it runs the reproduction from scratch, against the released Optiland, and checks that it
  shows what the report says. A wrong report costs us credibility upstream.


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
