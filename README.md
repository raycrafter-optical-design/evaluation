# evaluation

How well do [Optiland](https://github.com/optiland/optiland) and
[RayCrafter](https://github.com/raycrafter-optical-design/raycrafter) reproduce Zemax OpticStudio?
One folder per design, one generated HTML summary per design, and a landing page that lists them.
The pages are served by GitHub Pages from the repository root.

```
designs/<name>/
  *.ZMX, *.ZDA             the design as exported by Zemax
  design.json              name, summary, wavelengths (feeds the landing page)
  comparison.json          rows of the Zemax-vs-Optiland verdict table, with tolerances
  Zemax_reference_output/  what Optiland and RayCrafter must match (README inside)
  optiland_analysis/       our best attempt with Optiland: png, csv, json, glb (README inside)
  raycrafter.json          how the design is set up for RayCrafter, where it is run
  raycrafter_analysis/     RayCrafter's numbers (README inside)
  HTML_summary/            template.html (design-specific text) and generated index.html
evaluation_tools/          analysis and page-building code
```

Designs: `SMOD4.5` (bespoke analysis against Zemax plots) and the four TWINKLE two-photon microscope
files (`twinkle_excitation`, `twinkle_scan_lens`, `twinkle_tube_lens`, `twinkle_collection`, from
[BrainCOGS/Microscope](https://github.com/BrainCOGS/Microscope/tree/main/zemax)), which use the
generic analysis. Their Zemax reference is the semi-diameters stored in the `.ZMX` plus the plots the
authors supplied. `design.json` has `"analysis": "generic"` for these.

## Run

```
export UV_PROJECT_ENVIRONMENT=~/uv_venvs/evaluation_mac   # venv outside Dropbox
uv sync --extra dev
uv run python -m evaluation_tools.analyze designs/SMOD4.5      # about 2 minutes (bespoke analysis)
uv run python -m evaluation_tools.analyze_zmx designs/twinkle_collection   # generic analysis, 1 to 3 minutes
uv run python -m evaluation_tools.analyze_raycrafter designs/SMOD4.5   # RayCrafter, a few seconds
uv run python -m evaluation_tools.build_summary                # all pages
python3 -m http.server                                         # preview at http://localhost:8000
```

The generated HTML is committed, so Pages needs no build step. See `CLAUDE.md` for conventions and
`optiland_issues_found.md` for the Optiland problems found so far.

## RayCrafter here

RayCrafter does all its own calculating: this repository calls it and repeats none of it. It is
pinned to one commit in `pyproject.toml`, and every result records the commit.

- **To evaluate a newer RayCrafter:** change the commit in `pyproject.toml`, run `uv sync --extra
  dev`, re-run `analyze_raycrafter` and `build_summary`, and commit it all together.
- **To try a local, unfinished RayCrafter:** `uv run --with-editable ../raycrafter python -m
  evaluation_tools.analyze_raycrafter designs/SMOD4.5`. The result then says whether the
  checkout had uncommitted changes. Do not commit such results.

Only SMOD4.5 is run so far: RayCrafter has no mirrors, so it cannot load the TWINKLE files.

## Visit the site
The [evaluation site lives here](https://raycrafter-optical-design.github.io/evaluation/)
