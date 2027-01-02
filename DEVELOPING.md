# Developing the evaluation repository

How the repository is laid out and how to run it. The rules for people and coding agents alike
are in [`CLAUDE.md`](CLAUDE.md); what this repository is for is in [`README.md`](README.md).


## Layout

This is the only description of the layout: keep it up to date in the same commit when you add,
move or remove a file or module.

Everything marked "generated" below, and every figure (`figs/`, `*.png` of an analysis), is
git-ignored: `publish_pages.py` publishes it to the `gh-pages` branch.

```
lightbox.js                click-to-enlarge for every figure (loaded by every page)
index.html, style.css      landing page (generated: four tiles and the progress charts) and the shared style
progress_charts.js         draws the progress charts as SVG (landing page and each design's page): zoom, hover, enlarge
progress/history.json      every past result scored with today's rules, for those charts (evaluation_tools/progress.py):
                           match, partial, fail and the Fails' split into Failures and Discrepancies
progress/retired.json      comparisons retired as not meaningful (a field far from any realistic use): not scored at
                           any date, by today's pages or by progress.py (evaluation_tools/retired.py)
designs/<kind>/index.html  each kind's section page (generated); upstream/index.html: upstream issues page
failures/                  index.html: "Failures by cause" (generated), figs/: its figures, tabs.js: its tool tabs,
                           causes.json: name and kind of each cause that is not an Optiland problem
issue_pictures/issue_<N>/  pictures shown in a GitHub issue, which cannot be uploaded by script
log.md                     decision log: what was decided and why
upstream/
  FILING.md                how to file upstream issues and PRs (search, drafts, PR branch, rebase)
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
  plot_style.py            one colour and marker per program (Zemax red, RayCrafter blue, Optiland amber) on every plot,
                           and the site's serif lettering (set on import: every module that draws imports it)
  refraction.py            undoing a refraction: a ray's direction before a surface, from Zemax's after it
  build_summary.py         builds every page, the landing page and the redirects
  publish_pages.py         builds the site, gathers what the pages link to, pushes it to gh-pages
  failure_causes.py        the quantity and the cause of each partial or fail row: design.json's not_working[].rows first, else the note's rules
  problem_names.py         one visible name per problem ("issue 3", "evaluation #12" -> "ideal-lens path off axis (optiland#1248)"), applied by pages/output.write_page
  failures_plots.py        the figures of failures/index.html (pages/failures_page.py builds the page)
  drift.py                 the drift guard: rows whose difference grew more than twice since the previous
                           pin, from the git history of verdict_rows.json (which build_summary writes)
  pop_mtf.py               the MTF of Zemax's Physical Optics Propagation, from the stored irradiance
                           (shown in "Zemax against itself", not scored)
  pop_comparison.py        checks a design's POP result (round pupil, sampling, the rays' cutoff), compares its
                           MTF with RayCrafter's and Zemax's two, writes raycrafter_analysis/pop/ (json, plots)
  retired.py               reads progress/retired.json; load_results drops the retired fields and quantities from a
                           design's results wherever they are scored, export_retired a whole superseded export,
                           run_retired a black box's whole Zemax run made with lenses (or a stand-in glass) since replaced,
                           tool_retired a whole tool on a kind of design (the surrogate in Optiland),
                           without_retired_rows the rows retired by a word of their title, and note_html says so
  progress.py              scores the results of every past commit with today's rules, into progress/history.json
                           (--rescore after a rule changes); pages/progress_section.py makes the charts of it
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
  reference_guard.py       pre-commit hook: Zemax reference output is only added to, or replaced by a whole new run
  replaced_runs.py         removes a replaced Zemax run from superseded/ once git has every file of it
  from_zemax/              designs made in Zemax:
    load_system.py           Zemax file to Optiland (the place for any local Optiland patch; none on 0.7.0)
    zemax_text.py            fixes to the .ZMX text before Optiland reads it (a galvo configuration and its pickups)
    analyze_zmx.py           generic Optiland analysis; analyze_smod45.py is SMOD4.5's own
    analyze_raycrafter.py    RayCrafter's numbers for a design with a raycrafter.json (SMOD4.5's bespoke page;
                             RayCrafter does the calculating); any other design is skipped with a message
    optiland_output.py, export_3d.py, draw_layout.py, digitise_svg.py   output and figures
    make_zemax_reference.py  runs Zemax, by a person on the Zemax PC (RUN_ZEMAX.md says how)
    duplicate_fields.py      which fields a file repeats (skipped in every analysis)
    converged_strehl.py      the on-axis Strehl ratio converged from Zemax's own OPD fan (checked against
                             its Wavefront Map), the reference of an on-axis Strehl row (evaluation #287, #288)
    converged_strehl_off_axis.py   the same off the axis, from its Zernike fit and rays, where five guards
                             hold (one: the same sum, over the reference sphere or a plane (evaluation #288),
                             gives Zemax's whole Huygens PSF back; raycrafter #465)
    pupil_weight.py          how much each part of the pupil counts in those two: sqrt(J) of the exit-pupil
                             reference sphere, which conserves the light (raycrafter #580, #583)
    exact_mtf.py             the exact MTF of Zemax's own saved rays, and the guards that say where it can be
                             the reference of an MTF row (evaluation #265); uses neither RayCrafter nor Optiland
    pupil_overlap.py         its integral: a pupil's overlap with itself, between its edges
    zemax_light.py           its edges: Zemax's rays taken back through the apertures of saved_by_zemax.zmx
    zemax_beam.py            the width of the on-axis beam by RayCrafter's definition, from Zemax's output alone (Gaussian
                             beam, filled stop, or cut by apertures), and the Zernike terms of Zemax's wavefront on a circle
                             of that width: what lets `pages/definitions.py` set an f-number or Zernike row aside
    exact_mtf_comparison.py  RayCrafter's and Zemax's MTFs against it, for both comparisons
    mtf_at_zemax_frequencies.py   RayCrafter's MTF at the frequencies Zemax printed, where Zemax's own FFT or Huygens MTF is
                             the reference (raycrafter #440)
    optiland_fields.py       Optiland given the fields Zemax is given where the settings set them (`own_fields.set_fields`)
    image_height_angles.py   the beam angle of a field given as a real image height (RayCrafter's chief
                             ray lands there), and RayCrafter's rays at Zemax's pupil points at that angle
    zemax_settings.py        what that run does for each design
    coordbrk_tilt_order.py   which order Zemax turns a coordinate break's tilts in: the four predictions, and the decision
                             on a run of `designs/from_zemax/coordbrk_tilt_order` (and the exit direction of `oap_collimating_90deg`), evaluation #202
    floating_stop_fill.py    which size Zemax fills for a floating stop whose clear aperture is not its semi-diameter:
                             the two answers, and the decision on a run of `designs/from_zemax/floating_stop_*` (raycrafter
                             #557, #563) and of `designs/from_raycrafter/partly_filled_stop_*` (#564)
    front_stop_fill.py       what real ray aiming fills on a front stop with a finite object (object NA, flat front, F/#): writes
                             the three `designs/from_zemax/front_stop_*` files, the answers, and the decision on a run (raycrafter #572)
    zemax_light_guide.py     that run's direct trace of a light guide's ray set (`light_guide_rays` in the settings;
                             numpy only, as the Zemax PC has no scipy)
    zemax_variants.py        that run's variants that check Zemax's own status after a change: the Huygens integral (`sampling.huygens_integral`, #288),
                             the object at a finite distance (`finite_object`, raycrafter #572), the stop moved (`stop_on_galvo`, #269)
    zemax_huygens_defocus.py that run's Huygens PSFs with the image out of focus, the integral or the stop changed (`huygens_defocus`,
                             `--only`, raycrafter #558)
    zemax_tangent_plane.py   that run's test of a curved image replaced by its tangent plane at a field's chief ray
                             (`tangent_plane_image`, `--only`, #264): a coordinate break and a flat image, checked by Zemax's own geometry
    zemax_relative_illumination.py  the opt-in Relative Illumination step (`"relative_illumination"`, `--only`, #194; Zemax ignores its ray density)
    zemax_pop.py             the opt-in Physical Optics Propagation step (`"pop"` in zemax_analyses.json, #160)
    zemax_image_simulation.py  the opt-in chessboard step (`"image_simulation"`, #176): Geometric Image Analysis, Image Simulation
    zemax_archive.py         that run's opening of a vendor archive (.zar) or loose download (.zmx, .ZBB, .ZDA): black boxes placed (and, for a bench with black boxes, spliced into its export)
    zemax_box_check.py       that run's check of a bench with black boxes spliced in: one black-box surface for each box,
                             Zemax's own status and a trace of check rays (not yet run in Zemax)
    zar_file.py              a vendor archive read without Zemax (its LZW), for Optiland
    zemax_glass.py           that run's glass index tables and ignored surfaces
    zemax_windows.py         that run's analysis windows and the files they become
    zemax_rays.py            that run's ray traces and numbers of one field or configuration
    zemax_configurations.py  that run's numbers, rays and analysis windows of every configuration of an exported
                             file (a scanning mirror part way along the path, raycrafter #387)
                             and, for a file with its own configurations, each one's system, fields and rays (raycrafter #524)
    configuration_designs.py the two multi-configuration probes of raycrafter #524 (`designs/from_zemax/configurations_*`):
                             RayCrafter's Save ZMX plus the configurations' rows (run to rebuild them)
    configuration_import.py  RayCrafter's import of each configuration of them against Zemax's: the rows as Zemax applies
                             them, the numbers, and RayCrafter's parser on Zemax's saved copy; writes
                             raycrafter_analysis/configuration_import.json
    zemax_footprint.py       that run's Footprint Diagram text and rim rays at the surfaces a design names
    zemax_probe.py           the opt-in probe step (`"probe"`, raycrafter #367): other exports of one design traced,
                             the chief ray at named surfaces and the rays stopped
    zemax_tolerancing.py     the opt-in tolerancing step (`"tolerancing"`, raycrafter #257): copies of a design with one
                             build error each, status Okay, Quick Focus, a field added at the farthest diagonal, chief
                             rays, RWCE through focus at RayCrafter's field points; also the step `"tolerancing_builds"`
    zemax_tolerancer.py      the opt-in step `"zemax_tolerancer"` (raycrafter #257, stage B): Zemax's own Tolerancing tool,
                             a sensitivity table of a few operands with every cell and setting read back (not yet run in Zemax)
    zemax_polarisation.py    the opt-in polarisation step (`"polarisation"`, raycrafter #623): the central ray's field, with
                             a Jones Matrix surface or coated mirrors
    zemax_spider.py          the opt-in spider step (`"spider"`, raycrafter #393): the on-axis light through over a
                             fine pupil grid, and single rays aimed either side of a vane's edge (not yet run in Zemax)
    zemax_seidel.py          S1 to S5 of each surface read finely from a run's seidel.txt (its waves table), and CL, CT (its mm table)
    zemax_evaluation_plane.py  that run's dummy surface at an evaluation plane: the system cut off there, or analysed there (raycrafter #245)
    zemax_inserted_surfaces.py  lenses inserted behind a black box before the run (a box in a system, evaluation #34)
    zemax_replaced_glass.py  a glass of the vendor's file replaced by a model glass before the run (Cousa's SEAWATER by water)
    run_zemax_session.py     every Zemax step that is waiting, in one command: boxes sampled, --pending, --only, pictures
    zemax_wide_fields.py     a box's fields beyond its own file, near the edge of its sampling: read by sample_blackbox.py
    save_zemax_layouts.py    pictures of Zemax's layout (3D, or 2D for a black box), by a person on the Zemax PC
    zemax_reference.py       reads that run
    huygens_trust.py         whether a Huygens MTF's grid (window, frequency step) is fine enough to score (#86)
    pupil_share.py           the share of a hexapolar pupil that gets through, with the range its
                             rings allow (evaluation #59)
    compare_optiland.py, compare_raycrafter.py   each tool against that run
    collection.py            a collection optic's numbers (design.json "collection"): its footprint on the detector
                             and on the surfaces that matter, from Zemax's run (#225, WP3d)
    same_quantities.py       the numbers that score each tool on a quantity only the other had (#225, WP5):
                             RayCrafter's OPD of every ray, RMS spot of Zemax's rays, Zernike terms, Seidel sums and
                             glass indices; Optiland's chief ray, ray fan and RMS spot against focus. Kept under
                             "same_quantities" in each tool's zemax_comparison.json; both compare scripts call it,
                             or run `python -m evaluation_tools.from_zemax.same_quantities designs/from_zemax/<name>`
    raycrafter_rays_focus.py  Zemax's saved rays and RMS-spot-against-focus curves paired with RayCrafter's, for
                             compare_raycrafter.compare_fields (black boxes too): each field's `rays_by_ray` and
                             `through_focus`, and each other wavelength's `rays_by_ray` (evaluation #180)
    black_box_splice.py      the vendor's box put into an exported .zmx in place of its placeholder, before
                             Zemax loads it (stdlib only; the Zemax PC has no RayCrafter)
    tilted_plate_axis.py     a galvo scan with RayCrafter's parts behind a tilted plate moved to where Zemax's own surfaces
                             have them (raycrafter #425): shows where the as-authored rows' differences come from; not counted
    parallel_light.py        RayCrafter's RMS wavefront and Strehl ratio of light that leaves parallel, beside Zemax's run
                             with Afocal Image Space ticked (`own_fields_afocal`), in every configuration of the file; says what waits for Zemax
    wavefront_sweep.py       RayCrafter's wavefront against field at Zemax's own angles, one by one (fields given as heights)
    psf_sections.py          RayCrafter's PSF on Zemax's Huygens pixel grid, field by field, for psf_plot.py
    compare_optiland_wavefront.py, compare_optiland_afocal.py   Optiland's wavefront, PSF and
                             MTF, and its plane reference against Zemax's afocal image space
    optiland_grid_distortion.py  Optiland's grid distortion at Zemax's grid points, the scored grid row
                             (its own GridDistortion's corner is inside Zemax's; evaluation #232)
  from_raycrafter/         designs made in RayCrafter:
    export_zmx.py            writes the .zmx (or --check)
    export_record.py         ties the .zmx to its .raycrafter; also a pre-commit hook
    black_box_export.py      a bench with vendors' black boxes (the last elements on the bench, one or more, one
                             perhaps turned round): RayCrafter exports what is in front of them, three flat
                             surfaces stand in each box's place (cousa_with_*_scan_engine, scan_system_SL50_TL200_Cousa)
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
                             (a curved mirror stays a surface of it)
    blocked_rays.py          pairing the rays where apertures stop some of them
    grazing_rays.py          the points one program stops and the other passes that graze the same rim in both
                             (within the stop-fill inset): left out of the count of the stopped-rays row (#271)
    scan_configurations.py   a scanning mirror part way along the path (raycrafter #387): the bench at rest against the
                             file as saved, and each scan position against Zemax's configuration of it
    image_rays.py            RayCrafter's rays against Zemax's one by one (`pair_ray_differences`) and its RMS spot against
                             focus at Zemax's offsets (`through_focus_against_curve`): shared with from_zemax/ and blackbox/
    spot_convergence.py      RayCrafter's own rays summed finely, to explain spot differences, and
                             launched at Zemax's own pupil points where rays are stopped (#231); and the ray fans
                             traced at Zemax's own pupil points (#111)
    strehl_evidence.py       RayCrafter's Strehl ratio on Zemax's Huygens pixel grid, and the evidence
                             where Zemax's Huygens PSF disagrees with its own wavefront map (#84); where
                             RayCrafter only bounds it (raycrafter #551), the bound, from the result's field
    sweep_side.py            RayCrafter's field sweeps taken to the side of the axis Zemax's object point is
                             on, for designs not symmetric about their axis (#319)
    geometric_mtf.py         RayCrafter's geometric MTF (raycrafter #551) against Zemax's Geometric MTF
                             only, never its FFT or Huygens MTF; "not yet run" where Zemax has none
    opd_probe.py             RayCrafter's per-ray phase against Zemax's OPD in its two Paraxial OPD
                             modes: the ideal-lens probe (raycrafter #217)
    mtf_cutoff.py            where Zemax's MTF ends, if its table shows it
    seidel_comparison.py     Bench.seidel against Zemax's seidel.txt, surface by surface (design.json
                             `"compare_seidel"`, raycrafter #381)
    zernike_comparison.py    Bench.zernike against each field's zernike_standard.txt, Z2 to Z21 (every
                             design; raycrafter #504)
    refractor_designs.py, sct_designs.py   the refractors (raycrafter #420) and Schmidt-Cassegrains (#421): their
                             .raycrafter, zemax_analyses.json/.md (run to rebuild them)
    hubble_designs.py        the Hubble Space Telescope, original and corrected primary (raycrafter #422): their
                             .raycrafter, zemax_analyses.json/.md (needs RayCrafter's `hubble`, in the pin since
                             a56cdb5; not yet run in Zemax)
    cylinder_designs.py      catalogue cylinders as anamorphic beam expanders (raycrafter #365): their .raycrafter,
                             zemax_analyses.json/.md (needs RayCrafter's catalogue cylinders: PYTHONPATH until the pin)
    step_checks.py           their `chromatic`, `optimise` and `sections` steps against RayCrafter's numbers, and the
                             passes of zemax_analyses.md; writes <design>/zemax_step_checks.json (not read by the pages yet)
    plate_tilt_designs.py, plate_tilt_comparison.py   a flat plate tilted in converging light (raycrafter #425): the
                             two .raycrafter, and the chief ray, spot widths and Zernike Z4-Z6 against Zemax's (design.json
                             `"compare_plate_tilt"`; rows in pages/plate_tilt_section.py)
    liquid_and_curved_image_designs.py   the .raycrafter of a tilted plate and two folds in water, and of a conic image
                             surface (raycrafter #525, #201, #195)
    defocus_mtf_designs.py   an ideal lens with the image 7 mm beyond focus, f/10 and f/50 (raycrafter #558): their
                             .raycrafter (run to rebuild them)
    rectangular_opening_designs.py   a rectangular aperture and a rectangular glass block in a wide beam (raycrafter
                             #23): its .raycrafter (run to rebuild it)
    source_plane_designs.py  a source plane on a cage cube's entry face, the beams in water (with and without a filled
                             stop), and an aperture in front of the source plane (raycrafter #552): their .raycrafter
    partly_filled_stop_designs.py   stops the fields fill to 0.6 of their radius: a lens's back face, an aperture in front
                             of and behind a lens, an off-axis parabola's disc (raycrafter #564): their .raycrafter
    return_pass_designs.py   the light sent back through a telescope and a fold, the return mirror square and tilted (raycrafter
                             #588): their .raycrafter
    return_pass_check.py     from Zemax's run of those two: whether the axis is back behind the tilted mirror's second break,
                             and the chief rays land at RayCrafter's x and y
    beam_splitter_cube_designs.py   a cube that turns focusing light, and one met twice on a return pass (raycrafter #592):
                             their .raycrafter
    cube_pass_check.py       from Zemax's run of those two: whether the cube is one cube in space, the image where RayCrafter
                             has it, and the chief rays at RayCrafter's x and y
    polarisation_designs.py  wave plates, a polariser, a tilted plate and two folds in polarised light (raycrafter #623):
                             their .raycrafter
    polarisation_check.py    from Zemax's run of those: the light left, its angle and its ellipse against RayCrafter's
    remote_focusing_designs.py   remote focusing at three positions of its mirror (raycrafter #603): their .raycrafter and
                             zemax_analyses.json (run to rebuild them)
    remote_focusing_check.py their predicted focus, RMS wavefront and Strehl ratio against a plain trace of the exported
                             files (no Zemax), and against Zemax's run once there is one
    scan_lens_pair_designs.py  two LSM54-850 scan lenses back to back between two scan mirrors (raycrafter #608)
    scan_lens_pair_check.py  its Strehl ratios with one focus for all angles, from Zemax's own rays, against the predictions
    scan_positions_check.py  the Diesel2p's and Twinkle's Strehl ratio and RMS wavefront at every scan position beside Zemax's and a
                             plain trace's, and the Diesel2p's Zernike terms fitted in each program's circle
    instrument_designs.py    RayCrafter's instruments as a user gets them: Twinkle (raycrafter #606) and three remote focusing
                             microscopes, the mirror at rest and moved (#605): their .raycrafter and zemax_analyses.json
                             (run to rebuild them)
    instrument_check.py      their predictions.json (RayCrafter's numbers, written before any Zemax run) against a plain trace
                             of the exported files, and against Zemax's run once there is one; where Zemax has another
                             index for a glass, also the trace with Zemax's indices
    instrument_causes.py     why some numbers of the remote focusing instruments differ from Zemax's: water's index in the
                             file, and which exit pupil the wavefront is measured from, each put to a test
    zemax_refusal.py         an exported file that Zemax refuses: its message, kept as the design's one result
    huygens_defocus_check.py Zemax's PSFs out of focus (`huygens_defocus`) against the numbers predicted (raycrafter #558)
    vergent_beam_seidel_designs.py   a beam with vergence launched in front of an LA1509-A, converging and through a
                             focus (raycrafter #539): their .raycrafter
    zmx_round_trip.py        RayCrafter's import of the exported .zmx against Zemax, at Zemax's pupil points: chief rays,
                             rays stopped, ray positions (design.json `"compare_zmx_round_trip"`; rows in
                             pages/zmx_round_trip_rows.py)
    diesel2p_designs.py      RayCrafter's Diesel2p mesoscope at its defaults: its .raycrafter (run to rebuild it)
    diesel2p_wave_check.py   its MTF, Strehl ratio and RMS wavefront from that trace, beside Zemax's and RayCrafter's
                             (of the evenly lit beam's run, kept in diesel2p/superseded/)
    diffracted_stop.py       the MTF of a hard-edged beam whose edge goes to the lenses by diffraction, not by rays
    tissue_cones.py          a tissue phantom's emitter: the tissue's top surface, and RayCrafter's rays at Zemax's angles
    tissue_emitter_designs.py   the unscattered light of a tissue phantom's emitter, in air and under a coverslip: their
                             .raycrafter (run to rebuild them)
    diesel2p_snell_check.py  the same at rest, traced by plain Snell's law from the published tables typed again: a check
                             without Zemax
    zmx_plain_trace.py       an exported .zmx traced in every configuration by plain vector refraction (breaks, mirrors,
                             even aspheres, openings round, rectangular and elliptical), against the bench: a check of the
                             export without Zemax
    seidel_ideal_designs.py, seidel_ideal_comparison.py   Seidel coefficients of designs with an ideal lens (raycrafter
                             #232, part 3): the three .raycrafter, and Bench.seidel's S1 to S5, CL and CT against
                             Zemax's seidel.txt (design.json `"compare_seidel_ideal"`; rows in pages/seidel_ideal_section.py)
    spider_comparison.py     Bench.psf's fraction_through and the obstruction's rule against Zemax's spider step
    perturbed_designs.py     a design's export with one lens's build errors written in (decentre, tilt, turn as
                             coordinate breaks; gap, centre thickness, focal length, wedge), and cylinder_crossed_pair's
                             comparison (raycrafter #402)
    tolerancing_designs.py   stage A of raycrafter #257: scan lens D's .raycrafter, the one-error files of it and of
                             250mm_TL_achro_obj_at_infinity, and evaluate_errors against Zemax's tolerancing step
                             (rows in pages/tolerancing_section.py)
    build_files.py           a design's export with every error of a build written in, each part one rigid body in
                             space on every pass (folds and a return pass included); not RayCrafter's own rules
    tolerancing_builds.py    stage B of raycrafter #257: builds of RayCrafter's Monte Carlo and a shimmed gap on scan
                             lens D, errors of send_light_back_telescope, against Zemax's tolerancing_builds step
    tolerancing_sensitivity.py  Zemax's own sensitivity table beside RayCrafter's, on the achromat's axis
                             (rows of both in pages/tolerancing_builds_section.py)
    saved_shapes.py          what Zemax's saved_by_zemax.zmx holds and system.json does not, for the prescription:
                             a toroid's radius of rotation (a cylinder turned by 90), SQAP rectangles, OBSC obstructions
    footprint_comparison.py  RayCrafter's Bench.footprint_diagram against Zemax's Footprint Diagram (raycrafter #238)
    evaluation_plane_placement.py  which Zemax surface and gap an evaluation plane z is in (checked against the settings by a test)
    evaluation_plane_comparison.py RayCrafter at its evaluation plane against Zemax's two systems there (raycrafter #245)
    overlays.py              units and axis limits of Zemax's points on RayCrafter's plots
    wavefront_map_fit.py     RayCrafter's own wavefront map fitted (piston and tilt over the pupil) as Zemax's
                             Wavefront Map is, for the rows that compare the two (raycrafter #243)
    zemax_ideal_lens_phase.py   Zemax's rule for the phase an ideal lens adds, put in place of RayCrafter's (raycrafter #510)
    wavefront_map_nodes.py   RayCrafter traced at the nodes of Zemax's Wavefront Map: node by node where the map is coarse (raycrafter #235), and RMS where rays are stopped
  blackbox/                black box lenses (evaluation #26)
    probe_blackbox.py        on the Zemax PC: what OpticStudio's API gives through a vendor's box
                             (`--transmission`: only what Zemax says of its loss, raycrafter #289)
    transmission_probe.py    the `--transmission` steps: polarised and unpolarised intensity through the box, with controls
    turned_round_check.py    Zemax's rays through a vendor's file of a lens turned round against the surrogate's inverse
    reference_overlap.py     two Zemax runs of a lens compared at the field they share (Cousa_wide_field against Cousa at 3 deg)
    pupil.py                 a file's entrance pupil: a diameter, or Float By Stop Size (Cousa)
    sample_blackbox.py       on the Zemax PC: rays through the forward boxes, for fitting (#31); Cousa in two bands, 0.40 to 1.30 um
    sampling_domain.py       how far each box is sampled (field, pupil, rays), and whether its samples are of that
    prepare_box.py           before sampling: mirrors between stop and box removed (FTH100-1064), height fields made angles (TL200-2P2)
    beam_expanders.py        how far and at which wavelengths Thorlabs' 18 beam expanders are sampled
    box_groups.py            before probing and sampling: one box at a time out of a file that holds several (GBE02-B, a beam expander)
    boxes_as_one.py          before probing and sampling: several boxes that are one lens, the stop between them (Avocado)
    ray_transfer.py          the surrogate: ray-transfer and clipping polynomials (#29)
    surrogate_file.py        the surrogate file, written and read (#30); format in FORMAT.md
    fit_blackbox.py          fits the samples (merging band runs), writes the surrogate file, reports the error and PASS or FAIL
    optiland_import.py       the surrogate as a surface of a pure Optiland system (#32)
    surrogate_system.py      our Zemax run's system rebuilt in Optiland, the surrogate on the box (#33)
    compare_zemax.py         that system against our Zemax run, as compare_optiland does for a file; not scored
                             (Optiland is not compared on a black box, WP3f), kept for the surrogate's
                             fit checks and Zemax's numbers that RayCrafter's rows read
    raycrafter_bench.py      the same design built in RayCrafter from parts, as a user would: the box
                             from its Whitebox catalogue, lenses and a cover glass behind it, Zemax's beam and
                             image plane (the evaluation plane where the image is nearer than RayCrafter allows)
    raycrafter_comparison.py that bench against our Zemax run (compare_raycrafter's rows and figures), RayCrafter's
                             layout at Zemax's scale, and the check that RayCrafter's surrogate is the validated one
    same_rays_mtf.py         why the two programs' MTFs differ there, worked out from Zemax's own rays
    same_rays.py             for a lens with its stop inside (Avocado): RayCrafter's light sent in along Zemax's own rays
                           (vendor files, samples and surrogates are in the git-ignored blackbox_files/)
  pages/                   downloads.py (the download buttons on a design's page, #154), comparison.py (verdicts from tolerances), zemax_run.py (verdict rows
                           against our own Zemax run: Optiland's), zemax_run_raycrafter.py (RayCrafter's),
                           zemax_run_ray_rows.py (RayCrafter's rays ray by ray and RMS spot against focus, designs made in Zemax and black boxes),
                           parallel_light_rows.py (its rows for light that leaves parallel),
                           zemax_run_cases.py (rows only some
                           designs have), definitions.py (rows shown but not scored, as the tool defines the
                           quantity differently, #225, or as another view of a scored row, "another view", WP5), zemax_run_page.py (those rows as tables, with the
                           plots, as a page's block), rows.py, tolerances.py, bespoke_page.py, generic_page.py,
                           blackbox_page.py (a black-box lens's page),
                           diffraction_rows.py (MTF rows against Zemax's Huygens MTF where there is a trusted one, #86 and #260,
                           and "not comparable" where Zemax's two MTF methods weight the pupil differently;
                           Strehl rows where its Huygens PSF disagrees with its wavefront map, #84),
                           mtf_reference.py (which MTF a field is scored against: the exact one of Zemax's rays
                           or Zemax's own), strehl_reference.py (which of Zemax's Strehl ratios a field is scored against:
                           converged from its OPD or its Huygens PSF, and the note that says so, #287),
                           opd_probe_rows.py (the ideal-lens probe's rows),
                           footprint_section.py (the footprint diagram's rows and figures),
                           collection_rows.py (a collection optic's collection and footprint rows),
                           same_quantity_rows.py (the rows of same_quantities.py's numbers, #225, WP5),
                           geometric_mtf_rows.py (RayCrafter's geometric MTF against Zemax's Geometric MTF,
                           raycrafter #551, WP8; diffraction_rows.py scores a Strehl bound one-sided),
                           seidel_section.py, zernike_section.py, spider_section.py and
                           tolerancing_section.py (the Seidel, Zernike, spider and tolerance-build rows),
                           tolerancing_builds_section.py (whole tolerance builds, and Zemax's sensitivity table),
                           evaluation_plane_section.py (the evaluation plane's rows),
                           raycrafter_curved.py (RayCrafter failing on a curved image),
                           psf_caption.py (the words under RayCrafter's PSF figure, and the link from Optiland's),
                           concise.py (the <!--more--> marker: short visible prose, the rest collapsed as "More detail"),
                           lens_data.py (closes the table of the "Lens data" section on every page),
                           refused_export_page.py (the page of an export Zemax refuses: one Fail row),
                           predictions_section.py (an instrument's numbers predicted before Zemax's run, beside Zemax's),
                           raycrafter_page.py (the page and its verdict assembly), raycrafter_rows.py and
                           raycrafter_image_rows.py (its rows: ray, light and glass; spot, wavefront, MTF), raycrafter_sections.py, cut_beam_rows.py, light_guide_rows.py (a light guide's rows, loss table and method text),
                           row_links.py (each verdict row's label links to the plot or table it comes from),
                           tissue_cone_rows.py (a tissue phantom's emitter: RayCrafter's rays at Zemax's angles, like for like),
                           same_rays_rows.py (a lens with its stop inside: both programs on the same rays, and which rows that explains),
                           side_by_side.py (a design's two tools in one table, one row per quantity, matched by an
                           explicit list of row titles; each result links to its row in the tool's own table, #225 WP7),
                           working_conditions.py (Zemax's NA and wavelength for the scales S that depend on them),
                           verdict_tags.py (the "Zemax shortcut" tag on a row),
                           severity.py (the severity of a Fail, #225 WP4: a Discrepancy up to
                           tolerances.SEVERITY_FACTOR (10) times S, a Failure beyond or with no number;
                           a label on the chips and counts, never a new verdict),
                           zemax_spread.py (the "Zemax disagrees with itself" box under a page's lede, its section
                           "Zemax against itself", the extra sentence in the MTF, Strehl and RMS wavefront rows' notes
                           and the landing page's one-line note; verdicts and tolerances untouched),
                           zemax_pop_section.py (its part for Zemax's Physical Optics Propagation MTF, from pop_mtf.json),
                           landing.py (table rows), home_page.py, section_pages.py, site_frame.py,
                           why_differ.py (problems, not rows, #225: the landing page's "Why Optiland and
                           RayCrafter differ" panel, the problem headlines of the tiles and section pages, the
                           main cause under each design's counts, and what would remain if the problems
                           reported were fixed), not_working_box.py (a design page's "Not working" box: one
                           item per problem, "1 problem → N Fails" and its rows),
                           upstream_page.py, redirects.py, upstream_links.py,
                           design_layout.py (moves a page's layout section to its top),
                           crop_layout.py (Zemax's pictures cut to their drawing at build time, into HTML_summary/:
                           a black box's cross-section, and the saved views of a design made in RayCrafter),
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
  zemax_step_checks.json   refractors, SCTs and cylinder_catalogue_*: step_checks.py's reading of `chromatic`,
                           `optimise` and `sections`
  tolerancing/             250mm_TL_achro_obj_at_infinity and tolerancing_scan_lens_D: the export with one build error
                           each, errors.json (each file's errors) and raycrafter_predictions.json (written before
                           Zemax's run; tolerancing_designs.py)
  tolerancing_builds/      tolerancing_scan_lens_D and send_light_back_telescope: the same for whole builds, and for
                           lenses met twice (tolerancing_builds.py)
  zemax_tolerancer/        250mm_TL_achro_obj_at_infinity: the file and predictions for Zemax's own sensitivity table
                           (tolerancing_sensitivity.py)
  design.json, zemax_analyses.md/.json   as above; the settings also say what Zemax should read
  predictions.json         (the instruments) RayCrafter's numbers, written by instrument_check.py before any Zemax run
  Zemax_reference_output/  what Zemax gives for that .zmx; ground truth, never edited
  superseded/              an older export with its Zemax output while the new one waits for Zemax, and the few old
                           runs something still reads (each says why in WHY_KEPT.md); see "An old Zemax run"
  Zemax_layouts/           Zemax's 3D layout as pictures (save_zemax_layouts.py); every view of a
                           folded design, the side and oblique views of a straight one;
                           a black box's 2D layout (cross_section.png), shown first on its page
  raycrafter_layout.png    folded designs: RayCrafter's picture of the same
  thorlabs_file/           clipped_negative_lens only: Zemax on the vendor's file of the lens
  raycrafter_analysis/     RayCrafter against that output (README.md lists the files; the instruments also have
                           predictions_check.json, causes_check.json and scan_positions_check.json)
  HTML_summary/index.html  generated page; zemax_view_*.png beside it, Zemax_layouts/ cut to the drawing (generated)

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
  optiland_analysis/       the surrogate in Optiland against that output (README.md lists the files); not
                           scored or shown (retired.tool_retired), read for the facts under the page's title
  <lens>.raycrafter        the bench built in RayCrafter from parts (the page's download; written by
                           raycrafter_comparison.py, or `--bench-only` to write just it)
  raycrafter_analysis/     the design built in RayCrafter from parts against that output (README.md lists the files)
  design.json, HTML_summary/  as above (the page is pages/blackbox_page.py's); design.json's
                           raycrafter_lenses lists the catalogue lenses behind the box, for RayCrafter;
                           raycrafter_coverslip and raycrafter_image_medium, its cover glass and the
                           medium behind it

designs/from_zemax/coordbrk_tilt_order/   a probe, not a lens: a hand-written `.zmx` (never saved by Zemax) of one coordinate
                           break tilted about all three axes, with zemax_analyses.* and no design.json (no page, as for
                           Cousa_wide_field); `coordbrk_tilt_order.py` decides from Zemax's output (evaluation #202)

designs/from_zemax/floating_stop_*/   probes like it: an LB1676-A front stop floated by its size, DIAM 5 under CLAP 12.7 and the
                           reverse (RayCrafter's Save ZMX output, the stop's DIAM and CLAP edited by hand), zemax_analyses.*,
                           no design.json; `floating_stop_fill.py` decides from Zemax's output (raycrafter #557). The
                           `_back_face_` one has the stop moved to the lens's back face by hand (raycrafter #563)

designs/from_zemax/front_stop_*/   probes like them: a singlet whose front is the stop, a finite object, written by
                           `front_stop_fill.py --write`, zemax_analyses.*, no design.json (raycrafter #572)

designs/from_zemax/configurations_*/   probes like them: RayCrafter's Save ZMX of a lens with three configurations added
                           (`configuration_designs.py`), zemax_analyses.*, no design.json; `configuration_import.py`
                           scores them (raycrafter #524)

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
uv run python -m evaluation_tools.publish_pages --dry-run      # build, and check every link
uv run python -m evaluation_tools.publish_pages                # publish the site to gh-pages
uv run python -m evaluation_tools.scoreboard                   # counts and non-matching rows, as text
uv run python -m evaluation_tools.drift                        # the drift guard: rows whose difference grew
                                                               # more than twice since the previous pin
python3 -m http.server                                         # preview at http://localhost:8000
```

The generated HTML is not committed: `publish_pages.py` builds it and pushes it to `gh-pages`.


## An old Zemax run

A replaced run is not kept beside the new one: git has it. The runs replaced before 2026-12-28 are in
commit `ce244c057`, under `<design>/superseded/<name>/`; a later one is where it was, in the commit before
the one that replaced it (`git log -- <design>/Zemax_reference_output/run.json`). To list, read or get back:

```
git ls-tree --name-only ce244c057:<design>/superseded      # which runs there are
git show ce244c057:<design>/superseded/<name>/Zemax_reference_output/run.json
git checkout ce244c057 -- <design>/superseded/<name>       # the whole folder
```

The scripts remove a run only if every file of it is in the last commit. What they left (Zemax was run
on a PC without git) goes with `uv run python -m evaluation_tools.replaced_runs --remove`. To keep an old
run in the checkout, put a `WHY_KEPT.md` in its folder.


## A local, unfinished RayCrafter

RayCrafter is pinned to one commit in `pyproject.toml`, and every result records the commit and
version. To try a local checkout instead, put it on `PYTHONPATH`:

```
PYTHONPATH=../raycrafter uv run python -m evaluation_tools.from_zemax.analyze_raycrafter designs/from_zemax/SMOD4.5
```

(`uv run --with-editable ../raycrafter` does not work: it still imports the pinned RayCrafter,
without a warning. Check with `python -c "import raycrafter; print(raycrafter.__file__)"`.) The
result says whether the checkout had uncommitted changes. Do not commit such results: run them in
a throwaway clone, as the comparison rewrites committed files.
