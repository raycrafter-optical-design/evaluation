# Designs made in RayCrafter

Each folder here is evidence that RayCrafter exports a design as a Zemax file that gives, in Zemax,
the numbers RayCrafter gives. Zemax (OpticStudio 24.1.3) was first run on eight of them on 2026-12-01.

`stopped_down_beam_focus` and `stopped_down_beam_relay` (first run in Zemax on 2026-12-02) are regression
tests of edge cases RayCrafter once got wrong (raycrafter #129, #193). An aperture leaves a small
part of the beam, so they are compared by `from_raycrafter/cut_beam.py`, which also runs
RayCrafter's autofocus or Collimate again.

Added 2026-12-02, each testing the RayCrafter issues its `design.json` names:
`clipped_negative_lens` (#4, #5; no solve run, `cut_beam.py`), `finite_object_distortion*` (#69),
`fold_*` (#159) and `asphere_*` (#160, #170). A page's "What is tested" section links the issues,
and `findings` and `lede` in `design.json` say what fails and what is known about why.

`cut_cone_object_point` is the same kind of test for the MTF of an object point whose cone a lens rim
cuts (raycrafter #142, #174): a Thorlabs AC254-100-A passes NA 0.0317 of an object-space NA of 0.04,
so the MTF must end at the cutoff of that light (about 343 cycles/mm), not of the whole cone (about
434). It is an ordinary object-point design (compared like `simple_paraxial_microscope`, no hook in
`cut_beam.py`) and was first run in Zemax on 2026-12-02: its cutoff is 347 cycles/mm, which both of RayCrafter's MTFs reproduce since raycrafter #174.

`objective_at_infinity_ideal` and `objective_at_infinity_AC254-050-A` (added 2026-12-03, raycrafter
#166) are finite objects imaged at infinity: RayCrafter measures their distortion on the leaving
angles and ticks Afocal Image Space.

`4f_scan_system` (added 2026-12-03, raycrafter #124) is RayCrafter's own example, saved from
Help > Examples: a collimated output whose distortion RayCrafter measures on the leaving angles.
Zemax's run of an earlier export, by hand, is kept in `zemax_evidence/raycrafter_124_4f_scan/`.

`evaluation_plane_stop_behind` (added 2026-12-05, raycrafter #245) is the evaluation plane with the stop
behind it: an AC254-200-A, a 3 mm iris at z = 300 mm and an AC254-080-A, the plane at the focus
(z = 250.32 mm) in front of the iris. `4f_scan_system` has a plane too, with the stop in front.
Both are run in Zemax with a dummy surface at the plane (`evaluation_plane` in `zemax_analyses.json`).

`immersion_*` (added 2026-12-03, raycrafter #202, #183) put media and windows into the export: an
ideal lens and an achromat into water, an object in water, a custom medium and a diamond window.
`apodization_*` (raycrafter #140) are Gaussian beams written as Zemax's pupil apodization, with a
uniform beam for contrast. For these, `zemax_analyses.md` gives RayCrafter's expected numbers.

`ideal_lens_behind_aberrated_singlet` (added 2026-12-03, raycrafter #217) is a probe: an ideal
f = 12.5 mm lens at F/0.6 behind a spherically aberrated singlet, to see what path Zemax's
Paraxial surface adds (OPD mode 1, and mode 0 set by `make_zemax_reference.py`).

`fold_periscope_clipping_mirror` (added 2026-12-04, raycrafter #198) is `fold_periscope` with the
second mirror replaced by the elliptical mirror of `fold_clipping_mirror`, at the same distance from
the first lens. It clips the same 2 degree beam (RayCrafter's Strehl 0.2383, 0.4748 of the light
through) with an even number of mirrors, so that Zemax's Huygens PSF has the sign of its own map;
the run (2026-12-04) shows that RayCrafter's Huygens sum is right for a cut beam: Zemax's Huygens
Strehl is 0.240 against RayCrafter's 0.238, where its map and FFT PSF give 0.21.

`cousa_with_achromat_scan_engine` and `cousa_with_paraxial_scan_engine` (added 2026-12-06, Rob's
benches) are scan engines in front of Pacific Optica's Cousa black box: the box is RayCrafter's
packaged surrogate in RayCrafter's numbers, and the vendor's own file in Zemax's. They are here
and not in `designs/blackbox/` because the `.raycrafter` bench is the design and the thing
exported, as for the others; `designs/blackbox/` is for the surrogate of one vendor box against the
vendor's file (the Cousa design alone). RayCrafter cannot write a black box to a `.zmx`, so the
exported file has a placeholder for it (`from_raycrafter/black_box_export.py`), which
`make_zemax_reference.py` replaces by the vendor's surfaces before Zemax loads the file
(`from_zemax/black_box_splice.py`; the vendor's files stay in `designs/blackbox/Cousa/vendor/`,
never committed).

`scan_system_SL50_TL200_Cousa` (added 2026-12-24, the operator's bench) is a pair of ScannerMAX Saturn 5B-5mm
galvos in front of three vendors' black boxes: Thorlabs' SL50-2P2 scan lens, its TL200-2P2 tube lens turned
round, and Pacific Optica's Cousa, at 920 nm, 11 scan positions (a Zemax configuration each). Like the Cousa
benches above it is listed under the black boxes ("Benches with a vendor's black box") but is a design made in
RayCrafter. The export has a placeholder for each box; for the box turned round Zemax is given the vendor's
Forward file of the same lens. Not run in Zemax yet (`zemax_analyses.md` says what is expected).

`objective_olympus_xlumplfln20xw`, `objective_nikon_cfi75_lwd16xw` and `objective_olympus_lumplfln40xw`
(added 2026-12-08, raycrafter #318, 2p_tissue_phantom #3) are the patent water-immersion objectives of
RayCrafter's Other catalogue, each with its object in the patent's water and its image at infinity
(Afocal Image Space), with footprints at the front face and the rear lens face.
`objective_olympus_uplsapo10x` (added 2026-12-13, 2p_tissue_phantom #2) is the **dry** one: the 10x/0.4 of
US 7,158,310 with its 0.17 mm cover glass as a window, object in air, 520 nm, for the Zemax run of 14 Dec. The
Pacific Optica Cousa (`designs/blackbox/Cousa`, `cousa_with_paraxial_scan_engine`) is the other dry
reference, a black box, already run.

`light_guide_*` (added 2026-12-13, raycrafter #330, group "Light guide throughput") are fibre ends onto a
4 mm round detector through aspheric condensers: 5 mm and 3 mm cores of NA 0.59 through two ACL5040U (one
turned round, the other not), the same 5 mm core with both curved side first (a stress case: much of the light
is lost at the first lens), and a 250 mm path through three lenses. Zemax's analyses mean nothing for a light
guide and its export holds neither the detector nor the guide's light, so Zemax traces a committed ray set
(`light_guide_rays.npz`, made from the definition of the source) and the share that lands on the detector is
counted (`from_raycrafter/light_guide_throughput.py`). `python -m
evaluation_tools.from_raycrafter.light_guide_designs` rebuilds their projects, ray sets and settings.
First run in Zemax on 2026-12-13: all four match (throughputs within 0.03 percentage points, and not one of
the 262,144 rays of any set ends differently in Zemax and RayCrafter).

`curved_mirror_parabola_f5` and `curved_mirror_sphere_f5` (added 2026-12-15, raycrafter #373, #380, group
"Curved mirrors") are one concave mirror at F/5 (R = 2000 mm, 200 mm across, conic -1 or 0) that is also the
stop, under collimated 200 mm beams at 0, 0.25 and 0.5 degrees, image at the paraxial focus. RayCrafter traces
the mirror unfolded, as a straight path; Zemax reflects at a `MIRROR` surface with no coordinate breaks, so its
image space points against the light, as after the one mirror of a `fold_*` design.

`galvo_mid_path_4f` and `xy_galvos_close_coupled` (added 2026-12-16, raycrafter #375, #387, group
"Scanning mirrors part way along the path") are a galvo behind a 4f relay, and an x-y pair of galvos 12 mm
apart, each in front of an AC254-050-A scan lens. The export writes each scan position as a Zemax
configuration (5 and 9); Zemax runs the file as saved (at rest), compared with the bench with its scanners
stopped, and every configuration, compared with RayCrafter's field at the same scan angles
(`from_raycrafter/scan_configurations.py`). `obstruction_ideal_f5` and `obstruction_decentred_after_fold`
(added 2026-12-16, raycrafter #374, group "Obstructions") are an ideal F/5 lens with a centred obstruction
(eps 0.3, Zemax's `OBSC`; its MTF and encircled energy are an annulus's) and an off-centre obstruction behind
a fold mirror (`OBDC`), which checks the axes Zemax takes the decentre in.

`plate_tilt_45deg_about_y` and `plate_tilt_30deg_about_x` (added 2026-12-22, raycrafter #425, group "Tilted plates in
converging light") are the check of tilted flat plates: a Thorlabs AC254-100-A focusing an 11 mm beam (f/9.1) with a 2 mm
N-BK7 window turned 45 degrees about y, or 30 degrees about x, in the converging light, the image plane just in front of
the best focus. RayCrafter turns the plate about its centre and leaves what is behind it on the axis; the export writes
coordinate breaks that turn the plate and carry Zemax's axis back, so Zemax must give RayCrafter's chief ray (the plate's
shift: 0.670 mm in x, 0.396 mm in y), spot widths and Zernike astigmatism. Compared by
`from_raycrafter/plate_tilt_comparison.py` (`"compare_plate_tilt"` in `design.json`); not yet run in Zemax.
`python -m evaluation_tools.from_raycrafter.plate_tilt_designs` rebuilds their projects.

`seidel_singlet_then_ideal`, `seidel_ideal_stop_then_singlet` and `seidel_ideal_into_water` (added 2026-12-22, raycrafter
#232 part 3, group "Seidel coefficients with ideal lenses") check RayCrafter's Seidel coefficients of designs with an ideal
lens against Zemax's Seidel Coefficients window: a Thorlabs LA1509-A (f = 100) as the stop with an f = 150 ideal lens 60 mm
behind it; an f = -200 ideal lens as the stop with the LA1509-A 40 mm behind it (the stop shift through a Paraxial
surface); and an f = 100 ideal lens into water in F, d and C light (CL = -1.12e-3 mm). RayCrafter's own terms for an ideal lens
(S1 to S5 all 0, colour from the media either side) are on branch `seidel-ideal-232` of raycrafter, not yet on dev: until
the pin has them the rows say RayCrafter declines. Each term within 1 % or 1e-6 mm; the Paraxial surface's row (Zemax
may print zeros and an "unsupported type" warning) is reported, not scored, and the sums are compared with and without it.
Compared by `from_raycrafter/seidel_ideal_comparison.py` (`"compare_seidel_ideal"`); not yet run in Zemax.
`python -m evaluation_tools.from_raycrafter.seidel_ideal_designs` rebuilds their projects.

Added 2026-12-16 (night batch), each built with the pinned RayCrafter's `Bench`:
`newtonian_200mm_f5` (raycrafter #369, #377; group "Curved mirrors") is the Newtonian instrument, 200 mm
F/5 at prime focus, its diagonal's offset off, its four spider vanes (at 45 degrees) written as a turned spider since raycrafter #418 (before, they were
left out and its rays-stopped row failed; the old export and Zemax output are in the git history, commit ce244c057). `scanner_relay_4f_ideal` (raycrafter #366) is the scanner relay
instrument (f1 = 50, f2 = 100 mm, 25 scan positions) with a scan and tube lens: the light leaves collimated,
so each configuration is compared on the back aperture and by its divergence. `cylinder_pcx` and
`cylinder_crossed_pair` (raycrafter #365, group "Cylindrical lenses") are a plano-convex cylinder and a
crossed pair, exported as `TOROIDAL` surfaces; what RayCrafter does not yet give for cylinders (MTF,
wavefront, field curvature, distortion) is "not compared". `oap_built_90deg` (raycrafter #376, #406) is an
off-axis parabola built in RayCrafter, the part of Thorlabs' MPD129-G01 (`designs/from_zemax/`), whose
beams pivot at the mirror rather than at Zemax's pupil in the parent's vertex plane.

`oap_collimating_90deg` (added 2026-12-16, raycrafter #407, evaluation #202) is a collimating off-axis parabola
(point source on the parent's focus): its export tilts a coordinate break about two axes (x -90, y -90),
which no other design here does, assuming Zemax turns x, then the new y, then the new z. It is the file
Optiland 0.6.3 reads in the other order (NaN at the image). The light must leave collimated along +x. The
order itself is settled by a probe, `designs/from_zemax/coordbrk_tilt_order`.

`oap_stop_pivot_MPD129` and `oap_stop_filled_collimating` (added 2026-12-16, raycrafter #406, group "Curved
mirrors") have the stop on an off-axis parabola. The first is Thorlabs' MPD129-G01 file imported, its beams
pivoting in Zemax's pupil in the parent's vertex plane, written with the stop on the mirror surface: Zemax must
give the Thorlabs file's 1 degree spot (144.804 um). The second is a collimating OAP whose stop the fields fill: a
flat stop at P, 14.8167 mm in radius, holding the rim seen from the focus, which the mirror's aperture trims.
`python -m evaluation_tools.from_raycrafter.oap_stop_designs` rebuilds their projects.

`immersion_collimated_from_water` (added 2026-12-21, raycrafter #489, group "Immersion") has collimated beams that
start in water, 40 mm in front of an ACT508-200-A, at 0, 2 and 4 degrees in the water. It tests whether Zemax's field
angles, for an object at infinity in a medium, are angles in that medium, as RayCrafter's are: Zemax must give
RayCrafter's chief rays (24.554922 mm at 2 degrees), not those of the angles taken in air (18.391190 mm). The run of
2026-12-21 does.
`python -m evaluation_tools.from_raycrafter.source_medium_designs` rebuilds its project.

`cube_source_on_entry_face_in_water` and `cube_source_on_entry_face_in_water_filled_stop` (added 2026-12-23,
raycrafter #552, group "Immersion") have a DFM1/M cage cube with the source plane on its entry face, 5 mm beams at 0
and 2 degrees that start in water, and an AC254-100-A behind the cube; the second has an 8 mm stop behind the lens,
filled by the fields. `aperture_in_front_of_source_tilted_beams` (group "Stops and clipping") has a 3 mm aperture 8 mm
in front of the source plane cutting 4 mm beams at 0, 4 and 8 degrees. Each is also scored on RayCrafter's import of
its export (`"compare_zmx_round_trip"` in `design.json`; `from_raycrafter/zmx_round_trip.py`), the operation #552
fixed: Zemax must give the bench's chief rays (4.616149 and 4.553122 mm at 2 degrees; 6.857907 and 13.705229 mm at 4
and 8 degrees) and stop the same rays as the import. Run in Zemax on 2026-12-24: passed.
`python -m evaluation_tools.from_raycrafter.source_plane_designs` rebuilds their projects.

`virtual_stop_US08964096-2` (added 2026-12-21, raycrafter #433, group "Stops and clipping") is the patent
lens of `designs/from_zemax/US08964096-2` imported, its beams pivoting in its paraxial entrance pupil, 29.59 mm
inside the lens, and written with a virtual stop there: a flat surface 1 at the pivot, then -29.59 mm back to the
first lens. Zemax must give the patent file's own chief rays (21.271456 mm at 23 degrees) and spots. In the run of
2026-12-21 it pivots the beams at the stop; what is left against the patent file comes from the image distance the
import keeps (raycrafter #491).
`python -m evaluation_tools.from_raycrafter.virtual_stop_designs` rebuilds its project.

Added 2026-12-16 (pin be073ab): `curved_mirror_sphere_f5_stop_at_centre` (raycrafter #381, group "Curved
mirrors") is `curved_mirror_sphere_f5` with the stop at the mirror's centre of curvature, where coma,
astigmatism and distortion vanish (S2 = S3 = S5 = 0). It, the sphere and the parabola have
`"compare_seidel"` in `design.json`: `Bench.seidel` against the `seidel.txt` every run writes, surface by
surface, within 1e-6 mm (`from_raycrafter/seidel_comparison.py`). `newtonian_200mm_f5_spider_0deg` and
`spider_bar_off_centre_ideal_f5` (raycrafter #393, #418, group "Obstructions") have spiders RayCrafter writes
as Zemax's `SPID`: the Newtonian's four 1 mm vanes turned to 0 degrees (at 45, as in `newtonian_200mm_f5`,
they are left out), and a bare bar of two vanes, decentred by 1 mm in x and y, in front of an ideal F/5 lens.
Zemax's `spider` step (not yet run) counts the on-axis light through over a fine pupil grid and traces single
rays either side of a vane's edge. Both spiders are in front of every mirror: how a spider's arms are turned
behind a fold is not yet checked.


`refractor_*` (added 2026-12-18, raycrafter #420, group "Refractor objectives RayCrafter designs") are
objectives RayCrafter designs live from a type, an aperture and a focal ratio: the 4 inch achromat at f/10
(the default), the ED doublet and the triplet apochromats at 4 inch f/7 (their defaults), a 12 inch f/4
achromat (poor, about 0.5 waves RMS, built anyway) and a 4 inch f/4 triplet (the steepest curves). Each
is at d, F and C, 0 and 0.5 degrees, image at the d line's best focus. Zemax's `chromatic` step gives each
line's focus; for the f/10 achromat and the f/7 triplet its `optimise` step says how much Zemax's
optimiser improves RayCrafter's design. `python -m evaluation_tools.from_raycrafter.refractor_designs`
rebuilds their projects and settings, with RayCrafter's expected numbers in `zemax_analyses.md`.

`sct_*` (added 2026-12-18, raycrafter #421, group "Schmidt-Cassegrains RayCrafter designs") are
Schmidt-Cassegrains RayCrafter designs live from the aperture, the primary and system focal ratios and the
back focus: the 8 inch f/10 (the default: an f/2 spherical primary, a convex spherical secondary and an
even-asphere corrector), the same with a flat corrector plate (the spheres' spherical aberration), with a
flat secondary at normal incidence on the same primary (the focus 223 mm inside the tube) and on an f/3.8
primary, and a 14 inch f/10. Each is at d, F and C, 0 and 0.25 degrees, image at the d line's best focus;
the secondary's shadow is an `OBSC` surface. `chromatic` gives each line's focus; for the default,
`optimise` varies the corrector's radius and asphere terms and the secondary's radius (not the primary,
whose focal ratio is an input). `python -m evaluation_tools.from_raycrafter.sct_designs` rebuilds them.

`hubble_original` and `hubble_corrected` (added 2026-12-19, raycrafter #422, group "The Hubble Space Telescope") are
RayCrafter's Hubble instrument (the Allen report's prescription: a 2400 mm primary, a 281 mm secondary, an 792 mm
baffle, f/24, EFL 57611.9 mm) with the primary as flown (conic -1.013236, 0.44 waves RMS of spherical aberration at
550 nm, Strehl 0.1055) and with its intended conic (Strehl 0.9997). A collimated beam as wide as the primary at 0 and
0.05 degrees, 550 nm, image at the wavefront's best focus (1521.5 and 1500.1 mm behind the primary); the standard set
with the Diffraction Encircled Energy, and no `chromatic` or `optimise` steps. Both are run in Zemax.
`python -m evaluation_tools.from_raycrafter.hubble_designs` rebuilds them.

`parabolic_scan_engine` (added 2026-12-16, raycrafter #367, group "scanners") was saved from a RayCrafter example
(now the instrument "Parabolic scan engine", with catalogue OAPs of RFL 101.6 mm): the parabolic scan engine of Holdsworth et al., Proc. SPIE 8011, 80112D (2011), the OAP scanner relay with
the scanners at the OAPs' parent foci, in a U (two 90 degree OAPs of RFL 100 mm, a 5 mm beam at 790 nm, 25 scan
positions of +/-10 degrees optical). Every chief ray must meet scanner 2's pivot, and the beam leave every
configuration with 0.0074 waves RMS. Zemax stopped every ray in the runs of 2026-12-17 and 2026-12-21: behind a mirror it
met the collimating OAP 1 behind the ray (raycrafter #367, probes in the design's folder). Since raycrafter bcb57e9c the
export writes that OAP with its own axes turned half a turn about x, which a probe traced right,
and so did Zemax's next run, later on 2026-12-21: every row matches but the angular magnification (Partial).

`gvs002_clipping` and `parabolic_scan_engine_catalogue` (added 2026-12-21, raycrafter #451, #483, group
"scanners") are built from catalogue scanners (`python -m evaluation_tools.from_raycrafter.scanner_catalogue_designs` writes the first).
The first is a Thorlabs GVS002 pair under its rated 5 mm beam, scanning +/-20 degrees, whose polygon plates cut
over a third of the beam at the scan's corners; Save ZMX writes each plate as the rectangle that holds it, and
for this beam RayCrafter cuts the same rays with the rectangles as with the polygons (the script checks it), so
Zemax checks the clipping. The second is RayCrafter's example "Parabolic scan engine from catalogue parts",
as it was before a scan lens took the place of its aperture: the PSE built by hand from two MPD249-P01 OAPs
between a QS7X-AG and a QS7Y-AG galvo. Both are run in Zemax: every row matches but the second's angular
magnification (Partial).

Added 2026-12-16 (raycrafter #416, #418; exported with the RayCrafter branch `zmx-gaps-416-418`,
the pin is now the dev commit that merges them):
`newtonian_200mm_f5_spider_45deg` and `spider_3vanes_10deg_after_fold_ideal_f5` (group "Obstructions")
have vanes off Zemax's arm directions, which RayCrafter now writes as `SPID` between two coordinate
breaks that turn it about z and back: the Newtonian's own 45 degrees, and three vanes at 10 degrees on
a decentred disc behind a fold mirror (no flip of x or y, nor a turn of the wrong sign, maps those
vanes onto themselves, so the probes check the arms' sense behind a mirror). Their probes are read at
the body's surface, at the spider's place in unturned axes. `cylinder_pcx_rectangular_90deg` (group
"Cylindrical lenses") is the plano-convex cylinder cut to 30 x 12 mm and turned by 90 degrees, under a
20 mm beam the rectangle cuts in x (`SQAP 6 15`, which RayCrafter now reads back as the rectangle).
`newtonian_200mm_f5`'s export changed with the pin (dev 6469e91): its 45-degree vanes are no longer left
out, and Zemax has run it since.

`cylinder_catalogue_expander_y` and `cylinder_catalogue_expander_x` (added 2026-12-20, raycrafter #365,
group "Cylindrical lenses") are the first designs of catalogue cylinders: Thorlabs' LK1662L1-A (f = -50 mm,
rectangular) and ACY254-100-A (a cylindrical achromat) as a 2x beam expander in one section, afocal at the
d line, then an AC254-100-A; d, F and C; 0 and 0.5 degrees in y. At turn 0 the fields cross the cylinders'
power section, at 90 degrees they lie along their axes. Their `sections` step compares each section's focal
lengths at every wavelength (`step_checks.py`). `python -m evaluation_tools.from_raycrafter.cylinder_designs`
rebuilds them, with a RayCrafter that has catalogue cylinders on `PYTHONPATH` until the pin reaches it.

`mtf_far_from_focus_f10` and `mtf_far_from_focus_f50` (added 2026-12-23, raycrafter #558, group "Diffraction MTF far
from focus") are an ideal f = 100 mm lens, the stop, under a collimated 10 or 2 mm beam at 587.6 nm, the image
plane 7 mm beyond the focus. RayCrafter scaled the MTF's frequency axis by the rays' angles (h/f) before #558; the reference
sphere centred on the image plane, 107 mm from the lens, gives h/R, 1.07 times smaller. Zemax's Huygens MTF
decides; each `zemax_analyses.md` has both curves. Run in Zemax on 2026-12-23: at f/50 Zemax's Huygens MTF
follows h/R (cutoff 31.7 cycles/mm, not 34.0), at f/10 neither curve; its FFT MTF follows h/f at both.
With a finer grid (2026-12-24) RayCrafter is 0.0026 from it at f/50, and at f/10 it comes near h/R (0.017).
`python -m evaluation_tools.from_raycrafter.defocus_mtf_designs` rebuilds their projects.

`rectangular_aperture_and_block` (added 2026-12-23, raycrafter #23, group "Stops and clipping") is a 20 x 12 mm
rectangular aperture and a 14 x 25 mm N-BK7 block in a collimated 30 mm beam, then an ideal f = 100 mm lens. The
aperture cuts the beam in y and the block cuts it in x (`SQAP`), so Zemax checks both rectangles and which way round
each is. `python -m evaluation_tools.from_raycrafter.rectangular_opening_designs` rebuilds its project.
Run in Zemax on 2026-12-24: passed.

`partly_filled_stop_lens_back_face`, `partly_filled_stop_aperture_in_front`, `partly_filled_stop_aperture_behind` and
`partly_filled_stop_oap_disc` (added 2026-12-25, raycrafter #564, group "Stops and clipping") are stops the fields fill to
0.6 of their radius: an AC254-100-A's back face, a 10 mm aperture in front of and behind the lens (beams at 0 and 2
degrees), and `oap_stop_filled_collimating`'s disc. Save ZMX writes the filled part as the floating stop's semi-diameter
under the rim's clear aperture; Zemax must give the bench's pupil (`from_zemax/floating_stop_fill.py` decides).
Run in Zemax on 2026-12-25: passed. `python -m evaluation_tools.from_raycrafter.partly_filled_stop_designs` rebuilds their projects.

`seidel_converging_beam_LA1509-A` and `seidel_beam_through_focus_LA1509-A` (added 2026-12-25, raycrafter #539, group
"Seidel coefficients of converging and diverging beams") are an 8 mm beam converging at 2 dioptres 100 mm in front of an
LA1509-A, and at 5 dioptres 400 mm in front of it (a focus on the way), at d, F and C, 0 and 1 degree. RayCrafter's
Seidel sums take the beam as it reaches the lens since #539: `"compare_seidel_ideal"` scores S1 to
S5, CL and CT against Zemax's.
`python -m evaluation_tools.from_raycrafter.vergent_beam_seidel_designs` rebuilds their projects.

`send_light_back_telescope` and `send_light_back_tilted` (added 2026-12-25, raycrafter #588, group "Folds") send the light
back through the same lenses: a 2:1 telescope (AC254-100-A, AC254-050-A turned round), a fold mirror, a flat return mirror,
all of them again, then an AC254-150-A. In the second the return mirror is tilted by 2 degrees towards 30 degrees, between
two coordinate breaks of which the second has the order flag 1; the axis must be back exactly
(`from_raycrafter/return_pass_check.py` decides) and the fold mirror cuts 16 % of the axial beam on the way back.
Run in Zemax on 2026-12-25. `python -m evaluation_tools.from_raycrafter.return_pass_designs` rebuilds their projects.

`cube_turns_focusing_light` and `cube_return_pass_tilted_mirror` (added 2026-12-26, raycrafter #592, group "Folds") have a
beam splitter cube that turns the light, written as a mirror inside the cube's glass. In the first a 10 mm cube turns the
focusing light of an AC254-100-A; in the second the light goes straight through a 12.7 mm cube and a lens to a tilted mirror,
and the cube turns it out of its side on the way back. The cube must be one cube in space, and the image where RayCrafter has it
(`from_raycrafter/cube_pass_check.py` decides).
Run in Zemax on 2026-12-26. `python -m evaluation_tools.from_raycrafter.beam_splitter_cube_designs` rebuilds their projects.

`polarisation_*` (added 2026-12-30, raycrafter #623, group "Polarised light") are a lens and, behind it, a wave plate, a
polariser, a tilted plate or two folds. The central ray's polarisation is compared by `from_raycrafter/polarisation_check.py`.
Run in Zemax on 2026-12-30. `python -m evaluation_tools.from_raycrafter.polarisation_designs` rebuilds their projects.

```
<name>/
  <name>.raycrafter        the design, as saved by RayCrafter
  <name>.zmx               what RayCrafter exported; never edited or saved over
  zmx_export.json          fingerprints of those two files and the versions that made the export
  design.json              name, summary, wavelengths
  zemax_analyses.md        which Zemax analyses to run, and why
  raycrafter_analysis/     RayCrafter against Zemax: zemax_comparison.json, figs/, README.md
  HTML_summary/index.html  generated page
  zemax_analyses.json      the same as settings, and what Zemax should read in the file
  Zemax_reference_output/  what Zemax gives for that exported .zmx; ground truth, never edited
  superseded/              an older export with its Zemax output, until the new one is run and compared
```

## Keeping the .zmx and the .raycrafter together

The `.zmx` is only ever written by a script, from the `.raycrafter` beside it:

```
uv run python -m evaluation_tools.from_raycrafter.export_zmx            # write what is not current
uv run python -m evaluation_tools.from_raycrafter.export_zmx --check    # only check
```

| What could go wrong | What notices |
|---|---|
| The design is changed and not exported again | fingerprint in `zmx_export.json` |
| The `.zmx` is edited, or saved over by Zemax | fingerprint in `zmx_export.json` |
| A newer RayCrafter would write a different `.zmx` | `--check` and pytest export again and compare |
| Zemax output belongs to another export | `run.json` holds the record of the export it was made from |

The fingerprints are checked by pytest, by a pre-commit hook, and by `make_zemax_reference.py`, which
analyses nothing if they do not fit. When an export changes after Zemax was run on it, the old
export and its Zemax output go together to `superseded/`. They stay there until the new export has been
run in Zemax and compared (`compare_zemax.py` then removes them, if git has them).

## How a design gets a verdict

1. `export_zmx.py` exports it with the RayCrafter pinned in `pyproject.toml`.
2. A person runs `make_zemax_reference.py` on it (`evaluation_tools/from_zemax/RUN_ZEMAX.md`).
3. `uv run python -m evaluation_tools.from_raycrafter.compare_zemax` compares RayCrafter's numbers
   with Zemax's (`raycrafter_analysis/`), and `build_summary.py` writes the page, with verdicts
   from the tolerances in `pages/tolerances.py` (rows in `pages/raycrafter_rows.py` and `raycrafter_image_rows.py`).

## Adding a design

Make a folder, put in the `.raycrafter`, run `export_zmx`, write `zemax_analyses.md`,
`zemax_analyses.json` and `design.json` (copy a similar design's), and run `uv run pytest`.

`cylinder_anamorphic_focus` (added 2026-12-16, raycrafter #400) is a pair of crossed cylinders of
different focal lengths (100 and 51.363 mm) that focus together: an anamorphic image, f/12.5 in y
and f/6.4 in x, whose wavefront (0.18 waves RMS, Strehl ratio 0.46) Zemax's grids sample well,
unlike `cylinder_pcx` and `cylinder_crossed_pair`. It tests RayCrafter's wavefront, PSF and MTF of
cylinders, with the pupil laid out on the reference sphere.

`scanner_overfilled_gaussian` (added 2026-12-21, raycrafter #375, group "Scanning mirrors part way along the path")
is a 4 mm (1/e^2) Gaussian beam on a round 4 mm scanner (RayCrafter's "Fill" 100 %: the face cuts the beam at 13.5 % of
its peak), scanning -5, 0 and +5 degrees in front of a 4f relay of ideal f = 50 mm lenses. The export writes the pupil
1.5 times the beam (`ENPD 6`, `GFAC 2.25 1`) and the mirror as an elliptical aperture, so Zemax must stop the same 204
of the 331 rays RayCrafter's face does (127 through) in every configuration, and does.
`python -m evaluation_tools.from_raycrafter.scanner_fill_designs` rebuilds its project.

`plate_tilt_in_water`, `two_folds_in_water` and `conic_image_paraboloid_r4` (added 2026-12-23) test three things
RayCrafter's ZMX export learnt: a tilted plate with water in front and air behind (raycrafter #525, group "Tilted plates
in converging light"), fold mirrors that stand in water (#201, "Folds"), and a conic and aspheric image surface (#195,
"Curved image surfaces"). Run in Zemax on 2026-12-23: the exports are right; `plate_tilt_in_water` showed raycrafter #542. `python -m evaluation_tools.from_raycrafter.liquid_and_curved_image_designs`
rebuilds their projects.

`tolerancing_scan_lens_D` (added 2026-12-25, raycrafter #257, group "Singlets and achromats at infinity") is scan
lens D of raycrafter #252, five Thorlabs lenses with the scanner 18 mm in front, on which RayCrafter's tolerance analysis
was first tried. With `250mm_TL_achro_obj_at_infinity` it carries the `tolerancing` step: the export with one build
error each in `tolerancing/`, traced by Zemax through focus at RayCrafter's 13 field points, against `evaluate_errors`.
It is run in Zemax. `python -m evaluation_tools.from_raycrafter.tolerancing_designs --write` rebuilds it.

`diesel2p` (added 2026-12-27, group "Scanning mirrors part way along the path") is RayCrafter's instrument of one scan path
of the Diesel2p two-photon mesoscope, from the lenses published by Yu et al. 2021, Nature Communications 12, 6639,
doi 10.1038/s41467-021-26736-4 (CC BY 4.0): two galvos with a relay between them, scan lens, polarising cube, tube lens,
objective and coverslip, 0.5 mm of sea water, 3 x 3 scan points (a Zemax configuration each). Run in Zemax on
2026-12-27 with an evenly lit beam: every ray of all nine agreed; the MTF at rest was Partial (raycrafter #601). Since 2026-12-29 the
instrument has a Gaussian beam, and Zemax was run on that the same day: every counted row matches, the MTF too. Its
`zemax_analyses.md` has the predictions and both runs.
`python -m evaluation_tools.from_raycrafter.diesel2p_designs` rebuilds its project.

`tissue_emitter_bare` and `tissue_emitter_under_coverslip` (added 2026-12-27, group "Immersion: media and coverslips") are the unscattered light of
the emitter in RayCrafter's tissue phantom, 0.3 mm deep in tissue of index 1.36, imaged at 2x and NA 0.1. The file has the
object inside the tissue, in a model glass, with a telecentric object space; the first also has a surface at the tissue's
top, in air. Run in Zemax on 2026-12-27: Zemax reads both, but fills a telecentric cone evenly in the tangent of the angle,
RayCrafter in the sine, so four rows of each are a different definition. `python -m evaluation_tools.from_raycrafter.tissue_emitter_designs` rebuilds their projects.

`remote_focusing`, `remote_focusing_mirror_0p60mm` and `remote_focusing_mirror_0p80mm` (added 2026-12-28, raycrafter #603, group
"Folds") are what was RayCrafter's example "Remote focusing" (removed since) with its mirror at three positions: a beam goes through a cube and an asphere to the mirror and
comes back, and a 1:1 relay takes it to a second asphere, whose focus moves twice as far as the mirror. Run in Zemax on 2026-12-28:
every prediction held (they and the result are in the first one's `zemax_analyses.md`). A plain trace of the exported files
gives the same (`from_raycrafter/remote_focusing_check.py`). `python -m
evaluation_tools.from_raycrafter.remote_focusing_designs` rebuilds their projects and settings.

`twinkle` (group "Scanning mirrors part way along the path") and `remote_focusing_rupprecht_2x`, `remote_focusing_same_objective`,
`remote_focusing_matched_pair` with their `_moved_<distance>` (group "Folds") were added 2026-12-28 (raycrafter #606, #605). They are
RayCrafter's instruments as a user gets them: Twinkle, the open-source two-photon microscope of Schottdorf et al. 2025, PLoS ONE
20(2), e0318924, doi 10.1371/journal.pone.0318924 (CC BY 4.0), at its defaults, and three remote focusing microscopes, each with its mirror
at rest and moved. The first of those has the focal lengths of Rupprecht et al. 2016, doi 10.1364/BOE.7.001656. Run in
Zemax on 2026-12-28: on the six remote focusing designs every prediction held; **Zemax refused `twinkle`**, as RayCrafter exported
the glass E-FKH1 by name and uses it outside the range of its formula. It is a model glass in the export of 2026-12-29, which Zemax opens: every prediction held. The predictions are in each one's `predictions.json`, and
in the `zemax_analyses.md` of each design with the mirror at rest, and of `twinkle`, with what they mean and the result; a plain trace of the exported files gives the same
(`from_raycrafter/instrument_check.py`). `python -m evaluation_tools.from_raycrafter.instrument_designs` rebuilds their projects and settings.

`two_LSM54_850_back_to_back` (added 2026-12-29, raycrafter #608, group "Scanning mirrors part way along the path") is two Thorlabs LSM54-850
scan lenses, the second turned round, as a 1:1 relay between two scan mirrors. RayCrafter's relay search compares its designs with this
pair. Zemax gets the vendor's two files, Forward and Reverse. Run in Zemax on 2026-12-29: every prediction held (they and the result are in its
`zemax_analyses.md`), also of the Strehl ratio with one focus for all angles, worked out from Zemax's rays (`from_raycrafter/scan_lens_pair_check.py`).
`python -m evaluation_tools.from_raycrafter.scan_lens_pair_designs` rebuilds its project.
