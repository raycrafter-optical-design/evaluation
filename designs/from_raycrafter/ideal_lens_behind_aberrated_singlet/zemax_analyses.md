# Zemax analyses: Ideal lens at F/0.6 behind an aberrated singlet

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run. **Design added** for the probe asked for in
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

## What counts as a pass

These are the rows RayCrafter's per-ray phase is compared on (the same rays, at Zemax's pupil points;
RayCrafter's phase is minus Zemax's `opd`):

- **Mode 1 (what the export writes), tangential fan (px = 0):** rms difference at most 1e-4 waves
  (it is 1e-5 on SMOD4.5). A failure here is not the path question, but something else.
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
