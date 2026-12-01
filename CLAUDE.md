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
  in `optiland_issues_found.md`. RayCrafter's `optiland_fix.md` lists only what RayCrafter works
  around, and links here.
- **Rob always files reports upstream** (Optiland or any other project: issues, pull requests
  and comments). Agents search for existing reports and draft the text, but never post it.
- If we find an issue in Optiland (or other upstreams) that has a fairly easy clear fix, you may
  flag as such and suggest we file a PR. Do not act on this until a plan is confirmed.
- **Preparing Zemax files** (tilts, pickups, configurations, unfolding) is done here
  (`from_zemax/load_system.prepare_zmx`) until RayCrafter needs it; then it moves there and is deleted here.


# Two kinds of design

Which folder a design is in says what it is evidence for.

- **`designs/from_zemax/<name>/`: made in Zemax.** A `.ZMX` exported by Zemax. Optiland, and
  RayCrafter where it can load the file, must read it and give what Zemax gives.
- **`designs/from_raycrafter/<name>/`: made in RayCrafter.** A `.raycrafter` project. RayCrafter
  must export it as a `.zmx` that Zemax traces to the numbers RayCrafter gives. A person runs
  Zemax (see "Running Zemax"), as reloading the export in RayCrafter or Optiland proves little.
  `from_raycrafter/compare_zemax.py` compares, `pages/raycrafter_page.py` writes the page.


# Layout

```
index.html, style.css      landing page (generated) and the shared style
evaluation_tools/
  designs.py               where designs are, by kind
  versions.py              the Optiland and RayCrafter versions that made a result
  build_summary.py         builds every page, the landing page and the redirects
  from_zemax/              code for designs made in Zemax: load_system.py (Zemax file to Optiland,
                           and the patches), zemax_text.py, analyze_smod45.py, analyze_zmx.py,
                           analyze_raycrafter.py, optiland_output.py, export_3d.py,
                           make_zemax_reference.py (runs Zemax; RUN_ZEMAX.md says how),
                           zemax_reference.py (reads that run), compare_optiland.py and
                           compare_raycrafter.py (each tool against it)
                           zemax_settings.py (what that run does for each design)
  from_raycrafter/         export_zmx.py (writes the .zmx, or --check), export_record.py (ties it to
                           its .raycrafter), compare_zemax.py (RayCrafter against our Zemax run)
  pages/                   comparison.py (verdicts), zemax_run.py (verdicts and plots against our
                           own Zemax run, the same for every design), bespoke_page.py, generic_page.py, raycrafter_page.py, landing.py,
                           redirects.py, upstream_links.py
  repro_*.py               short reproductions of Optiland problems, for upstream reports

designs/from_zemax/<name>/
  *.ZMX, *.ZDA             the design exactly as exported by Zemax
  design.json              name, description, wavelengths, summary status (feeds the landing page)
  zemax_analyses.md        the Zemax analyses this design needs, why, and which tool each one tests
  zemax_analyses.json      the same as settings, read by from_zemax/make_zemax_reference.py
  Zemax_reference_output/  our own Zemax run (make_zemax_reference.py): what Optiland and RayCrafter
                           must match; ground truth; never edit
  Authors_reference_output/ Zemax output that came with the design; also ground truth; never edit
  raycrafter.json          how the design is set up for RayCrafter, each adjustment with a reason
  raycrafter_analysis/     RayCrafter's numbers, with the versions used; README.md lists the files
  optiland_analysis/       our best attempt to match it: png, csv, json, glb, with a README.md
  HTML_summary/index.html  generated page for this design

designs/from_raycrafter/<name>/
  <name>.raycrafter        the design, as saved by RayCrafter
  design.json              as above
  <name>.zmx               what RayCrafter exported; never edit, write it with export_zmx.py
  zmx_export.json          fingerprints of both files, and the RayCrafter commit (generated)
  zemax_analyses.md, .json as above; the settings also say what Zemax should read in the file
  superseded/              older exports with the Zemax output that belongs to them
  Zemax_reference_output/  what Zemax gives for that exported .zmx; ground truth; never edit
  raycrafter_analysis/     RayCrafter against that output (compare_zemax.py); README.md lists files
  HTML_summary/index.html  generated page for this design
```

Each address under `designs/<name>/HTML_summary/` is a redirect to the new place
(`pages/redirects.py`), as other projects' issues link to the old addresses.


# Rules

- **Zemax reference files are ground truth.** Never edit or regenerate them. Values read off a
  plot (digitised) are labelled as such wherever they are shown.
- **Tables, charts and chips come from files** in `optiland_analysis/`, `raycrafter_analysis/`
  or the `*_reference_output/` folders. Do not type results into them. Explanatory prose in a design's
  `template.html` may quote numbers; re-check them when the analysis is re-run. Status chips (match / partial /
  fail) are computed by `build_summary.py` from `comparison.json` tolerances.
- **Descriptive file names** in `optiland_analysis/`, and keep its README.md listing every file.
- **Generated HTML is committed.** After changing analysis output or the template, run
  `build_summary.py` and commit the result. CI does not build anything.
- **Optiland** is pinned to the same minor version as RayCrafter. Local patches to Optiland live
  only in `from_zemax/load_system.py`, each with a comment linking the upstream issue. Every problem found
  goes in `optiland_issues_found.md`.
- **Always use the latest RayCrafter.** It is a moving target, so results from an older version
  are of little use. Before running or publishing any RayCrafter analysis, move the pin in
  `pyproject.toml` to the latest commit of the branch RayCrafter is developed on (currently
  `dev`; check `git log origin/dev`), not only when something breaks.
- **A newer RayCrafter** means a new commit in `pyproject.toml`, re-run analyses and rebuilt
  pages, committed together. Never commit results made from an unpinned checkout.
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

- Work directly on `main`. Use a branch and pull request only for risky or experimental work.
- Before committing, run `uv run pre-commit run --all-files` and `uv run pytest`.
- Use GitHub issues for substantial bugs and design questions. Reference them in commits.
- Small changes may be committed and pushed without asking. Ask Rob before creating the GitHub
  repo, changing Pages settings, adding a design, or deleting anything published (including
  Claude Artifacts).
- Expect that people may have changed files you recently worked on. Re-read a file before
  modifying it.


# Running Zemax

The Zemax numbers of every design, of both kinds, come from one script, run by a person:
`evaluation_tools/from_zemax/make_zemax_reference.py` (how: `RUN_ZEMAX.md` beside it). It does the
same for every design; what differs is in the design's `zemax_analyses.json`. Do not add analyses
by hand to a `Zemax_reference_output/`.

Before work that needs Zemax, **ask whether Zemax can be run on this machine**, as that decides
the workflow.

- **If not:** a person runs it, at present on another PC without an agent. Exchange files through
  `zemax_interop/` in the project folder above this repository (mirrored by Dropbox; its
  `README.md` explains the layout), and give a short checklist of what to read off.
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
- Ask Rob before logging a decision that he has not made or agreed to.
