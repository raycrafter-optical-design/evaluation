# Running Zemax: `make_zemax_reference.py`

Writes `Zemax_reference_output/` in a design's folder, the same way for every design, whether it is in
`designs/from_zemax/` or `designs/from_raycrafter/`. Run it on
the Windows PC with OpticStudio. First run on 2026-12-01
(OpticStudio 2024 R1.03). It works in a temporary folder and copies the result at the end.

## Run it

Close any OpticStudio window (the script uses a licence seat), wait for Dropbox to finish, then in
PowerShell:

```
cd "<project folder>\evaluation\evaluation_tools\from_zemax"

uv run make_zemax_reference.py --check                      # 1. connects, prints versions, stops
uv run make_zemax_reference.py twinkle_tube_lens --list     # 2. what it will do (no Zemax needed)
uv run make_zemax_reference.py twinkle_tube_lens            # 3. the simpler design first
uv run make_zemax_reference.py twinkle_scan_lens            # 4. then the other
```

Go on to the next step only if the one before worked. `uv` installs what is needed the first time,
in an environment of its own. Expect some minutes per design.

At the end it lists every step that failed and every warning; both are also in `run.json`, and the
tracebacks are in `run.log`. One failed step does not stop the rest. Wait for Dropbox again, then
hand over the folder. Nothing needs reading off by hand.

## Everything not yet run

```
uv run make_zemax_reference.py --pending --list     # which designs, and what for (no Zemax needed)
uv run make_zemax_reference.py --pending
```

It runs every design that has settings and no `Zemax_reference_output/run.json`, and every design
whose `run.json` records other settings than those now in `zemax_analyses.json` (more rings, an
analysis added): `--list` says why for each ("settings changed since the run: ..."), and the run
replaces that design's old output. The old one is first moved to `superseded/<date>_settings_changed/`
and removed at the end only if git has every file of it unchanged; otherwise, or if this PC has no
working git, it stays there (`DEVELOPING.md`, "An old Zemax run"). An analysis only added to `skip` asks for nothing new and does not make a
design pending. A design that cannot be analysed is named at the end and does
not stop the others. Nothing is done by hand. The same happens with `--overwrite`.

## Everything waiting, in one command

```
uv run run_zemax_session.py --list     # the steps, and why each is waiting (no Zemax needed)
uv run run_zemax_session.py
uv run run_zemax_session.py <design> ...   # only what is waiting for the designs named
```

It does the black boxes first, the most needed first (sampled again where `blackbox/sampling_domain.py` asks for a wider
domain, `--only` steps, a missing layout picture), then `--pending` above, then `--only` steps and pictures of other designs.
A step that fails does not stop the others; the failures are listed at the end. Running it again does only what is left. A
new design needs no change to the script. Samples go to `blackbox_files/samples_range/<design>/` (and `samples/`), earlier
ones to `blackbox_files/superseded/`; the log is `blackbox_files/zemax_session_<date>_<time>.log`.

## Designs made in RayCrafter

The same command; the name is enough. Their `.zmx` were exported on another PC and need no RayCrafter
here. All eight were first run on 2026-12-01; to run them again, start with the smallest:

```
uv run make_zemax_reference.py 250mm_TL_achro_obj_at_infinity --list
uv run make_zemax_reference.py 250mm_TL_achro_obj_at_infinity
uv run make_zemax_reference.py simple_paraxial_microscope            # object heights
uv run make_zemax_reference.py Galilean_beam_expander                # afocal, one field
uv run make_zemax_reference.py 100mm_TL_asphere_obj_at_infinity 100mm_TL_biconvex_obj_at_infinity
uv run make_zemax_reference.py Galilean_telescope keplerian_telescope keplerian_telescope_no_eye
```

The last two lines take longest (up to 2048 x 2048 pupil points). If it says that a file **has
changed since the export** or **is not the file that was exported**, nothing is analysed: wait for
Dropbox, and if it says so again, the design has to be exported again on the other PC. Do not save
over the `.zmx` in OpticStudio.

A **warning** starting `as_exported:` means that Zemax read the file differently from what the design
says (aperture, fields, wavelength, afocal image space). That is a result: keep it.

## Scanners and obstructions (raycrafter #387, #374)

`galvo_mid_path_4f` and `xy_galvos_close_coupled` have a scanning mirror part way along the path,
which the export writes as one configuration per scan position (5 and 9). Besides `as_exported`
(the file as saved, at rest), Zemax runs every configuration (`as_exported_configurations`).
`obstruction_ideal_f5` (a centred obstruction, with Zemax's Diffraction Encircled Energy) and
`obstruction_decentred_after_fold` (an off-centre one behind a fold) are ordinary runs. Each design's
`zemax_analyses.md` has the numbers expected and what counts as a pass. In the `from_zemax` folder:

```
uv run make_zemax_reference.py --pending --list
uv run make_zemax_reference.py galvo_mid_path_4f xy_galvos_close_coupled obstruction_ideal_f5 obstruction_decentred_after_fold
```

## The order of a coordinate break's tilts (evaluation #202, raycrafter #407)

Two designs; both are ordinary runs (no new step; the script already writes every surface's global
orientation matrix and the chief ray there to `surfaces.csv`). `coordbrk_tilt_order` is a hand-written
file of one break tilted 30, 40 and 50 degrees about x, y and z (order 0) with a dummy surface and an
image after it, in `designs/from_zemax/`; `oap_collimating_90deg` is RayCrafter's export of a collimating
off-axis parabola whose break is tilted about two axes, in `designs/from_raycrafter/`. Each design's
`zemax_analyses.md` has the numbers expected and what counts as a pass. In the `from_zemax` folder:

```
uv run make_zemax_reference.py coordbrk_tilt_order oap_collimating_90deg --list
uv run make_zemax_reference.py coordbrk_tilt_order oap_collimating_90deg
```

Afterwards, on any machine, `uv run python -m evaluation_tools.from_zemax.coordbrk_tilt_order` says which
order the first design shows (add `--oap` for the second's exit direction).

## Real ray aiming on an off-axis parabola stop; a mirror's fixed DIAM (raycrafter #463, #272)

Three probes in `designs/from_zemax/`, hand-edited or hand-written `.zmx`, ordinary `own_fields` runs
(no new step; `surfaces.csv`, `rays_at_image.csv`, `fields.csv` and `spot.txt` hold what is read).
`oap_MPD129_real_ray_aiming` is Thorlabs' MPD129-G01 with `RAIM` set to real; the other two are a
spherical mirror with a fixed `DIAM` and no aperture line, and the same with a `CLAP`. Each design's
`zemax_analyses.md` has the numbers expected and what each outcome means. In the `from_zemax` folder:

```
uv run make_zemax_reference.py oap_MPD129_real_ray_aiming mirror_fixed_diam_no_aperture mirror_fixed_diam_clap_control --list
uv run make_zemax_reference.py oap_MPD129_real_ray_aiming mirror_fixed_diam_no_aperture mirror_fixed_diam_clap_control
```

## A tilted plate in converging light (`plate_tilt_*`, raycrafter #425)

Two designs in `designs/from_raycrafter/`: a 2 mm N-BK7 plate turned 45 degrees about y and 30 degrees about x behind
an AC254-100-A. Ordinary runs (no new step; `fields.csv`, `rays_at_image.csv` and `zernike_standard.txt` hold what is
read). Each design's `zemax_analyses.md` has RayCrafter's expected numbers and the pass rule. In the `from_zemax`
folder:

```
uv run make_zemax_reference.py plate_tilt_45deg_about_y plate_tilt_30deg_about_x --list
uv run make_zemax_reference.py plate_tilt_45deg_about_y plate_tilt_30deg_about_x
```

## Water round plates and mirrors, and a conic image (raycrafter #525, #201, #195)

Three designs in `designs/from_raycrafter/`, all ordinary runs (no new step). Each design's `zemax_analyses.md` has
RayCrafter's expected numbers and the pass rule. In the `from_zemax` folder:

```
uv run make_zemax_reference.py plate_tilt_in_water two_folds_in_water conic_image_paraboloid_r4 --list
uv run make_zemax_reference.py plate_tilt_in_water two_folds_in_water conic_image_paraboloid_r4
uv run save_zemax_layouts.py two_folds_in_water
```

## Seidel coefficients with an ideal lens (`seidel_*`, raycrafter #232)

Three designs in `designs/from_raycrafter/`: an f = 100 singlet then an f = 150 ideal lens, an f = -200 ideal lens
(the stop) then the singlet, and an f = 100 ideal lens into water in F, d and C light. Ordinary runs (no new step: the
`seidel` scan writes `as_exported/seidel.txt`, the Seidel Coefficients window's text, which holds S1 to S5, CL and CT
of every surface). Each design's `zemax_analyses.md` has RayCrafter's expected numbers and the pass rule. In the
`from_zemax` folder:

```
uv run make_zemax_reference.py seidel_singlet_then_ideal seidel_ideal_stop_then_singlet seidel_ideal_into_water --list
uv run make_zemax_reference.py seidel_singlet_then_ideal seidel_ideal_stop_then_singlet seidel_ideal_into_water
```

## Floating stops, the geometric MTF, the MTF far from focus, the OAPs' fields (raycrafter #557, #560, #558, #551; evaluation #225)

Seven designs, all ordinary runs (no new step); each design's `zemax_analyses.md` has the numbers
expected and what counts as a pass. In the `from_zemax` folder:

```
uv run make_zemax_reference.py --pending --list     # the seven, and why each is pending
uv run make_zemax_reference.py --pending
```

Each design whose settings changed has its old output moved to `superseded/<date>_settings_changed/`
first (removed at the end only if git has it).

- `floating_stop_*` (#557, in `designs/from_zemax/`): a curved front stop floated by its size whose
  clear aperture (CLAP) is not its semi-diameter (DIAM). Afterwards, on any machine,
  `uv run python -m evaluation_tools.from_zemax.floating_stop_fill` says which one Zemax fills.
- `mtf_far_from_focus_*` (#558): an ideal lens with the image plane 7 mm beyond focus; FFT and
  Huygens MTF. The f/10 one asks for a 1024 x 1024 FFT pupil and is the slower.
- `thorlabs_oap_MPD129-G01`, `MPD269-G01` (evaluation #225, raycrafter #560, #551): the 1 degree
  field (16 and 22 waves RMS) is replaced by realistic ones, 0.006 and 0.012 degree (MPD269: 0.0045
  and 0.009), about 0.1 and 0.2 waves RMS; Zemax's Geometric MTF is added (multiplied by the
  diffraction limit, 128 x 128 rays).
- `100mm_TL_biconvex_obj_at_infinity` (raycrafter #551, in `designs/from_raycrafter/`): Zemax's
  Geometric MTF added, to 10 cycles/mm, against which RayCrafter's geometric MTF (dev) is checked.
- `configurations_two_lenses`, `configurations_tilted_model_glass_plate` (raycrafter #524, in
  `designs/from_zemax/`): files with three configurations whose rows change thicknesses (one picked
  up), a curvature, a conic, a glass, a model glass's index and Abbe number, a semi-diameter,
  coordinate-break tilts (one followed), the aperture, field angles and the wavelength. System
  `own_fields_configurations` makes each configuration current and writes its surfaces, fields and
  rays, and the file is saved once as Zemax writes it. Afterwards, on any machine,
  `uv run python -m evaluation_tools.from_zemax.configuration_import` scores RayCrafter's import of
  each configuration.
- `cube_source_on_entry_face_in_water`, `..._filled_stop`, `aperture_in_front_of_source_tilted_beams`
  (raycrafter #552, in `designs/from_raycrafter/`): a source plane on a face where the water ends,
  and an aperture in front of the source plane. `compare_zemax` also scores RayCrafter's import of
  the export against Zemax (`Round trip:` rows).

The Geometric MTF's setting names (`SampleSize`, `MultiplyByDiffractionLimit`) are not yet checked
in Zemax: if one is wrong, `geometric_mtf` is `FAILED` in `run.log` with the name, and everything
else is written.

## A double pass in two configurations (evaluation #5)

`double_pass_relay_1300nm` (in `designs/from_zemax/`) is a user's file: light through the same lenses
twice, in two configurations. It is an ordinary run with no new step. Its `zemax_analyses.md` has the
known answers, the numbers predicted and the pass rule. In the `from_zemax` folder:

```
uv run make_zemax_reference.py double_pass_relay_1300nm --list
uv run make_zemax_reference.py double_pass_relay_1300nm
```

Afterwards, on any machine, `uv run python -m evaluation_tools.from_zemax.configuration_import`
scores RayCrafter's import of each configuration.

## The tilted plate in water at a realistic tilt (evaluation #225, WP3d)

`plate_tilt_in_water` (in `designs/from_raycrafter/`) is now turned 6 degrees, not 20, with the image at the best
focus: about 0.22 waves RMS, a misaligned window. It is a new export (the old one and its run are in
`superseded/5f368290_4285ed8b/`), so it is an ordinary run with no new step. Its `zemax_analyses.md` has RayCrafter's
expected numbers and the pass rule. In the `from_zemax` folder:

```
uv run make_zemax_reference.py --pending --list     # plate_tilt_in_water: no run yet
uv run make_zemax_reference.py --pending
```

`twinkle_collection` needs no run: its new collection and footprint rows read the run already made, and
`wavefront_map` only went back to `skip`.

## The black box in a system with AC508-150-B (evaluation #225, WP3e)

`LSM54-850-in-system` (in `designs/blackbox/`) now has Thorlabs' AC508-150-B as its focusing lens, not
AC508-075-B (2 to 3 waves RMS), with the image 144.92 mm behind it. Only its `inserted_surfaces` and
sampling changed, so `--pending` finds it and moves the old run to `superseded/<date>_settings_changed/`.
Its 2D layout is of the old lenses, so it is saved again. In the `from_zemax` folder:

```
uv run make_zemax_reference.py --pending --list     # LSM54-850-in-system: settings changed since the run
uv run make_zemax_reference.py --pending
uv run save_zemax_layouts.py LSM54-850-in-system
```

RayCrafter's expected numbers and the pass rule are in its `zemax_analyses.md`.

## Light guides (`light_guide_*`, raycrafter #330)

Four fibre-end designs in `designs/from_raycrafter/`. Zemax is not asked for its field analyses (a
light guide has none that mean anything); instead it traces a ray set that is committed with each
design (`light_guide_rays.npz`, 262144 rays), from the fibre face to the image surface, and writes every
ray's raw result. In the `from_zemax` folder:

```
uv run make_zemax_reference.py --pending --list     # the four, and what each will do
uv run make_zemax_reference.py light_guide_5mm_NA059_two_condensers light_guide_3mm_NA059_two_condensers light_guide_5mm_NA059_curved_side_first light_guide_5mm_NA059_three_lenses_250mm
```

(`--pending` does the same while nothing else is waiting.) Each takes a few minutes (the rays are
traced in chunks of 10000; the log says how far it has got). The script stops that design if the ray
set is not the one `zemax_analyses.json` records (wait for Dropbox), or if two test rays do not land
where a straight run through the gap puts them. It writes `as_exported/light_guide_rays_traced.npz`
and `light_guide_rays_run.json` (and `run.json` records the ray set's SHA-256 and the counts). Zemax
does not say how much light reaches a detector: that is counted afterwards, on the Mac.

## Physical Optics Propagation, the tie-breaker (evaluation #160)

Zemax's FFT and Huygens MTFs differ by more than S for three designs, so their MTF rows are
"Zemax unsure". Zemax's Physical Optics Propagation uses neither shortcut, so it may tell which
one RayCrafter should be near. The step is opt-in (a `"pop"` block in each design's
`zemax_analyses.json`: fields, sampling). The designs must already have been run (it adds a
`pop/` folder to their `Zemax_reference_output/` and changes nothing else):

```
uv run make_zemax_reference.py SMOD4.5 fold_SMOD45 asphere_ACL2520U --only pop --list   # what it will do
uv run make_zemax_reference.py SMOD4.5 fold_SMOD45 asphere_ACL2520U --only pop
```

It was written from the ZOS-API and ZOSPy documentation without Zemax at hand, and ran as written
on 2026-12-06 (OpticStudio 24.1.3, ZOSPy 2.2.0). Its Top Hat beam is round, but the input grid
OpticStudio chose (`AutoCalculateBeamSampling`) puts only 36 pixels across the pupil, and the result
could not referee (`log.md`, 2026-12-06). To try again, set the start array width by hand near the
pupil's size and raise the sampling, then run `python -m evaluation_tools.pop_comparison` to see
whether the MTF then stays inside the rays' cutoff. The irradiance of each field is written gzipped (`pop/field_<n>_irradiance.csv.gz`, about
15 MB of text before compression). It logs the POP
settings the installed OpticStudio offers, and any step that fails is recorded in
`pop/pop_run.json`, with the traceback in `pop/pop_run.log` (the others still run). Both are in
the repository folder, so Dropbox brings them back. The result is
shown on the design's page and not scored.

## A chessboard's image (evaluation #176)

40 designs that form an image have an `"image_simulation"` block in `zemax_analyses.json`. The step
images RayCrafter's 8 x 8 chessboard through the design's file as it is, at the primary wavelength,
three ways: Geometric Image Analysis (rays from an `.IMA` board), and Image Simulation of a `.BMP`
board, geometric and with diffraction. The script writes both pictures into Zemax's images folder
itself. Like POP, it is added to designs already run, and changes nothing else:

```
uv run make_zemax_reference.py --only image_simulation --list asphere_AL7560   # what it will do
uv run make_zemax_reference.py --only image_simulation <the designs>
```

The designs: `grep -l image_simulation ../../designs/*/*/zemax_analyses.json`. It was written from
ZOSPy 2.2.0's stubs without Zemax at hand. A setting this OpticStudio lacks fails that analysis
only, and the log lists the settings it does have. Each outcome is recorded in
`image_simulation/image_simulation_run.json`, with tracebacks in `image_simulation_run.log`. Try
one design first. The images are shown beside RayCrafter's on the design's page, and not scored.

Image Simulation's sampling is Zemax's default unless a design sets it (`"settings"` in its
`"image_simulation"` block; `--list` shows them). Its PSF window is `ImageSampling` pixels of the
bitmap, so a large blur needs a large one (evaluation #193). What Zemax held is read back into
`image_simulation_run.json`; a setting not held as given fails that analysis, its image kept.
Run again with `--only`, a step's earlier folder is moved whole to
`superseded/<date>_<step>_settings_changed/` first (removed at the end only if git has it), so nothing needs moving by hand.

## A spider checked with rays (raycrafter #393, #418)

Two designs have a `"spider"` block in `zemax_analyses.json` (`newtonian_200mm_f5_spider_0deg`,
`spider_bar_off_centre_ideal_f5`). After the design's standard run, the step traces the on-axis beam
as a grid of rays 600 across the entrance pupil (282,762 rays, in chunks) and counts those reaching
the image, and traces single rays aimed at points either side of a vane's edge, to the spider's
surface and to the image. It is part of a design's first run, and can be added to one already run:

```
uv run make_zemax_reference.py --only spider --list newtonian_200mm_f5_spider_0deg   # what it will do
uv run make_zemax_reference.py --only spider newtonian_200mm_f5_spider_0deg spider_bar_off_centre_ideal_f5
```

It was written without Zemax at hand, from the calls the script's other ray traces use, and has
not yet been run. Each outcome is recorded in `spider/spider_run.json`, with tracebacks in the log.

## Refractor objectives: each line's focus, and Zemax's optimiser (raycrafter #420)

Five designs (`refractor_*`) are objectives RayCrafter designs itself. Each has a `"chromatic"`
block: after the standard run, the step writes each wavelength's first-order and on-axis numbers,
Zemax's `AXCL` for every pair of wavelengths and its Chromatic Focal Shift (`chromatic/`). Two of
them (`refractor_achromat_4in_f10`, `refractor_triplet_4in_f7`) also have an `"optimise"` block: the
exported file is given to Zemax's local optimiser (damped least squares, automatic cycles), radii
and image distance varied, with the merit function of Zemax's wizard at the d line, the focal length
held and C and F at one focus, once for the RMS spot and once for the RMS wavefront
(`optimise/spot/`, `optimise/wavefront/`, each with the optimised `system.zmx`). It changes only
the copy Zemax has open, never the design's file. Both are part of a first run, and can be added
to one already run:

```
uv run make_zemax_reference.py --list refractor_achromat_4in_f10      # what it will do
uv run make_zemax_reference.py refractor_achromat_4in_f10 refractor_ed_4in_f7 refractor_triplet_4in_f7 refractor_achromat_12in_f4 refractor_triplet_4in_f4
uv run make_zemax_reference.py --only optimise refractor_triplet_4in_f7   # again, on a design already run
```

Five more (`sct_*`, raycrafter #421) are Schmidt-Cassegrains RayCrafter designs, run the same way
(`--pending` picks them up). `sct_8in_f10`'s `"optimise"` varies only the surfaces it names
(`radius_surfaces`: the corrector's front and the secondary) and the corrector's asphere terms
(`asphere_terms`, Par 2 to 4 of the even asphere), and holds no pair of wavelengths at one focus.

Both steps were written from ZOSPy 2.2.0's stubs and first run on 2026-12-18. Each part is tried
on its own; the wizard's settings, read back, are in `optimise/<criterion>/optimise_run.json`,
tracebacks in the log.

## Catalogue cylinders: each section's focal lengths (raycrafter #365)

Two designs (`cylinder_catalogue_expander_y`, `cylinder_catalogue_expander_x`) are anamorphic beam
expanders of Thorlabs cylinders. Zemax's `EFFL` and paraxial data are of the y-z section alone, so
each has a `"sections"` block: after the standard run, the step writes each section's (x-z and
y-z) effective and back focal lengths at every wavelength, by a paraxial ray and by a real ray near
the axis, and `EFLX` / `EFLY` (`sections/`). It was written on 2026-12-20 without Zemax at hand,
from Zemax's operand names, and has not yet been run; each number is tried on its own. It can be
added to a design already run:

```
uv run make_zemax_reference.py cylinder_catalogue_expander_y cylinder_catalogue_expander_x
uv run make_zemax_reference.py --only sections cylinder_catalogue_expander_y   # again, on its own
```

**The optimiser's limits (evaluation #217).** The first runs gave the optimiser no thickness
limits and a merit of 3 rings: on the triplet it bent the lenses through one another and
flattened the wavefront only at those 3 rings. The merit now has 6 rings (`rings`), and
`boundaries` gives Zemax's wizard the glass and air limits RayCrafter's own design keeps to (90 %
of them; the SCT's corrector only an edge of half its thickness). To re-run it on the three
designs, over their earlier output, which this re-run replaces on purpose:

```
uv run make_zemax_reference.py --only optimise refractor_achromat_4in_f10 refractor_triplet_4in_f7 sct_8in_f10
```

The commit of that output overwrites reference files, so it is made with
`SKIP=reference-output-unchanged` and the reason in its message (`CLAUDE.md`).

## Black-box lenses

The same command (`uv run make_zemax_reference.py SL50-2P2`). The vendor's archive (`.zar`) is
not in git: if the script says it is missing, download it from the page it names and save it
where it says (the design's `vendor/` folder). The script unpacks it with Zemax's own tool, which
puts the black box (`.ZBB`) in the `BlackBoxes` folder of Zemax's data folder, and loads the lens
file. A box of the same name already there is kept, not replaced: `run.json` records the size and
SHA-256 of the box Zemax traced. If the archive's box is not there, nothing is analysed.

A vendor that gives no archive but loose files (`Cousa`: `Cousa_BlackBox.zmx`, `.ZBB` and `.ZDA`
from <https://pacificoptica.com/Cousa_BlackBox.zip>) is run the same way. The design names the files
(`zmx`, `zbb`, `zda`, with `zbb_source` and `vendor_sha256`); the script copies the lens file and
`.ZDA` to a temporary folder (the vendor's are never written to), places the `.ZBB` in `BlackBoxes`
by the same rule (kept if the same, refused if a box of that name differs), and records all three
files' size and SHA-256 in `run.json`. It refuses a file that is not the one in `vendor_sha256`. Cousa's
file is changed in one place, by the script: its SEAWATER (the tissue behind the coverslip) is set to
a model glass fitted to RayCrafter's water (`replaced_glass`), every value read back; `run.json`
carries a warning that says so.

A black box inside a system (`LSM54-850-in-system`) uses its box's archive, in that design's
`vendor/`. The script inserts the other lenses behind the box itself, from `inserted_surfaces`
in the settings, and stops if Zemax does not take a value; nothing is done by hand.

## A bench with a vendor's black box (`cousa_with_*_scan_engine`)

Designs in `designs/from_raycrafter/` whose `.raycrafter` has a vendor's black box on its bench
(a scan engine in front of Pacific Optica's Cousa). The commands are the ordinary ones:

```
uv run make_zemax_reference.py cousa_with_achromat_scan_engine cousa_with_paraxial_scan_engine --list
uv run make_zemax_reference.py cousa_with_achromat_scan_engine cousa_with_paraxial_scan_engine
```

(`--pending` does the same while nothing else is waiting.) RayCrafter cannot write a black box to
a `.zmx`, so the committed `.zmx` has three flat surfaces in air where the box goes, each with a
comment `BLACK BOX PLACEHOLDER <part>: ...`. The design's `black_box_files` names the black-box design that holds the vendor's
files (`{"Pacific Optica Cousa": "../../blackbox/Cousa"}`: its `vendor/` folder, the same files
and SHA-256 checks as the Cousa run). The script stages them as for Cousa (the vendor's files are
never written to; the `.ZBB` is placed in `BlackBoxes` by the same rule), then writes the exported
file with the vendor's input plane, black-box surface and output plane in place of the
placeholder, in a temporary folder, and gives *that* to Zemax (`black_box_splice.py`). It stops
if the vendor's two gaps are not the ones RayCrafter's box has, or if the file's placeholders and
`black_box_files` do not name the same parts. `run.json` records the vendor files, the box Zemax
traced (`archive.black_box_files`) and the size and SHA-256 of the file Zemax was given
(`archive.spliced`). The vendor's stop mark is dropped (the bench's own surface is the stop); its
10 mm circular aperture on the input plane stays. Unlike other exports, no
`as_exported/saved_by_zemax.zmx` is kept: it would hold the vendor's surfaces. Nothing is done by
hand.

## Three vendors' black boxes behind a scanner (`scan_system_SL50_TL200_Cousa`)

One design in `designs/from_raycrafter/`: two ScannerMAX Saturn 5B-5mm galvos, then Thorlabs' SL50-2P2 scan
lens, its TL200-2P2 tube lens turned round, and Pacific Optica's Cousa, each box a placeholder in the
exported file as above, spliced before Zemax loads it. Three things are new and none has run in Zemax:

- **Several boxes.** `black_box_files` names each; the vendors' three archives and the Cousa download must
  be in the black-box designs' `vendor/` folders (`SL50-2P2`, `TL200-2P2`, `Cousa`); the script stops, saying
  where to download, if one is not.
- **The tube lens turned round** is the vendor's *Forward* archive of the same lens
  (`TL200-2P2-Zemax-ZAR---Forward-Black-Box.zar`, box `TL200-2P2.ZBB`), not the Reverse one the
  `TL200-2P2` design uses. Its entry in `black_box_files` names it (`{"design": ..., "zar": ..., "zmx": ...}`).
  Its black-box surface is where the light enters; the vendor's object surface in front of it is kept with
  no gap. The script checks the box's length (38.55 mm) against RayCrafter's.
- **A check on the loaded file** (`zemax_box_check.py`): Zemax must hold one black-box surface for each box,
  report no status message, and trace a chief ray and four half-pupil rays to the image (the step
  "as_exported black boxes: status and check rays"; a failure is listed at the end and the rest still runs).

```
uv run make_zemax_reference.py --pending --list     # scan_system_SL50_TL200_Cousa: no run yet
uv run make_zemax_reference.py scan_system_SL50_TL200_Cousa
```

Eleven configurations (the scan positions), each analysed as in the Cousa benches: expect a long run. The
design's `zemax_analyses.md` has RayCrafter's expected numbers and what counts as a pass. Wait for Dropbox
afterwards; nothing else is to be done by hand.

## Cousa: the Zemax steps, in order

Cousa (Pacific Optica, a loose download) needs these runs. Each folder is the one named in
PowerShell's `cd`; wait for Dropbox after each, and go on only if the one before worked.

```
cd "<project folder>\evaluation\evaluation_tools\from_zemax"
uv run make_zemax_reference.py Cousa --list                  # 1. what it will do (no Zemax)
uv run make_zemax_reference.py Cousa                         # 2. Zemax_reference_output/
uv run save_zemax_layouts.py Cousa                           # 3. Zemax_layouts/ (2D layout)

cd "<project folder>\evaluation\evaluation_tools\blackbox"
uv run probe_blackbox.py --design Cousa                      # 4. blackbox_files/probe_output/Cousa/probe.json
uv run sample_blackbox.py --design Cousa --range             # 5. blackbox_files/samples_range/Cousa/infrared/ and visible/
uv run probe_blackbox.py --design Cousa --transmission       # 6. blackbox_files/probe_output/Cousa/transmission.json
```

Step 6 (raycrafter #289) asks only whether Zemax models any loss in the box: it traces rays through
it, polarised and unpolarised, at the surrogate's 16 wavelengths and prints a short reading at the
end. It needs no new files and changes nothing else. Send back `transmission.json`, or the printed
lines if it fails (`failed` in the file has the traceback of every step that did).

Step 2 should show, in `own_fields/fields.csv` (on axis): effective focal length about 20 mm (or
about 26.5 mm, 20 x the water's 1.327, if Zemax gives it in image space), entrance pupil diameter
20 mm, image-space and working F/# about 1.0 (NA 0.5), and the 20.006 mm of air to the coverslip
(`surfaces.csv`, surfaces 3 to 4). `run.json` should have no failed step and one warning, the
glass replacement (SEAWATER by water, with the values read back); a second, saying Zemax counts
other wavelengths than 0.91, 0.92 and 0.93 um, is a result: keep it.
`glass_indices.csv` should give the replaced glass 1.3267 at 0.92 um. If step 2 stops at once
with "Zemax refused the model glass on surface 7" (the image surface also holds SEAWATER in the
file), nothing was analysed: send that message.
Step 5 samples Cousa in two runs (two "bands", as Zemax holds 24 wavelengths at most): the infrared
(0.80 to 1.30 um, 16 wavelengths) and the visible (0.40 to 0.78 um, 16), each to a beam radius of
13 mm and fields to 7 degrees (so that the objective can be used backwards, collecting from a point
2 mm off the axis: raycrafter #299). Each run first checks every wavelength with a few rays and
stops with the wavelength named if the box refuses one. If the box refuses only the shortest
visible wavelengths (its glass data may not reach 0.40 um), the script finds the shortest that
works, in steps of 5 nm, samples from there and says so in a `WARNING` line, repeated at the end:
nothing is then to be done by hand; send back the whole output. It stops, with a message to send
back, if the box refuses everything in the visible, or a wavelength in the middle of it. The
earlier 16-wavelength run took about 18 minutes, so expect 30 to 45 minutes for both bands. A good
run ends with `Finished: 1 of 1 lenses sampled.` and no `FAILED`; after that, wait for Dropbox.

Fitting and checking need no Zemax and are done afterwards on the Mac (they run on any computer, from the repository's folder):

```
cd "<project folder>\evaluation"
uv run python -m evaluation_tools.blackbox.fit_blackbox blackbox_files/samples_range/Cousa blackbox_files/probe_output/Cousa/probe.json blackbox_files/surrogates_range/Cousa.json --transfer-order 12
```

(`--transfer-order` is 12 for Cousa and 8 for SL50-2P2, TL200-2P2, LSM04-BB and LSM54-850: log 2026-12-26.)

It merges the two bands' samples, fits every wavelength, chooses how wavelengths in between are
interpolated (one band if its leave-one-out check passes, otherwise each band on its own, the
bands meeting at a shared wavelength so there is no gap, with a check across that edge), checks
the result against Zemax's own reference rays (the file's pupil and fields, at every wavelength),
and ends with `FIT PASS` or `FIT FAIL` (exit status 1) with each worst error against its limit
(0.1 um in the image, 0.01 waves in the path; evaluation #33). RayCrafter's packaged Cousa is then
replaced by `blackbox_files/surrogates_range/Cousa.json` with RayCrafter's
`scripts/make_catalogs.py --vendor Whitebox` (a folder `black_boxes/` holding that file and the
other three surrogates); see log.md, "Cousa in the visible".

## Cousa to 5 degrees: `Cousa_wide_field`

A second run of the Cousa at 0, 3, 4, 5 and -5 deg (the 3 deg repeats `Cousa`'s as an overlap
check; the vendor's file stops at 3 deg and calls +-5 deg usable). `Cousa`'s own output is not
touched: this is a separate design (the PC needs `Cousa\vendor\`, as for `Cousa`'s own run) with its own `Zemax_reference_output/`, using `Cousa`'s
`vendor/` files. One command, about as long as `Cousa`'s step 2 (about 20 to 40 minutes: five
fields with Huygens PSFs and MTFs):

```
cd "<project folder>\evaluation\evaluation_tools\from_zemax"
uv run make_zemax_reference.py --pending --list              # lists Cousa_wide_field
uv run make_zemax_reference.py Cousa_wide_field              # Zemax_reference_output/ of that design
```

Success: it ends with no `FAILED`, `run.json` has the one SEAWATER warning, and
`designs\blackbox\Cousa_wide_field\Zemax_reference_output\own_fields\` has `field_+0_deg`,
`field_+3_deg`, `field_+4_deg`, `field_+5_deg` and `field_-5_deg`. Wait for Dropbox; do not run
`git pull` on the PC. On the Mac, `python -m evaluation_tools.blackbox.reference_overlap Cousa
Cousa_wide_field +3_deg` must say `OVERLAP PASS` before 4 and 5 deg are used.

The first run (2026-12-13) was at the file's own 0 to 3 deg: `fields_y` was only checked, not
set. `own_fields.set_fields` now sets them. Delete that run's `Zemax_reference_output\` before
running again (it was never committed), and check the folders above are there.

## Cousa's water, refitted (evaluation #272, raycrafter #569)

`Cousa` and `Cousa_wide_field` (in `designs/blackbox/`) are asked for again: the model glass that
stands in for the file's SEAWATER is refitted to RayCrafter's water (nd 1.33375, Vd 68.75, dPgF
-0.240; it was 1.33366, 64.3, -0.190 and missed the water by 7e-6 at 0.91 and 0.93 um). Nothing
else is new. The settings changed, so `--pending` lists exactly these two and moves each old
output to `superseded/<date>_settings_changed/` before writing the new one. Pull the Dropbox
checkout first. In the `from_zemax` folder:

```
uv run make_zemax_reference.py --pending --list     # the two, "settings changed ... replaced_glass"
uv run make_zemax_reference.py --pending
```

Each design's `zemax_analyses.md` has the numbers expected. The pass for `Cousa`: "Rays at the image,
ray by ray: slope" below 1e-6 at 0.91, 0.92 and 0.93 um (predicted at most about 2.6e-7; before,
2.57e-6). If it stays near 2.5e-6, the finding of #272 is wrong. Until then the `Cousa` page
waits ("Awaiting a Zemax run of the changed system"), as the old run is retired
(`progress/retired.json`). Afterwards, on any machine, `python -m
evaluation_tools.blackbox.reference_overlap Cousa Cousa_wide_field +3_deg` must say `OVERLAP PASS`.

Done on 2026-12-24: the slopes are 7.4e-8, 2.3e-7 and 1.5e-7 at 0.91, 0.92 and 0.93 um (Match),
and the overlap check passes. Nothing here needs running again.

## The LSM54-1050

A black box (Thorlabs' scan lens for 1050 nm), run on 2026-12-27. The PC needs
`designs\blackbox\LSM54-1050\vendor\LSM54-1050-Zemax-ZAR---Forward-Black-Box.zar`. One command:

```
cd "<project folder>\evaluation\evaluation_tools\from_zemax"
uv run run_zemax_session.py LSM54-1050 --list     # five steps, all of this lens (no Zemax needed)
uv run run_zemax_session.py LSM54-1050
```

The steps are the probe, the probe's transmission, the samples for the fit (to 24 degrees), the layout
picture, and the reference run. It should end with `5 of 5 steps worked`; the design's `zemax_analyses.md` has the numbers
expected and what counts as a pass. Afterwards, on any machine:

```
uv run python -m evaluation_tools.blackbox.fit_blackbox blackbox_files/samples_range/LSM54-1050 blackbox_files/probe_output/LSM54-1050/probe.json blackbox_files/surrogates_range/LSM54-1050.json --transfer-order 8
```

## The beam expanders

Thorlabs' GBE beam expanders, 2x to 20x with three coatings (raycrafter #628). Each file holds two black boxes, which are
probed and sampled one at a time. The GBE02-B has been run; the other 17 have not. The PC needs each one's archive, e.g.
`designs\blackbox\GBE05-A\vendor\GBE05-A-Zemax-ZAR.zar`. One command for all of them:

```
cd "<project folder>\evaluation\evaluation_tools\from_zemax"
uv run run_zemax_session.py --expanders --list     # what is waiting (no Zemax needed)
uv run run_zemax_session.py --expanders
```

The steps of each are the probe, the probe's transmission, the samples for the fit and the layout picture; one more step
does the reference runs of them all. For the 17 that is 69 steps, and it should end with `69 of 69 steps worked` (the
GBE02-B alone took four minutes). A step that fails does not stop the others, and the command can be run
again: it does only what is still waiting. To run only some, name them instead: `run_zemax_session.py GBE05-A GBE05-B`.
Each design's `zemax_analyses.md` has the numbers expected and what counts as a pass. Afterwards, on any machine,
for `input` and for `output` of each:

```
uv run python -m evaluation_tools.blackbox.fit_blackbox blackbox_files/samples_range/GBE02-B_input blackbox_files/probe_output/GBE02-B_input/probe.json blackbox_files/surrogates_range/GBE02-B_input.json --transfer-order 8
```

## The Avocado

An objective whose file holds two black boxes with the stop between them, sampled as one lens
(`blackbox/boxes_as_one.py`). Not run yet, and the first file of this kind. The PC needs the maker's archive,
`designs\blackbox\Avocado\vendor\Avocado_20261231_BB_confidential.zar` (not a public download).

```
cd "<project folder>\evaluation\evaluation_tools\from_zemax"
uv run run_zemax_session.py Avocado --list     # five steps, all of this lens (no Zemax needed)
uv run run_zemax_session.py Avocado
```

The steps are the probe, the probe's transmission, the samples for the fit (to 14 degrees, in two bands), the
layout picture, and the reference run. It should end with `5 of 5 steps worked`. If "boxes as one" fails, the
message says what Zemax did not take: hand over the log and change nothing by hand. The design's
`zemax_analyses.md` has the numbers expected and what counts as a pass. Afterwards, on any machine:

```
uv run python -m evaluation_tools.blackbox.fit_blackbox blackbox_files/samples_range/Avocado blackbox_files/probe_output/Avocado/probe.json blackbox_files/surrogates_range/Avocado.json
```

## Pictures of the layout

`uv run save_zemax_layouts.py` saves Zemax's 3D layout of every folded design made in RayCrafter,
and the 2D layout (Cross-Section) of every black-box lens, opened from the vendor's archive in its
`vendor/` (or of the designs named), to its `Zemax_layouts/`. It needs OpticStudio 2024 R1 or later.

## If something fails

- **"Zemax has no data for: BK7 ..."**: that glass is not in the catalogues of this PC. Nothing was
  analysed, on purpose. Find the catalogue that has it, or say so; do not substitute another glass.
- **Connection or licence error**: send the output. It needs a licence that allows the ZOS-API.
- **Any other `FAILED`**: send `run.log`. Usually one name to correct.
- To run again: add `--overwrite`. The earlier run is replaced if git has it, else moved to `superseded/`.

## A new design

Write its `zemax_analyses.md` (what and why) and `zemax_analyses.json` (settings):

| Key | What |
|---|---|
| `zmx` | the file; for a black-box lens, the lens file inside the archive |
| `zar`, `zar_source` | black-box lenses: the vendor's archive (relative to the design, in the git-ignored `vendor/`) and the page it is downloaded from |
| `zmx`, `zbb`, `zda`, `zbb_source`, `zbb_zip_sha256`, `vendor_sha256` | black-box lenses downloaded as loose files, instead of `zar`: the lens file, the box and the `.ZDA` (each relative to the design, in `vendor/`; `zda` optional), the download, the zip's SHA-256 (a record) and `{"zmx": ..., "zbb": ..., "zda": ...}` SHA-256s the files must have (checked before a run) |
| `replaced_glass` | `{from, surfaces, nd, vd, dpgf, to, reason}`: the file's glass `from` on `surfaces` is set to a model glass, every value read back, and `run.json` warns of it (`zemax_replaced_glass.py`). The numbers are those of `raycrafter.core.zmx_media.model_glass_for` for the design's wavelengths, as RayCrafter's own export writes water |
| `own_fields.wavelengths_um` | the wavelengths Zemax should count as in use (a file keeps unused ones); a warning if it counts others |
| `inserted_surfaces` | `{after_surface, thickness_mm, surfaces}` (evaluation #34): surfaces inserted behind `after_surface` (in air), which is given the gap `thickness_mm`, each `{thickness_mm, radius_mm, material, comment, semi_diameter_mm}` (only `thickness_mm` needed; a semi-diameter is fixed, with a floating aperture). Every value is read back; `run.json` warns that the file was changed (`zemax_inserted_surfaces.py`) |
| `black_box_files` | a design made in RayCrafter whose bench has a vendor's black box: `{part number: black-box design}` (e.g. `{"Pacific Optica Cousa": "../../blackbox/Cousa"}`). The design's `.zmx` has a placeholder for each box; the script replaces it by the vendor's surfaces from that design's `vendor/` files before Zemax loads the file (`black_box_splice.py`, `zemax_archive.py`) |
| `as_authored.angle_surface` | the coordinate break the configurations turn (its tilt about x) |
| `as_authored.detailed_angles_deg` | the angles that get maps, PSF and MTF |
| `field_sweep` | leave out if the file has its own fields. `configuration` with the galvo straight, `galvo_surface`, `set_thickness_mm`, `stop_surface`, `fields_y_deg`, `also_flat_image` |
| `as_exported` | designs made in RayCrafter, instead of the three above: the field type, fields, aperture, wavelengths and afocal setting Zemax should find in the file. `also_float_by_stop_size` records the f-numbers again with that aperture type |
| `own_fields` | for a file with its own fields: `field_type`, `fields_y` (a check, unless `set_fields`: then the file's fields are given these values, and with `add_missing_fields` those it lacks are added; Optiland is given the same); `also_afocal` repeats it with "Afocal Image Space" ticked; `also_ray_aiming`, a list of `"off"`, `"paraxial"` and `"real"`, repeats it with each ray aiming |
| `glass_catalogues_added` | catalogues Zemax loads beside those on the file's GCAT line, where the file names glasses from catalogues it does not list (a warning in `run.json` says so) |
| `as_exported.apodization` | the apodization Zemax should find, `type` and `factor`; `also_set_apodization` repeats the analyses with it set through Zemax |
| `as_exported.also_quick_focus` | Zemax's Quick Focus, and the thickness it gives |
| `as_exported.also_paraxial_opd_mode_0` | repeats everything with every Paraxial surface set to OPD mode 0 through the ZOS-API (the export has mode 1; raycrafter #217) |
| `as_exported.also_each_configuration`, `configurations` | a design with a scanning mirror part way along the path (one configuration per scan position, raycrafter #387): system `as_exported_configurations` goes through every configuration and writes each field's numbers and rays (`configurations.csv`, `rays_at_image.csv`) and its beam's analysis windows (`configuration_<n>/field_<angle>_deg/`); each scanner's break tilt (`PRAM`) is read back in every configuration, with a warning if it is not the operand's value or never changes, and one if the file has other than `configurations` of them (`zemax_configurations.py`) |
| `own_fields.also_each_configuration`, `configurations` | a file with its own configurations (raycrafter #524): system `own_fields_configurations` saves the file as Zemax writes it, then makes each configuration current and writes `configuration_<n>/system.json` (its surfaces, fields, wavelengths, aperture and each coordinate break's parameters), each field's numbers and rays (`configurations.csv`, `rays_at_image.csv`), with a warning if every configuration is the same (`zemax_configurations.py`). With `also_afocal` too: system `own_fields_afocal_configurations`, each configuration with "Afocal Image Space" ticked, its numbers, rays and every analysis window of each field (`configuration_<n>/field_<angle>_<unit>/`, raycrafter #596) |
| `sampling.geometric_mtf` | Zemax's Geometric MTF at each beam: `true` (Zemax's own settings, to `mtf_max_per_mm`) or `{max_per_mm, sample_size, multiply_by_diffraction_limit}`, each set through the ZOS-API (`SampleSize`, `MultiplyByDiffractionLimit`; raycrafter #560) |
| `sampling.encircled_energy` | Zemax's Diffraction Encircled Energy at each beam (`diffraction_encircled_energy`, FFT, sampled as `fft_pupil`, at Zemax's default reference): an obstructed pupil (raycrafter #374) |
| `sampling.huygens_mtf` | Zemax's Huygens MTF at each beam: the reference for RayCrafter's MTF where it can be trusted (evaluation #86, #260). Ask for it where the FFT MTF is an approximation: the image away from the focus, or rays that depart from a plane in (px, py) by over 0.005; not with an odd number of mirrors (#84). Light outside the window raises the curve by about 0.4 / (cutoff x window): keep that under 0.0025. Pupil and image sampling as the Huygens PSF's; the image pixel is that of Nyquist at `mtf_max_per_mm` unless `huygens_mtf_image_delta_um` says |
| `sampling.huygens_mtf_pupil`, `huygens_mtf_image` | the Huygens MTF's own pupil and image sampling (default: the Huygens PSF's). The MTF is the transform of the PSF on a window of image samples x pixel, so its frequency step is 1/window: `huygens_trust.py` scores it only for a step of at most 10 cycles/mm and a window of at least twice the spot (#86) |
| `sampling.fft_psf` | Zemax's FFT PSF at each beam (its text has no Strehl ratio; the grid's largest value is it, `zemax_reference.fft_psf_peak`): `true` (pupil and image sampled as `fft_pupil`) or `{"pupil": ..., "image": ...}` (evaluation #84) |
| `sampling.rays_at_paraxial_surface` | at each Paraxial surface, the rays of every field (the pupil points of `rays_at_image.csv`): position on it and on the surface before it, direction before and after the surface, Zemax's optical path (`OPTH`) to the surface before and to it, and the OPD the batch ray trace gives there (`rays_at_paraxial_surface_<n>.csv`; raycrafter #233) |
| `sampling.sagittal_fan_points` | an odd number: a sagittal-only fan of rays at the image, with OPD, at each field (`rays_at_image_sagittal_fan.csv`) |
| `footprint` | a list of `{surface, label, raycrafter: {element, surface}}`: at each Zemax surface, in `as_exported`, Zemax's Footprint Diagram (all fields, the primary wavelength) as `footprint_surface_<n>.txt` (Ray X and Y Minimum and Maximum, Maximum Radius) and the 121 rays round each field's pupil rim traced to the surface (`footprint_rim_rays_surface_<n>.csv`); `raycrafter` says which element and face RayCrafter's `Bench.footprint_diagram` is asked for (raycrafter #238). The analysis is `AnalysisIDM.FootprintSettings`, which has no settings object in the ZOS-API, so its surface, field (0, all) and wavelength are set in its settings file (`FOO_SURFACE`, `FOO_FIELD`, `FOO_WAVELENGTH` through `ModifySettings`, as a ZPL macro does); if Zemax refuses one, that step fails and the rim rays are still written |
| `evaluation_plane` | `{z_mm, after_surface, distance_mm, afocal_image_space, truncated, whole_design}` (raycrafter #245): a dummy surface is inserted `distance_mm` behind `after_surface` (in air; `evaluation_plane_placement.py` works both out from `z_mm` and a test checks them). `truncated`: system `as_exported_evaluation_plane`, every surface between the dummy one and the image deleted and the dummy's thickness set to 0, so that the image (made flat; it must have no aperture) is at the plane (needs the stop in front), Afocal Image Space set as `afocal_image_space`, then everything `as_exported` does. `whole_design`: system `as_exported_evaluation_plane_whole_design`, the whole system kept, with the rays of every field traced to the dummy surface and the Wavefront Map, FFT MTF and FFT PSF taken there (their `Surface` setting; the other analyses have none) |
| `sampling.mtf_diffraction_limit` | a second FFT MTF with Zemax's diffraction limit |
| `huygens_defocus` | Huygens PSFs of one field with the image moved by each of `defocus_mm`, for each of `variants` (`huygens_integral` or `stop_surface`, or neither): `--only huygens_defocus` (`zemax_huygens_defocus.py`, raycrafter #558) |
| `index_wavelengths_um` | wavelengths at which the index after every surface is tabulated (with `own_fields`); a model glass is also tabulated with its dPgF set to 0 |
| `sampling` | rings of rays, pupil and image sampling, MTF range, focus range. Optional: `skip` (names of analyses), `zernike_pupil`. `huygens_image_delta_um` may be a list, one for each field |

A design with its own fields and one configuration (SMOD4.5, `twinkle_collection`) needs a small
addition to the script first: `as_authored` takes its one field on axis only.

## Which intersection with a parabola (`parabolic_scan_engine`, raycrafter #367)

One design has a `"probe"` block: other exports of it (`probes/`) are loaded and traced on the
axis, to find one that Zemax traces as meant. The expected numbers and the pass rule are in the
design's `zemax_analyses.md`. It adds `probe/` to the run that is there and has not yet been run:

```
uv run make_zemax_reference.py --only probe parabolic_scan_engine
```

## A rectangular aperture and glass block (raycrafter #23)

`rectangular_aperture_and_block` (in `designs/from_raycrafter/`), an ordinary run with no new step. Its
`zemax_analyses.md` has RayCrafter's expected numbers and the pass rule. In the `from_zemax` folder:

```
uv run make_zemax_reference.py rectangular_aperture_and_block --list
uv run make_zemax_reference.py rectangular_aperture_and_block
```

## Huygens MTF of eleven designs (evaluation #260 and #275, raycrafter #567)

**Run on 2026-12-24.** The Huygens MTF is the reference for RayCrafter's MTF. These designs had none, or one
on too coarse a pupil. An ordinary run with no new step; the Huygens MTFs (512 x 512) are the slow part. Each old
output is moved to `superseded/<date>_settings_changed/`. In the `from_zemax` folder:

```
uv run make_zemax_reference.py --pending --list     # the eleven, and why each is pending
uv run make_zemax_reference.py --pending
```

Not asked for on a design with an odd number of mirrors (`fold_one_up`, `fold_one_away`,
`fold_clipping_mirror`): Zemax's Huygens PSF has the wrong sign there (evaluation #84), and so has its MTF.


## A curved image replaced by its tangent plane (evaluation #264): a test, run by name

First run on 2026-12-25, with no failed step. Not picked up by `--pending` (it is added to the run of
`conic_image_paraboloid_r4` that exists, in `Zemax_reference_output/tangent_plane_image/`, and changes nothing else):

```
uv run make_zemax_reference.py conic_image_paraboloid_r4 --only tangent_plane_image --list
uv run make_zemax_reference.py conic_image_paraboloid_r4 --only tangent_plane_image
```

For 5 and 10 degrees in turn, from the file afresh, through Zemax (`zemax_tangent_plane.py`): the gap in front of the
image is shortened by the sag where the chief ray meets the paraboloid (P), a coordinate break (decentre y 8.656909 /
16.946449 mm, tilt about x -12.4955 / -24.8250 degrees) is put in front of the image, and the image is made a flat
Standard surface. Zemax's status is read after each change and must be Okay, with five rays traced (`require_okay`);
Zemax's global matrix must put the new image at P along the paraboloid's normal, and the chief ray must meet it at its
vertex. Then Zemax's FFT MTF, Huygens MTF and Huygens PSF of that field, with the design's own settings, in
`tangent_plane_image/field_+5_deg/` and `field_+10_deg/` (with `system.zmx`, `system.json`, `tangent_plane.json`); and the
same three on the paraboloid at 0 degrees (`paraboloid_field_+0_deg/`), as a control. The design's `zemax_analyses.md` has the question, the predictions and what each outcome means.

## The Huygens integral, finite objects, the stop on the galvo, POP on a stop behind a plane, the RMS method (evaluation #288 #269 #275 #294, raycrafter #570 #572)

**Run on 2026-12-24** (19:00 to 20:33; the Olympus objectives were stopped, #294). The three forced-integral runs (1.
below) were tests for #288: they are kept in each design's `superseded/2026-12-24_huygens_integral_test/`, and the Auto
runs they replaced are the references again (`log.md`, 2026-12-24).

Written on 2026-12-24 **without Zemax at hand**, from ZOSPy 2.2.0's stubs and the calls the script already makes. Every step that changes a system **reads Zemax's own status afterwards** (empty or "Okay") **and traces
the chief ray and four rays at half the pupil to the image**, and stops with Zemax's message if either fails
(`zemax_variants.require_okay`): an invalid system traces no rays, which would look like a failure of RayCrafter. Every
value set is read back. A step that fails is named in `run.json` (or `<step>/<step>_run.log`) and the rest still run.

**1. Designs that need a full run (`--pending`).** Their settings changed, so each old output is moved to
`superseded/<date>_settings_changed/` first. `--pending --list` lists exactly these six:

- `immersion_collimated_from_water`, `mtf_far_from_focus_f50`, `immersion_object_under_coverslip`
  (`sampling.huygens_integral`, #288): the Huygens integral set to `ForceSpherical`, `ForcePlanar`, `ForcePlanar` through
  `SystemData.Advanced.HuygensIntegralMethod` on every load of the file, read back as `Spherical` / `Planar`
  (`system.json` has `huygens_integral`). Predicted on-axis Huygens Strehl: 0.2504 (was 0.2616), 0.2732 (was 0.3294),
  0.9589 (was 0.961). The pupil of `immersion_collimated_from_water` is back at 128 x 128.
- `objective_olympus_xlumplfln20xw`, `objective_olympus_lumplfln40xw` (`sampling.rms_method`: `RectArray`, #294): the RMS
  analyses use the rectangular array instead of Gaussian quadrature, which traced rays the file cannot take and aborted
  the three `RMSField` steps. Expected: they succeed, RMS spot near 72 / 56 / 80 urad at 0 / 0.33 / 0.66 mm
  (xlumplfln20xw), on-axis RMS wavefront about 0.18 waves; if one still aborts, put its name under `sampling.skip`.
- `conic_image_paraboloid_r4` (`sampling.geometric_mtf`, raycrafter #570): Zemax's Geometric MTF on the curved image.

**2. Steps added to a design already run (`--only`).** They write a folder of their own and change nothing else:

```
uv run make_zemax_reference.py US02158507-1 --only finite_object --list
uv run make_zemax_reference.py US02158507-1 --only finite_object
uv run make_zemax_reference.py twinkle_scan_lens --only stop_on_galvo
uv run make_zemax_reference.py evaluation_plane_stop_behind --only pop
```

- `finite_object` (raycrafter #572): the file at its own fields with the object 300 mm away and ray aiming `off` and
  `real`, each system loaded afresh, saved as `system.zmx` and analysed as `own_fields` (`finite_object/object_300mm_aiming_<setting>/`).
- `stop_on_galvo` (#269): the galvo scan with a flat image and the stop moved from surface 16 to the galvo mirror
  (surface 4) (`stop_on_galvo/as_authored_flat_image/`, `moved_stop.json` says where the stop was). Predicted RMS
  wavefront at galvo 0 to 8 degrees: 0.073021, 0.073660, 0.075593, 0.078852, 0.083476, 0.089496, 0.096926, 0.105765, 0.116024
  waves.
- `pop` (#275): POP of fields 1 and 2 on 2048 points, the start array set to 14 pupil diameters by hand, the image
  grid written whole, about 24 MB a field (`pop/`). Afterwards, on any machine,
  `uv run python -m evaluation_tools.pop_comparison designs/from_raycrafter/evaluation_plane_stop_behind` says whether it can referee.

Each design's `zemax_analyses.md` has what is asked, why, and what each outcome means.

## Floating stops inside the system and filled in part; Seidel of a vergent beam (raycrafter #563, #564, #539)

Seven new designs, ordinary runs (no new step); `--pending --list` lists exactly these:

```
uv run make_zemax_reference.py --pending --list
uv run make_zemax_reference.py --pending
```

- `floating_stop_back_face_diam5_clap12p7` (#563, in `designs/from_zemax/`): the #557 probe with the stop on the lens's
  back face, DIAM 5 under CLAP 12.7.
- `partly_filled_stop_lens_back_face`, `partly_filled_stop_aperture_in_front`, `partly_filled_stop_aperture_behind`,
  `partly_filled_stop_oap_disc` (#564): Save ZMX of a stop the fields fill to 0.6 of its radius, with a footprint at the
  stop for the first three. Afterwards, on any machine, `uv run python -m evaluation_tools.from_zemax.floating_stop_fill`
  says which size Zemax fills, for these and the #563 probe.
- `seidel_converging_beam_LA1509-A`, `seidel_beam_through_focus_LA1509-A` (#539): a beam with vergence launched in front
  of an LA1509-A; Zemax's `seidel.txt` decides.

Each design's `zemax_analyses.md` has the numbers expected and what each outcome means.

## Front stops with a finite object; POP past a rim; Relative Illumination (raycrafter #572, #581; evaluation #194)

All run on 2026-12-25 (OpticStudio 24.1.3, no failed step); nothing here is waiting. Each design's `zemax_analyses.md` has the
numbers expected, the pass rule and the result. Nothing is set or read by hand. In the `from_zemax` folder:

```
uv run make_zemax_reference.py --pending --list
uv run make_zemax_reference.py front_stop_curved_object_na front_stop_flat_finite_object front_stop_curved_f_number
uv run make_zemax_reference.py fold_periscope --only pop
uv run make_zemax_reference.py cousa_with_paraxial_scan_engine FTH100-1064 --only relative_illumination
```

(`--pending` runs the first line's three too, with anything else that is waiting; the `--only` lines are never picked up by it.)

- `front_stop_*` (raycrafter #572, in `designs/from_zemax/`): which pupil real ray aiming fills on a front stop. Ordinary runs;
  aiming off is the `finite_object` step (run before, on `US02158507-1`), which checks Zemax's status and five rays. Afterwards,
  on any machine, `uv run python -m evaluation_tools.from_zemax.front_stop_fill` says which.
- `fold_periscope --only pop` (raycrafter #581): POP of field 2, 2048 points; about 20 MB is written. The step has run before.
- `--only relative_illumination` (evaluation #194): the step has now run on both designs. It reads Zemax's status, traces five
  rays, then runs Relative Illumination at 50, 100 and 200 rays across the pupil, each setting read back. Zemax held all three
  but gave one and the same curve, so a single density is enough next time. A density
  OpticStudio does not take fails alone (`relative_illumination_run.json` says what it held, or its error). Both designs need the vendor
  files their earlier runs used (`designs/blackbox/Cousa/vendor/`, `designs/blackbox/FTH100-1064/vendor/`).

## The light sent back through the same lenses; a PSF out of focus (raycrafter #588, #558)

Written and run on 2026-12-25. Two new designs (ordinary runs) and one added step, `huygens_defocus`
(`zemax_huygens_defocus.py`), about 5 minutes together. `run_zemax_session.py` lists them with whatever else is waiting; with
the designs named it does only these:

```
uv run run_zemax_session.py send_light_back_telescope send_light_back_tilted immersion_object_under_coverslip --list
uv run run_zemax_session.py send_light_back_telescope send_light_back_tilted immersion_object_under_coverslip
```

- `send_light_back_telescope`, `send_light_back_tilted` (#588): the second has a coordinate break with the order flag 1.
  Afterwards, on any machine, `uv run python -m evaluation_tools.from_raycrafter.return_pass_check` says whether the axis is
  back behind it and the chief rays land where RayCrafter puts them.
- `immersion_object_under_coverslip` (#558): 12 Huygens PSFs, in focus and out of it, with the integral on Auto, forced
  planar, and with the stop moved to the lens. Afterwards
  `uv run python -m evaluation_tools.from_raycrafter.huygens_defocus_check` says whether RayCrafter's fix is confirmed.

Each design's `zemax_analyses.md` has the numbers expected and the pass rule.

## Tolerancing, stage B (raycrafter #257)

Written on 2026-12-26. Two added steps on three designs that have been run before; nothing of the earlier runs is replaced.
About 2 minutes (stage A took 0.8 s a file, and there are 64):

```
uv run run_zemax_session.py tolerancing_scan_lens_D send_light_back_telescope 250mm_TL_achro_obj_at_infinity --list
uv run run_zemax_session.py tolerancing_scan_lens_D send_light_back_telescope 250mm_TL_achro_obj_at_infinity
```

- They run in the order named: the two that must work first, the untried one last.
- `tolerancing_builds` on the first two: stage A's step, which has run, on other files. A file that fails is named and the
  others go on.
- `zemax_tolerancer` on the third (`zemax_tolerancer.py`): Zemax's own Tolerancing tool, **driven by script for the first
  time**. Every cell of the tolerance editor and every setting is read back, and a name the API does not have stops the step
  with those it has. It works on a copy in a temporary folder, as Zemax writes beside the lens. If it fails, commit what it
  wrote (`..._failed.json` says why; `tolerance_editor.csv`, `settings.json`, `report.txt` how far it came) and do not run it
  again: the first two designs do not depend on it. If it is not done after 5 minutes, press Ctrl+C: the first two are kept.

Afterwards, on any machine, `uv run python -m evaluation_tools.from_raycrafter.compare_zemax` with the three names, then
`build_summary.py`: the rows are on the designs' pages. Each design's `zemax_analyses.md` has the predictions and the pass rule.

## A beam splitter cube that turns the light (raycrafter #592)

Run on 2026-12-26. Two designs: an ordinary run, then Zemax's layout pictures, which also record the outline Zemax
holds for each mirror. A few minutes together:

```
uv run run_zemax_session.py cube_turns_focusing_light cube_return_pass_tilted_mirror --list
uv run run_zemax_session.py cube_turns_focusing_light cube_return_pass_tilted_mirror
```

`--list` names three steps. No file run here before had a mirror with glass on both sides of it. If a design fails, commit
what was written; the other goes on without it.

Afterwards, on any machine, `uv run python -m evaluation_tools.from_raycrafter.cube_pass_check` says whether the cube and
the image stand where RayCrafter has them, and `uv run python -m evaluation_tools.from_raycrafter.compare_zemax` with the two
names compares the rest. Each design's `zemax_analyses.md` has the numbers expected and the pass rule.

## The Diesel2p mesoscope; a tissue phantom's emitter

`diesel2p` waits for a run with its Gaussian beam: see the last section.

Run on 2026-12-27, with no warning: `diesel2p` with an evenly lit beam (the file at rest, then its nine scan positions), `tissue_emitter_bare` and
`tissue_emitter_under_coverslip`. Each design's `zemax_analyses.md` has what was measured.

## Remote focusing (raycrafter #603)

Run on 2026-12-28, with no warning. Three designs, one for each position of a mirror: ordinary runs with Quick Focus and the step
`huygens_defocus`, which has run before; then Zemax's layout pictures of the first. A few minutes together:

```
uv run run_zemax_session.py remote_focusing remote_focusing_mirror_0p60mm remote_focusing_mirror_0p80mm --list
uv run run_zemax_session.py remote_focusing remote_focusing_mirror_0p60mm remote_focusing_mirror_0p80mm
```

`--list` names two steps. The aspheres are of D-ZK3M, in OpticStudio's LIGHTPATH catalogue, which no file run here before
needed. OpticStudio had it.

Afterwards, on any machine, `uv run python -m evaluation_tools.from_raycrafter.remote_focusing_check` says whether the focus and
the Strehl ratios are those predicted, and `uv run python -m evaluation_tools.from_raycrafter.compare_zemax` with the three
names compares the rest. `designs/from_raycrafter/remote_focusing/zemax_analyses.md` has the numbers expected and the pass rule.

## RayCrafter's instruments: Twinkle and remote focusing (raycrafter #606, #605)

Run on 2026-12-28; Zemax refused Twinkle, whose new export is in the next section. Seven designs, ordinary runs in every configuration (25 for Twinkle, 9 for each of the others), with the glass indices and the step
`huygens_defocus`, which have both run before; then Zemax's layout pictures of four. About 20 minutes together, going by the
Diesel2p's 11 seconds a configuration:

```
uv run run_zemax_session.py twinkle remote_focusing_rupprecht_2x remote_focusing_rupprecht_2x_moved_1p00mm remote_focusing_same_objective remote_focusing_same_objective_moved_0p05mm remote_focusing_matched_pair remote_focusing_matched_pair_moved_0p10mm --list
uv run run_zemax_session.py twinkle remote_focusing_rupprecht_2x remote_focusing_rupprecht_2x_moved_1p00mm remote_focusing_same_objective remote_focusing_same_objective_moved_0p05mm remote_focusing_matched_pair remote_focusing_matched_pair_moved_0p10mm
```

`--list` names five steps. Twinkle's objective has a glass, E-FKH1, whose formula ends at 0.7 um, and the light is at 0.92 um. If
Zemax refuses it there, Twinkle's run stops with a message that names it and analyses nothing: hand that over, it is a
result. The other six do not have that glass, and run all the same.

Afterwards, on any machine, `uv run python -m evaluation_tools.from_raycrafter.instrument_check` compares the run with the predictions,
and says whether a glass explains a difference; `uv run python -m evaluation_tools.from_raycrafter.compare_zemax` with the
seven names compares the rest.

## Twinkle again, the Diesel2p's Gaussian beam, two scan lenses back to back (raycrafter #606, #608)

Three designs. The PC needs one more of the vendor's files, `LSM54-850-Zemax-ZAR---Reverse-Black-Box.zar`, beside the Forward one in
`designs\blackbox\LSM54-850\vendor\`. In the `from_zemax` folder:

```
uv run run_zemax_session.py two_LSM54_850_back_to_back twinkle diesel2p --list
uv run run_zemax_session.py two_LSM54_850_back_to_back twinkle diesel2p
```

`--list` names two steps: the three runs in one command, and Twinkle's layout pictures. About 12 minutes, going by the 19 seconds a
configuration of the instruments' last run; Twinkle, with 25, is most of it. The only new
thing is the vendor's second file for one lens: Zemax must hold two black boxes, `LSM54-850.ZBB` and `LSM54-850 reversed.ZBB`. Each design's
`zemax_analyses.md` has the numbers expected and what counts as a pass.

## Polarised light (raycrafter #623)

Run on 2026-12-30, in 28 seconds. Six small designs with the step `polarisation` (the central ray's polarisation). In the `from_zemax` folder:

```
uv run run_zemax_session.py polarisation_half_wave_plate polarisation_quarter_wave_plate polarisation_quarter_wave_plate_532nm polarisation_polariser polarisation_tilted_plate polarisation_two_folds --list
uv run run_zemax_session.py polarisation_half_wave_plate polarisation_quarter_wave_plate polarisation_quarter_wave_plate_532nm polarisation_polariser polarisation_tilted_plate polarisation_two_folds
```

That run ended with "FAILED polarisation coated: Zemax's window". Nothing was missing: it was a printout nobody compares, and the
script no longer asks for it. Any failed step it names now is a real one: hand over `run.log`. Afterwards, on any machine,
`uv run python -m evaluation_tools.from_raycrafter.polarisation_check` says pass or fail.
