# Zemax analyses: Ideal lens at F/0.6 behind an aberrated singlet

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-03 and **again on 2026-12-04** (Zemax run 5) with `rays_at_paraxial_surface` (A7 below), which
wrote `rays_at_paraxial_surface_3.csv` for both systems: 4921 rays at each of the three fields, no error
codes, `opd_at_surface` present. It is data for
[raycrafter #233](https://github.com/raycrafter-optical-design/raycrafter/issues/233); nothing is scored from it here.
**Design added** for the probe asked for in
[raycrafter #217](https://github.com/raycrafter-optical-design/raycrafter/issues/217).

## The design

A Thorlabs LB1811-B bi-convex singlet (f = 35 mm, N-BK7) takes a 20 mm collimated beam at 555 nm,
fields 0, 5 and 10 degrees. 3.21 mm behind it is an ideal (Paraxial) lens of f = 12.5 mm and 25 mm
clear diameter (F/0.63 for a 20 mm beam; the whole system is F/0.52). The singlet's spherical
aberration is large (about 18 waves rms on the axis), so the light arriving at the ideal lens is
strongly aberrated.

## What is tested ([raycrafter #217](https://github.com/raycrafter-optical-design/raycrafter/issues/217))

RayCrafter bends rays at an ideal lens as Zemax does (to 1e-15), but the phase it adds is a
line integral that depends on the path once the arriving light is aberrated (the change in the
direction cosines is not curl-free). Rays at SMOD4.5's ideal objective show a sagittal difference
of up to 0.02 waves rms from Zemax's OPD, and Zemax's PARM 2 = 1 ("integrates the actual
phase introduced by the surface") takes a path we could not reproduce. This design makes the
effect large and isolates it, with nothing else in the system but a spherical singlet.

## What is run

Two systems, each with every analysis of a normal `as_exported` run:

- `as_exported`: the `.zmx` as exported. RayCrafter writes `PARM 2 1` (OPD mode 1) on the
  paraxial surface.
- `as_exported_paraxial_opd_mode_0`: the same, with the Paraxial surface set to OPD mode 0 through
  the ZOS-API by `make_zemax_reference.py` (a person sets nothing by hand), saved as `system.zmx`
  (`PARM 2 0`) with `paraxial_opd_mode.json`. RayCrafter cannot export mode 0.

| # | Zemax result | Files (in each system's folder) |
|---|---|---|
| A1 | Per-ray OPD of 4921 rays (40 rings) at the image, with each ray's position | `rays_at_image.csv` (`opd`) |
| A2 | Per-ray OPD of a sagittal-only fan (px from -1 to 1, py = 0, 101 rays) at each field | `rays_at_image_sagittal_fan.csv` |
| A3 | OPD fans (tangential and sagittal) | `field_*/opd_fan*` |
| A4 | Wavefront map, 128 x 128 | `field_*/wavefront_map*` |
| A5 | RMS wavefront against field | `rms_wavefront_vs_field*`, `field_scan.csv` |
| A6 | Spot, ray fan, Zernikes, FFT MTF, Huygens PSF, field curvature, Seidel | as usual |
| A7 | The rays at the Paraxial surface itself, the same 4921 pupil points as A1: the point on the surface and on the surface before it, the direction cosines arriving and leaving, and Zemax's optical path (`OPTH`) up to the surface before it and to it (the phase it adds is their difference less the geometric gap), and the OPD of the batch ray trace there (kept to show whether Zemax gives one at a surface; a separate step, so a refusal leaves it empty and the rest written) | `rays_at_paraxial_surface_<n>.csv` |

## What A7 is for ([raycrafter #233](https://github.com/raycrafter-optical-design/raycrafter/issues/233))

RayCrafter's per-ray phase now agrees with Zemax's mode 1 to 7e-5 waves on the axis, but 0.029
and 0.243 waves rms (5 and 10 deg) off axis, an `x^2 y` term in the pupil that grows as the field
cubed. It is not the fit (degrees 10 and 14 agree to 0.0004), so it is the path along which the
lens's phase is integrated, and none of about ten simple paths reproduces Zemax's. With the
intercepts, directions and path at the Paraxial surface itself RayCrafter can compare the phase
Zemax adds, ray by ray, before and after the integration to the image.

**Pass:** the file exists for each field and system with finite `path_before_mm` and
`path_after_mm` at every ray that gets through (`opd_at_surface` may be zero or empty: Zemax may
give OPD only at the image, and that is a result). Nothing is scored; the phase Zemax adds
(`path_after_mm - path_before_mm` less the gap's geometric length) is then compared with
RayCrafter's integral, and with the candidate paths, in a follow-up.

## What counts as a pass

These are the rows RayCrafter's per-ray phase is compared on (the same rays, at Zemax's pupil points;
RayCrafter's phase is minus Zemax's `opd`):

- **Mode 1 (what the export writes), tangential fan (px = 0):** rms difference at most 1e-3 waves
  (lambda/1000; it is 1e-5 on SMOD4.5 and up to 3e-4 here, where RayCrafter's polynomial fit of the
  slopes of 18 waves of aberration is limited to degree 16, raycrafter #233). A failure here is not
  the path question, but something else.
- **Mode 1, sagittal fan and all rays:** rms difference at most 0.005 waves at every field. A
  pass means RayCrafter's integral is Zemax's path, and the SMOD4.5 rows can be closed. The
  differences seen so far are 0.02 waves (SMOD4.5, 10 deg).
- **Mode 0:** reported, not a pass or fail. Mode 0 is the parabasal-ray sphere; where mode 1 and
  mode 0 give the same OPD the path does not matter and the 0.02 is something else; where they
  differ, the size of the difference is the path ambiguity, and shows which mode RayCrafter is nearer.
- **Wavefront map and RMS wavefront against field:** within 0.01 waves of RayCrafter's (the
  existing tolerance), for mode 1.
- If no path reproduces Zemax's sagittal OPD, the SMOD4.5 rows get a tolerance reason in
  evaluation (Zemax-internal path ambiguity), as raycrafter #217 proposed.

## Sampling

At 10 degrees the wavefront is tens of waves across the pupil, so the pupil has 256 x 256 points
for the FFT and Huygens and the wavefront map is 128 x 128. The Strehl ratio is far below the
diffraction limit and not the point of this design.

## Left out

Chromatic analyses (one wavelength) and coatings (none).

## Geometric MTF ([raycrafter #551](https://github.com/raycrafter-optical-design/raycrafter/issues/551); evaluation #225, WP8)

At 0, 5 and 10 degrees the aberrations are too large for a diffraction MTF, so RayCrafter (since raycrafter
#551) gives its geometric MTF there: from where the rays land, times the diffraction limit. It is
compared only with Zemax's Geometric MTF, asked for here (`sampling.geometric_mtf`: a 128 x 128
pupil of rays, "Multiply by diffraction limit" on, to the design's `mtf_max_per_mm`).

**Pass:** RayCrafter's geometric MTF within 0.03 of Zemax's at every one of its frequencies up to
Zemax's last, both azimuths, at those fields.

### Zemax's settings for the re-run ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256))

Zemax's first Geometric MTF (Rob's run eb40f33ac, 2026-12-23: 128 x 128 rays, to the design's
`mtf_max_per_mm`, 200 cycles/mm, which Zemax sampled every 2 cycles/mm, 100 frequencies) differed
from RayCrafter's by more than 0.03 (0.083 to 0.098 at every field, as scored), the worst at Zemax's
first or second frequency. The geometric MTF of a spot many waves wide falls to near 0 far below the
diffraction cutoff, so Zemax had few samples where the curve falls. RayCrafter's curve does not move
with its own ray grid (#256), so Zemax is asked again, with finer settings, before the row is scored
(`sampling.geometric_mtf`):

- `max_per_mm` 44 cycles/mm: about 8 / (RMS spot radius) at the worst field, 10 degrees, where
  Zemax's own RMS spot radius (centroid) is 180.6 µm (8 / 0.1806 mm = 44.3 cycles/mm). By then the
  curve has fallen to near 0. RayCrafter's own geometric MTF goes to at most 8 / (its RMS spot
  radius) too.
- `sample_size` `S_1024x1024`: 1024 x 1024 rays across the pupil, 64 times as many as before.
- `multiply_by_diffraction_limit` on, as before and as RayCrafter's is.

No ZOS-API setting for the frequency step is known here (the script sets none): Zemax chooses it. In
every Geometric MTF it has made here (12 designs), the step is the smallest 1, 2 or 5 times a power
of ten that is at least a hundredth of the maximum frequency. So 44 cycles/mm should give a step of
0.5 cycles/mm and 88 frequencies (before: 2 and 100). It did.

**Expected:** if Zemax's coarse sampling caused the Fails, its new curve comes within 0.03 of
RayCrafter's at every field, as the pass rule above asks. If it is still more than 0.03 away, the
cause is not the sampling, and #256 stays open. The settings changed, so `--pending` runs the whole
design again; nothing else was changed, so the other analyses should repeat. The result is below.

## Result: Zemax's re-run of 2026-12-23 (b4adadd7b), RayCrafter dev 54b0ced7

**The pass holds at every field.** At Zemax's frequencies (every 0.5 cycles/mm to 44), RayCrafter's geometric MTF is within 0.0029, 0.0046 and 0.0194 of Zemax's at 0, 5 and 10 degrees (10 degrees, tangential, 0.5 cycles/mm: 0.927 against 0.908). The row "Geometric MTF, every field" is Partial against the MTF's 0.005 match limit. Scored at Zemax's own frequencies (its `geometric_mtf.txt`), as far as RayCrafter's curve goes, as the pass rule says; before, the row used Zemax's plot series between them. Zemax's first run (eb40f33ac: every 2 cycles/mm to 200, 128 x 128 rays) was 0.082, 0.068 and 0.044 away at its own frequencies (scored 0.0982), so that Fail was Zemax's coarse sampling ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)). **Worked out at Zemax's frequencies** ([evaluation #253](https://github.com/raycrafter-optical-design/evaluation/issues/253)): RayCrafter's transfer at each of them, no longer read by straight lines between its own points, is within 0.0064, 0.0047 and 0.0196 of Zemax's. It agrees with the transfer of Zemax's own rays (`rays_at_image.csv`) to 0.0013 at every frequency, so what is left is Zemax's ([evaluation #256](https://github.com/raycrafter-optical-design/evaluation/issues/256)).
