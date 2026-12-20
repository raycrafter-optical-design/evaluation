# evaluation

How well do [Optiland](https://github.com/optiland/optiland) and
[RayCrafter](https://github.com/raycrafter-optical-design/raycrafter) reproduce Zemax OpticStudio?
This repository answers that one optical design at a time, and publishes the results at
**[raycrafter.org/evaluation](https://raycrafter.org/evaluation/)**.

It is a high-level integration test for RayCrafter. RayCrafter uses Optiland as its ray-tracing
engine, so the aim is for Optiland to reproduce Zemax and for RayCrafter to inherit that accuracy.
In practice RayCrafter may carry fixes that Optiland has not taken up yet, and may make design
choices that give different results from Optiland for good reasons. The two are therefore
scored separately.


## What is tested

Each design has its own folder and its own page on the site. There are three kinds:

- **Made in Zemax** (`designs/from_zemax/`): can Optiland, and RayCrafter, read the `.ZMX` file
  and give what Zemax gives?
- **Made in RayCrafter** (`designs/from_raycrafter/`): does the `.zmx` that RayCrafter exports
  give, in Zemax, what RayCrafter says it should?
- **Black boxes** (`designs/blackbox/`): a vendor's lens that Zemax traces without showing what
  is inside. Does the surrogate fitted to it give what Zemax gives?

The Zemax numbers all come from our own scripted Zemax runs, which are never edited by hand.


## What a verdict means

Each quantity has a scale **S**: the smallest difference that matters, one you could measure in
the lab or that would change which design you pick (for example the depth of focus for a focus
position, or the Airy radius for a ray position). A row is a **Match** within S/100, a
**Partial** within S and a **Fail** beyond S. Where Zemax's own two methods disagree by more than
S, the row is **Zemax unsure**, as Zemax cannot referee it. Every scale, with its reason, is in
[`evaluation_tools/pages/tolerances.py`](evaluation_tools/pages/tolerances.py).


## Work in progress

1. The [site](https://raycrafter.org/evaluation/) shows where the tools fall
   short of Zemax. Problems in Optiland are drafted as
   [issues labelled Upstream](https://github.com/raycrafter-optical-design/evaluation/issues?q=is%3Aissue+state%3Aopen+label%3AUpstream),
   to be filed with Optiland and closed once fixed there. The [`upstream/`](upstream/) folder
   holds their reproductions.
2. Other problems need fixes in RayCrafter.
3. Are these the best analyses to compare? Can the site show the comparisons better?
4. [Objectives that go a little beyond paraxial](https://github.com/raycrafter-optical-design/evaluation/issues/35),
   which will need validating against Zemax.
5. [Black boxes in Optiland and RayCrafter](https://github.com/raycrafter-optical-design/evaluation/issues/26),
   validated against Zemax's own black box (can the Cousa objective be brought into Optiland?).


## Running it

```
export UV_PROJECT_ENVIRONMENT=~/uv_venvs/evaluation_mac   # keep the venv outside Dropbox
uv sync --extra dev
uv run pre-commit install                                 # once, before your first commit
uv run python -m evaluation_tools.build_summary           # rebuild every page
python3 -m http.server                                    # preview at http://localhost:8000
uv run python -m evaluation_tools.publish_pages           # publish the site (gh-pages)
```

The pages and figures are generated and not committed: `publish_pages.py` pushes them to the
`gh-pages` branch, which GitHub Pages serves, as one commit with no history. To keep a clone from
fetching that branch: `git config remote.origin.fetch '+refs/heads/main:refs/remotes/origin/main'`. RayCrafter is pinned to one
commit in `pyproject.toml`, and every result records which RayCrafter and Optiland made it.

[`DEVELOPING.md`](DEVELOPING.md) has the layout of the repository and the commands that run each
analysis. [`CLAUDE.md`](CLAUDE.md) has the rules for people and coding agents alike: read it
before contributing. Decisions, and why they were made, are in [`log.md`](log.md).
