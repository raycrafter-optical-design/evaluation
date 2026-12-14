# evaluation

This repo supports RayCrafter and forms a high level integration test to validate how well do [Optiland](https://github.com/optiland/optiland) (and
[RayCrafter](https://github.com/raycrafter-optical-design/raycrafter)) reproduce Zemax OpticStudio results.
We ultimately want Optiland to reproduce Zemax and have RayCrafter use Optiland as its engine and thereby inherit the accuracy.
In practice, at least during early dev, RayCrafter may have some fixes that Optiland has not incorporated yet.
Further, RayCrafter may make certain design choices that could cause its results to deviate from Optiland for valid reasons.

## Things to develop and/or work on
1. The model [evaluation site](https://raycrafter-optical-design.github.io/evaluation/) shows shortcomings vs Zemax. Some of these are listed as [Issues that need filing upstream](https://github.com/raycrafter-optical-design/evaluation/issues?q=is%3Aissue+state%3Aopen+label%3AUpstream). These need to be worked though. i.e. File issues or PRs upstream. Then the issue number or PR in the comment that issue. Then we can close them as they get fixed.
2. Other issues need fixes in RayCrafter.
3. Are the analyses we have done on those models even the best ones? Can we make the website better and improve visual comparison between the two
3. There is milestone looking into [developing objectives that go a little beyond paraxial](https://github.com/raycrafter-optical-design/evaluation/issues/35). That needs work and that work eventually needs validation with Zemax.
4. There is a milestone looking into [how to get Black Boxes into OptiLand/RayCrafter](https://github.com/raycrafter-optical-design/evaluation/issues/26). That needs to worked on via Zemax then validated using the Zemax BlackBox. e.g. can we get the Cousa Blackbox into OptiLand?


### Final outcome
We aim to make improvements to Optiland and RayCrafter and eliminate the gap between them Zemax.

---

## Tested designs
One folder per design, one generated HTML summary per design, and a landing page that lists them.
The [evaluation site with the results lives here](https://raycrafter-optical-design.github.io/evaluation/).

Designs are of three kinds, in three folders:

- `designs/from_zemax/<name>/`: made in Zemax. Can Optiland, and RayCrafter, read the `.ZMX` and
  give what Zemax gives?
- `designs/from_raycrafter/<name>/`: made in RayCrafter (a `.raycrafter` project). Does the `.zmx`
  RayCrafter exports give, in Zemax, what RayCrafter says it should?
- `designs/blackbox/<lens>/`: a vendor's black-box lens, which Zemax traces without showing what is
  inside. Does the surrogate fitted to it give what Zemax gives? (evaluation #26)

### What a verdict means (evaluation #160)

Each quantity has a scale **S**, the smallest difference that matters (one you could measure in the
lab, or that would change which design you pick), with its reason in `evaluation_tools/pages/tolerances.py`.
S is the depth of focus (wavelength / NA squared) for focus and axial positions, the Airy radius
(0.61 wavelength / NA) for ray positions, 10 % for an RMS spot, 1 % for focal length and f-number,
0.01 waves (or 1 % of Zemax's value, if larger) for RMS wavefront, 0.05 for the Strehl ratio and 0.03
for the MTF; the NA is from Zemax's working f-number (real rays, image space), the wavelength
is the primary one. Every other quantity keeps its earlier limit as
both S and its numerical precision. One scale serves RayCrafter, Optiland and the surrogates.

- **Match**: the difference is within S/100, or within the earlier match limit (numerical
  precision), or it is fully explained by a verified Zemax approximation (route c: the linear
  pupil-mapping MTF rows of `pages/linear_mapping.py`, where forcing RayCrafter onto Zemax's
  shortcut brings it within the match limit, #141). Those rows are tagged *Zemax shortcut*.
- **Partial**: within S. **Fail**: beyond S.
- **Zemax unsure**: Zemax's own two methods (FFT and Huygens MTF; Huygens PSF, wavefront map and
  FFT PSF Strehl numbers) differ by more than S for that row, so Zemax cannot referee it. It
  replaces Partial and Fail there, with its own colour, and is counted apart.
- **can be improved**: a small tag on any row beyond the earlier match limit that is not a Zemax
  shortcut (linked to its issue where known). The scoreboard and landing page count it per
  column: `1080 / 54 / 2 (59 can be improved, 7 Zemax unsure)`.
- **Drift guard**: on each pin move the scoreboard and landing page list rows whose difference grew
  more than twice since the previous stored result (`drift.py`, from the git history of `verdict_rows.json`).
- Zemax's Physical Optics Propagation is an opt-in third method for the unsure MTF rows
  (`"pop"` in `zemax_analyses.json`, `RUN_ZEMAX.md`); it is stored and shown, not scored. The first run (2026-12-06, `log.md`) could not referee any
  of the three: `python -m evaluation_tools.pop_comparison <design folders>` rebuilds its numbers and plots.

The Optiland problems found along the way, with reproductions and their upstream reports, are in
[`upstream/`](upstream/). That folder is about Optiland alone.


## Layout

This is the only description of the layout; `CLAUDE.md` holds the rules and points here.

```
lightbox.js                click-to-enlarge for every figure (loaded by every page)
index.html, style.css      landing page (generated: four tiles and the summary graphs) and the shared style
progress/                  progress_normalised.png, progress_totals.png: the landing page's graphs; by_design/<design>.png: one per
                           design, on its page (2026_RayCrafter/track_progress.py writes them)
designs/<kind>/index.html  each kind's section page (generated); upstream/index.html: upstream issues page
failures/                  index.html: "Failures by cause" (generated), figs/: its figures, tabs.js: its tool tabs
log.md                     decision log: what was decided and why
upstream/
  optiland_issues_found.md every Optiland problem found: symptom, cause, repro, upstream link
  upstream_issues.json     where each of those stands upstream (read by the pages)
  upstream_status.json     each problem's status (unfiled, filed, accepted, merged) for upstream/index.html
  sort.js                  sorts the unfiled rows of upstream/index.html
  repro_*.py               short stand-alone reproductions, one per problem, run against the pinned Optiland
  patches/                 diffs for upstream pull requests: <name>.master.patch (with tests) and <name>.0.6.3.patch
  sf_glasses/              the patch of the SF5, SF10 and SF11 fix (issue 17; open upstream)
  zemax_evidence/          files as OpticStudio saved them, for the ZMX writer problems

zemax_evidence/
  raycrafter_124_4f_scan/  Zemax's output that closed raycrafter #124 (afocal grid distortion),
                           kept from the retired zemax_interop/ folder; not a design, not run

evaluation_tools/
  designs.py               where designs are, by kind
  versions.py              the Optiland and RayCrafter versions that made a result
  raycrafter_label.py      how pages name that RayCrafter: release tag (v0.0.10) or dev commit
  plot_style.py            one colour and marker per program (Zemax red, RayCrafter blue, Optiland amber) on every plot
  refraction.py            undoing a refraction: a ray's direction before a surface, from Zemax's after it
  build_summary.py         builds every page, the landing page and the redirects
  failure_causes.py        the quantity and the cause of each partial or fail row, read from its note (rules and their test)
  failures_plots.py        the figures of failures/index.html (pages/failures_page.py builds the page)
  drift.py                 the drift guard: rows whose difference grew more than twice since the previous
                           pin, from the git history of verdict_rows.json (which build_summary writes)
  pop_mtf.py               the MTF of Zemax's Physical Optics Propagation, from the stored irradiance
                           (shown in "Zemax against itself", not scored)
  pop_comparison.py        checks a design's POP result (round pupil, sampling, the rays' cutoff), compares its
                           MTF with RayCrafter's and Zemax's two, writes raycrafter_analysis/pop/ (json, plots)
  scoreboard.py            prints the landing page's counts and every row that does not match
  note_length.py           finds text blocks on a page longer than 400 visible characters (outside <details>);
                           run by tests/test_unit/test_note_length.py over every committed page
  prose_check.py           checks a design's hand-written text against its numbers (a number no table or
                           analysis file holds; a closed issue called open); run by tests/test_unit/test_design_prose.py,
                           with its exceptions (each with a reason) in tests/test_unit/prose_number_exceptions.json
  grid_distortion_plot.py  Zemax's grid distortion and RayCrafter's on one figure, and their difference (not scored, #176)
  image_simulation_figure.py  a chessboard imaged by RayCrafter and by Zemax (three ways), side by side (not scored, #176)
  mtf_plot.py              Zemax's FFT and Huygens MTF curves over RayCrafter's MTF plot, the band between them
                           shaded and its width against the fail limit in the legend
  strehl_plot.py           Strehl ratio against field with each of Zemax's own numbers (Huygens PSF, Wavefront Map,
                           FFT PSF peak), the band between them, and RayCrafter's; drawn only where they differ
                           by more than the fail limit
  psf_plot.py              RayCrafter's PSF against Zemax's Huygens PSF: a section along y through each peak, scaled to
                           it, with the peak's offset and width; shown, not scored
  zemax_spread.py          where Zemax's own two MTFs (and Strehl numbers) differ, and where RayCrafter sits against
                           the band: the numbers the plots, notes and the page box use (no verdicts, no tolerances)
  reference_guard.py       pre-commit hook: Zemax reference output is only ever added to
  from_zemax/              designs made in Zemax:
    load_system.py           Zemax file to Optiland, with the local Optiland patches
    zemax_text.py            fixes to the .ZMX text before Optiland reads it
    analyze_zmx.py           generic Optiland analysis; analyze_smod45.py is SMOD4.5's own
    analyze_raycrafter.py    RayCrafter's numbers for a design with a raycrafter.json (SMOD4.5's bespoke page;
                             RayCrafter does the calculating); any other design is skipped with a message
    optiland_output.py, export_3d.py, draw_layout.py, digitise_svg.py   output and figures
    make_zemax_reference.py  runs Zemax, by a person on the Zemax PC (RUN_ZEMAX.md says how)
    duplicate_fields.py      which fields a file repeats (skipped in every analysis)
    image_height_angles.py   the beam angle of a field given as a real image height (RayCrafter's chief
                             ray lands there), and RayCrafter's rays at Zemax's pupil points at that angle
    zemax_settings.py        what that run does for each design
    zemax_light_guide.py     that run's direct trace of a light guide's ray set (`light_guide_rays` in the settings;
                             numpy only, as the Zemax PC has no scipy)
    zemax_pop.py             the opt-in Physical Optics Propagation step (`"pop"` in zemax_analyses.json, #160)
    zemax_image_simulation.py  the opt-in chessboard step (`"image_simulation"`, #176): Geometric Image Analysis, Image Simulation
    zemax_archive.py         that run's opening of a vendor archive (.zar) or loose download (.zmx, .ZBB, .ZDA): black boxes placed (and, for a bench with a black box, spliced into its export)
    zar_file.py              a vendor archive read without Zemax (its LZW), for Optiland
    zemax_glass.py           that run's glass index tables and ignored surfaces
    zemax_windows.py         that run's analysis windows and the files they become
    zemax_rays.py            that run's ray traces and numbers of one field or configuration
    zemax_footprint.py       that run's Footprint Diagram text and rim rays at the surfaces a design names
    zemax_evaluation_plane.py  that run's dummy surface at an evaluation plane: the system cut off there, or analysed there (raycrafter #245)
    zemax_inserted_surfaces.py  lenses inserted behind a black box before the run (a box in a system, evaluation #34)
    zemax_replaced_glass.py  a glass of the vendor's file replaced by a model glass before the run (Cousa's SEAWATER by water)
    save_zemax_layouts.py    pictures of Zemax's layout (3D, or 2D for a black box), by a person on the Zemax PC
    zemax_reference.py       reads that run
    huygens_trust.py         whether a Huygens MTF's grid (window, frequency step) is fine enough to score (#86)
    pupil_share.py           the share of a hexapolar pupil that gets through, with the range its
                             rings allow (evaluation #59)
    compare_optiland.py, compare_raycrafter.py   each tool against that run
    raycrafter_rays_focus.py  Zemax's saved rays and RMS-spot-against-focus curves paired with RayCrafter's, for
                             compare_raycrafter.compare_fields (black boxes too): each field's `rays_by_ray` and
                             `through_focus`, and each other wavelength's `rays_by_ray` (evaluation #180)
    black_box_splice.py      the vendor's box put into an exported .zmx in place of its placeholder, before
                             Zemax loads it (stdlib only; the Zemax PC has no RayCrafter)
    psf_sections.py          RayCrafter's PSF on Zemax's Huygens pixel grid, field by field, for psf_plot.py
    compare_optiland_wavefront.py, compare_optiland_afocal.py   Optiland's wavefront, PSF and
                             MTF, and its plane reference against Zemax's afocal image space
  from_raycrafter/         designs made in RayCrafter:
    export_zmx.py            writes the .zmx (or --check)
    export_record.py         ties the .zmx to its .raycrafter; also a pre-commit hook
    black_box_export.py      a bench with a vendor's black box (last on the bench): RayCrafter exports what is
                             in front of it, three flat surfaces stand in the box's place (cousa_with_*_scan_engine)
    compare_zemax.py         RayCrafter against our Zemax run of the export
    light_guide_designs.py   the four light-guide designs (fibre end onto a detector), built with RayCrafter's
                             Bench: their .raycrafter, ray set and zemax_analyses.json (run it to rebuild them)
    light_guide_rays.py      a light guide's ray set (Sobol, 2**18 rays) made from the definition of the source,
                             and read with numpy only
    light_guide_throughput.py  a fibre end's throughput onto a detector: RayCrafter's Light delivered against a
                             count of the ray set Zemax traced, and the same rays through RayCrafter's own optic
                             (raycrafter #330)
    cut_beam.py              the same for a stopped-down beam, whose rays cannot be paired, and
                             RayCrafter's autofocus or Collimate run again
    folds.py                 what fold mirrors change: Zemax's surfaces along a straight path
    blocked_rays.py          pairing the rays where apertures stop some of them
    image_rays.py            RayCrafter's rays against Zemax's one by one (`pair_ray_differences`) and its RMS spot against
                             focus at Zemax's offsets (`through_focus_against_curve`): shared with from_zemax/ and blackbox/
    spot_convergence.py      RayCrafter's own rays summed finely, to explain spot differences, and
                             launched at Zemax's own pupil points where rays are stopped (#231); and the ray fans
                             traced at Zemax's own pupil points (#111)
    strehl_evidence.py       RayCrafter's Strehl ratio on Zemax's Huygens pixel grid, and the evidence
                             where Zemax's Huygens PSF disagrees with its own wavefront map (#84)
    opd_probe.py             RayCrafter's per-ray phase against Zemax's OPD in its two Paraxial OPD
                             modes: the ideal-lens probe (raycrafter #217)
    mtf_cutoff.py            where Zemax's MTF ends, if its table shows it
    footprint_comparison.py  RayCrafter's Bench.footprint_diagram against Zemax's Footprint Diagram (raycrafter #238)
    evaluation_plane_placement.py  which Zemax surface and gap an evaluation plane z is in (checked against the settings by a test)
    evaluation_plane_comparison.py RayCrafter at its evaluation plane against Zemax's two systems there (raycrafter #245)
    overlays.py              units and axis limits of Zemax's points on RayCrafter's plots
    wavefront_map_fit.py     RayCrafter's own wavefront map fitted (piston and tilt over the pupil) as Zemax's
                             Wavefront Map is, for the rows that compare the two (raycrafter #243)
    wavefront_map_nodes.py   RayCrafter traced at the nodes of a coarse Zemax Wavefront Map, compared node by node (raycrafter #235)
  blackbox/                black box lenses (evaluation #26)
    probe_blackbox.py        on the Zemax PC: what OpticStudio's API gives through a vendor's box
                             (`--transmission`: only what Zemax says of its loss, raycrafter #289)
    transmission_probe.py    the `--transmission` steps: polarised and unpolarised intensity through the box, with controls
    reference_overlap.py     two Zemax runs of a lens compared at the field they share (Cousa_wide_field against Cousa at 3 deg)
    pupil.py                 a file's entrance pupil: a diameter, or Float By Stop Size (Cousa)
    sample_blackbox.py       on the Zemax PC: rays through the forward boxes, for fitting (#31); Cousa in two bands, 0.40 to 1.30 um, to 7 deg
    ray_transfer.py          the surrogate: ray-transfer and clipping polynomials (#29)
    surrogate_file.py        the surrogate file, written and read (#30); format in FORMAT.md
    fit_blackbox.py          fits the samples (merging band runs), writes the surrogate file, reports the error and PASS or FAIL
    optiland_import.py       the surrogate as a surface of a pure Optiland system (#32)
    surrogate_system.py      our Zemax run's system rebuilt in Optiland, the surrogate on the box (#33)
    compare_zemax.py         that system against our Zemax run, as compare_optiland does for a file
    raycrafter_bench.py      the same design built in RayCrafter from parts, as a user would: the box
                             from its Whitebox catalogue, lenses and a cover glass behind it, Zemax's beam and
                             image plane (the evaluation plane where the image is nearer than RayCrafter allows)
    raycrafter_comparison.py that bench against our Zemax run (compare_raycrafter's rows and figures), RayCrafter's
                             layout at Zemax's scale, and the check that RayCrafter's surrogate is the validated one
                           (vendor files, samples and surrogates are in the git-ignored blackbox_files/)
  pages/                   downloads.py (the download buttons on a design's page, #154), comparison.py (verdicts from tolerances), zemax_run.py (verdict rows
                           against our own Zemax run: Optiland's), zemax_run_raycrafter.py (RayCrafter's),
                           zemax_run_ray_rows.py (RayCrafter's rays ray by ray and RMS spot against focus, designs made in Zemax and black boxes),
                           zemax_run_cases.py (rows only some
                           designs have), zemax_run_page.py (those rows as tables, with the
                           plots, as a page's block), rows.py, tolerances.py, bespoke_page.py, generic_page.py,
                           blackbox_page.py (a black-box lens's page),
                           diffraction_rows.py (MTF rows against Zemax's Huygens MTF where its pupil mapping is uneven, #86,
                           and "not comparable" where Zemax's two MTF methods weight the pupil differently;
                           Strehl rows where its Huygens PSF disagrees with its wavefront map, #84),
                           opd_probe_rows.py (the ideal-lens probe's rows),
                           footprint_section.py (the footprint diagram's rows and figures),
                           evaluation_plane_section.py (the evaluation plane's rows),
                           raycrafter_curved.py (RayCrafter failing on a curved image),
                           psf_caption.py (the words under RayCrafter's PSF figure, and the link from Optiland's),
                           concise.py (the <!--more--> marker: short visible prose, the rest collapsed as "More detail"),
                           raycrafter_page.py (the page and its verdict assembly), raycrafter_rows.py and
                           raycrafter_image_rows.py (its rows: ray, light and glass; spot, wavefront, MTF), raycrafter_sections.py, cut_beam_rows.py, light_guide_rows.py (a light guide's rows, loss table and method text),
                           row_links.py (each verdict row's label links to the plot or table it comes from),
                           working_conditions.py (Zemax's NA and wavelength for the scales S that depend on them),
                           verdict_tags.py (the "can be improved" and "Zemax shortcut" tags on a row),
                           zemax_spread.py (the "Zemax disagrees with itself" box under a page's lede, its section
                           "Zemax against itself", the extra sentence in the MTF, Strehl and RMS wavefront rows' notes
                           and the landing page's one-line note; verdicts and tolerances untouched),
                           zemax_pop_section.py (its part for Zemax's Physical Optics Propagation MTF, from pop_mtf.json),
                           landing.py (table rows), home_page.py, section_pages.py, site_frame.py,
                           upstream_page.py, redirects.py, upstream_links.py,
                           design_layout.py (moves a page's layout section to its top),
                           page_wrapper.html

designs/from_zemax/<name>/
  *.ZMX, *.ZDA             the design exactly as exported by Zemax
  design.json              name, description, wavelengths, summary status (feeds the landing page)
  comparison.json          rows of the Zemax-vs-Optiland verdict table, with tolerances
  zemax_analyses.md        the Zemax analyses this design needs, why, and which tool each one tests
  zemax_analyses.json      the same as settings, read by make_zemax_reference.py
  Zemax_reference_output/  our own Zemax run: what Optiland and RayCrafter must match;
                           ground truth, never edited
  Authors_reference_output/ Zemax output that came with the design; ground truth, never edited
  optiland_analysis/       our best attempt with Optiland: png, csv, json, glb (README.md lists them)
  raycrafter.json          how the design is set up for RayCrafter, each adjustment with a reason
  raycrafter_analysis/     RayCrafter's numbers, with the versions used (README.md lists them)
  HTML_summary/            template.html (the design's own text) and the generated index.html

designs/from_raycrafter/<name>/   (designs/from_raycrafter/README.md has more)
  <name>.raycrafter        the design, as saved by RayCrafter
  <name>.zmx               what RayCrafter exported; written by export_zmx.py, never by hand
  zmx_export.json          fingerprints of both files and the RayCrafter commit (generated)
  design.json, zemax_analyses.md/.json   as above; the settings also say what Zemax should read
  Zemax_reference_output/  what Zemax gives for that .zmx; ground truth, never edited
  superseded/              older exports, each with the Zemax output that belongs to it
  Zemax_layouts/           Zemax's 3D layout as pictures (save_zemax_layouts.py); every view of a
                           folded design, the side and oblique views of a straight one;
                           a black box's 2D layout (cross_section.png), shown first on its page
  raycrafter_layout.png    folded designs: RayCrafter's picture of the same
  thorlabs_file/           clipped_negative_lens only: Zemax on the vendor's file of the lens
  raycrafter_analysis/     RayCrafter against that output (README.md lists the files)
  HTML_summary/index.html  generated page

designs/blackbox/<lens>/   (a vendor's black-box lens, e.g. Thorlabs SL50-2P2, or a system built
                           round one, e.g. LSM54-850-in-system: design.json's black_box names the
                           box, whose archive and surrogate it uses)
  vendor/                  the vendor's archive (.zar) or loose files (.zmx, .ZBB, .ZDA); git-ignored,
                           never committed: where to download them is zar_source or zbb_source
  zemax_analyses.md/.json  as above; zar names the archive and zmx the lens file inside it (a loose
                           download: zmx, zbb, zda are the files, vendor_sha256 their SHA-256);
                           inserted_surfaces, the lenses added behind the box; replaced_glass, a
                           glass of the vendor's file replaced by script
  Zemax_reference_output/  Zemax through the vendor's box; ground truth, never edited
                           (a second reference set of the same box, e.g. `Cousa_wide_field`, is its own
                           folder with only zemax_analyses.*, naming `../Cousa/vendor/`: no page)
  optiland_analysis/       the surrogate in Optiland against that output (README.md lists the files)
  <lens>.raycrafter        the bench built in RayCrafter from parts (the page's download; written by
                           raycrafter_comparison.py, or `--bench-only` to write just it)
  raycrafter_analysis/     the design built in RayCrafter from parts against that output (README.md lists the files)
  design.json, HTML_summary/  as above (the page is pages/blackbox_page.py's); design.json's
                           raycrafter_lenses lists the catalogue lenses behind the box, for RayCrafter;
                           raycrafter_coverslip and raycrafter_image_medium, its cover glass and the
                           medium behind it

designs/SMOD4.5/, designs/twinkle_excitation/
                           redirects only: the designs' old addresses, linked from Optiland's
                           issues (pages/redirects.py). Add no others.
```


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
uv run python -m evaluation_tools.scoreboard                   # counts and non-matching rows, as text
python3 -m http.server                                         # preview at http://localhost:8000
```

The generated HTML is committed, so Pages needs no build step.


## RayCrafter here

RayCrafter does all its own calculating: this repository calls it and repeats none of it. It is
pinned to one commit in `pyproject.toml`, and every result records the commit and version. Pages say
"the release on PyPI" when that version is a clean release tag (v0.0.10), else they name the commit
of the development branch (`dev`).

- **To evaluate a newer RayCrafter:** change the commit in `pyproject.toml`, run `uv sync --extra
  dev`, re-run `analyze_raycrafter` and `build_summary`, and commit it all together.
- **To try a local, unfinished RayCrafter:** `uv run --with-editable ../raycrafter python -m
  evaluation_tools.from_zemax.analyze_raycrafter designs/from_zemax/SMOD4.5`. The result then says whether the
  checkout had uncommitted changes. Do not commit such results.

Every design made in Zemax has been run in Zemax by `make_zemax_reference.py` and compared with both tools.

## Contributing

The rules for people and coding agents alike are in [`CLAUDE.md`](CLAUDE.md); read it first.
In short:

- **Setup:** the two commands at the top of "Run", then `uv run pre-commit install`.
- **Branches.** There is only `main`, and it is what the site shows. Small changes (a typo, a
  page's text, a link) go straight onto `main`. Anything larger, and any change to how verdicts
  are reached, goes on a short-lived branch with a pull request into `main`; the branch is
  deleted once merged.
- **Review.** CI runs on every pull request. A large or significant change (above all, one to how
  verdicts are reached) is also reviewed by the other person or a fresh coding-agent session, when
  the human asks; agents suggest it. `CLAUDE.md` ("Review") has the details.
- **Before committing:** `uv run pre-commit run --all-files` and `uv run pytest`.
- **Zemax** is run by a person, with `make_zemax_reference.py` (see `CLAUDE.md`, "Running Zemax").
  Its output is never edited; a pre-commit hook refuses changes to it.
- **Decisions** someone might later ask "why?" about go in `log.md`. Work in progress is tracked
  in GitHub issues, with a short handoff comment at the end of substantial work.
- **Reports to Optiland** and other projects are filed by the human coder. Draft them in the issue that
  tracks the problem.
