# evaluation

How well do [Optiland](https://github.com/optiland/optiland) and
[RayCrafter](https://github.com/raycrafter-optical-design/raycrafter) reproduce Zemax OpticStudio?
One folder per design, one generated HTML summary per design, and a landing page that lists them.
The pages are served by GitHub Pages from the repository root.

Designs are of two kinds, in two folders:

- `designs/from_zemax/<name>/`: made in Zemax. Can Optiland, and RayCrafter, read the `.ZMX` and
  give what Zemax gives?
- `designs/from_raycrafter/<name>/`: made in RayCrafter (a `.raycrafter` project). Does the `.zmx`
  RayCrafter exports give, in Zemax, what RayCrafter says it should?

```
designs/from_zemax/<name>/
  *.ZMX, *.ZDA             the design as exported by Zemax
  design.json              name, summary, wavelengths (feeds the landing page)
  comparison.json          rows of the Zemax-vs-Optiland verdict table, with tolerances
  zemax_analyses.md/.json  which Zemax analyses the design needs, and their settings
  Zemax_reference_output/  what Optiland and RayCrafter must match: our own Zemax run, made the
                           same way for every design (README inside)
  Authors_reference_output/ Zemax output that came with the design (README inside)
  optiland_analysis/       our best attempt with Optiland: png, csv, json, glb (README inside)
  raycrafter.json          how the design is set up for RayCrafter, where it is run
  raycrafter_analysis/     RayCrafter's numbers (README inside)
  HTML_summary/            template.html (design-specific text) and generated index.html

designs/from_raycrafter/<name>/
  <name>.raycrafter        the design, as saved by RayCrafter
  <name>.zmx               what RayCrafter exported (written by export_zmx.py, never by hand)
  zmx_export.json          ties the two together, so that neither changes unnoticed
  zemax_analyses.md/.json  which Zemax analyses the design needs, and their settings
  Zemax_reference_output/  what Zemax gives for that .zmx (a person runs Zemax)
  HTML_summary/            generated page

evaluation_tools/
  from_zemax/              analysis code for designs made in Zemax
  pages/                   page-building code
  designs.py, versions.py, build_summary.py
```

Designs made in Zemax: `SMOD4.5` (bespoke analysis against Zemax plots) and the four TWINKLE
two-photon microscope files (`twinkle_excitation`, `twinkle_scan_lens`, `twinkle_tube_lens`,
`twinkle_collection`, from
[BrainCOGS/Microscope](https://github.com/BrainCOGS/Microscope/tree/main/zemax)), which use the
generic analysis. Their Zemax reference is the semi-diameters stored in the `.ZMX` plus the plots the
authors supplied. `design.json` has `"analysis": "generic"` for these.

## Run

```
export UV_PROJECT_ENVIRONMENT=~/uv_venvs/evaluation_mac   # venv outside Dropbox
uv sync --extra dev
uv run python -m evaluation_tools.from_zemax.analyze_smod45 designs/from_zemax/SMOD4.5   # about 2 minutes
uv run python -m evaluation_tools.from_zemax.analyze_zmx designs/from_zemax/twinkle_collection   # generic analysis, 1 to 3 minutes
uv run python -m evaluation_tools.from_zemax.analyze_raycrafter designs/from_zemax/SMOD4.5   # RayCrafter, a few seconds
uv run python -m evaluation_tools.from_zemax.compare_optiland designs/from_zemax/twinkle_scan_lens     # against our own Zemax run
uv run python -m evaluation_tools.from_zemax.compare_raycrafter designs/from_zemax/twinkle_scan_lens
uv run python -m evaluation_tools.from_raycrafter.compare_zemax   # designs made in RayCrafter
uv run python -m evaluation_tools.from_raycrafter.export_zmx            # .zmx of designs made in RayCrafter
uv run python -m evaluation_tools.from_raycrafter.export_zmx --check    # only check that they are current
uv run python -m evaluation_tools.build_summary                # all pages
python3 -m http.server                                         # preview at http://localhost:8000
```

The generated HTML is committed, so Pages needs no build step. See `CLAUDE.md` for conventions and
`optiland_issues_found.md` for the Optiland problems found so far.

## RayCrafter here

RayCrafter does all its own calculating: this repository calls it and repeats none of it. It is
pinned to one commit in `pyproject.toml`, and every result records the commit. What is tested is the
development branch (`dev`), not the release on PyPI.

- **To evaluate a newer RayCrafter:** change the commit in `pyproject.toml`, run `uv sync --extra
  dev`, re-run `analyze_raycrafter` and `build_summary`, and commit it all together.
- **To try a local, unfinished RayCrafter:** `uv run --with-editable ../raycrafter python -m
  evaluation_tools.from_zemax.analyze_raycrafter designs/from_zemax/SMOD4.5`. The result then says whether the
  checkout had uncommitted changes. Do not commit such results.

Every design made in Zemax has been run in Zemax by `make_zemax_reference.py` and compared with both tools.

## Visit the site
The [evaluation site lives here](https://raycrafter-optical-design.github.io/evaluation/)
