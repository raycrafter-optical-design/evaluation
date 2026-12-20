# Zemax analyses: does Zemax clip a mirror at a fixed DIAM? (a probe)

Settings: `zemax_analyses.json`; run with `make_zemax_reference.py` (`RUN_ZEMAX.md`). A
probe: hand-written `.zmx` (never saved by Zemax), no `design.json`, no page. The control is
`../mirror_fixed_diam_clap_control/`: the same file with one `CLAP` line.

## The file and the question ([raycrafter #272](https://github.com/raycrafter-optical-design/raycrafter/issues/272))

A 21 mm collimated beam (ENPD 21, 0 and 1 deg, 550 nm) passes a flat stop (surface 1), 10 mm later
meets a concave spherical mirror (surface 2: R 200 mm, `DIAM 5.0 1 0 0 1`, i.e. semi-diameter 5 mm
fixed, **no `CLAP`, `FLAP` or `SQAP`**), image 100 mm in front of the mirror. Does Zemax block the
rays beyond 5 mm radius at the mirror? The control has `CLAP 0.0 5.0 0.0` too, so it must clip.

## What is read (no new step)

`Zemax_reference_output/own_fields/`: `surfaces.csv` surface 2 and 3, per field: `rays` (of 469),
`vignetted`; `rays_at_image.csv`: rays with `vignetteCode` != 0 (and `ErrorCode`); `fields.csv`:
`rms_spot_centroid_mm`; `field_*/spot.txt`; `prescription.txt` (does it list an aperture for
surface 2?).

## Expected

The 12 rings are 0.875 mm apart, so rings 1 to 5 lie inside 5 mm and 6 to 12 outside, with no ray on
the edge: 91 rays through, 378 stopped, at both fields (1 deg shifts the beam only 0.17 mm).

| | stops 378 of 469 | RMS spot, 0 / 1 deg |
|---|---|---|
| control (CLAP) | must (else the check is broken) | 0.782 / 1.669 um (RayCrafter) |
| **no aperture line** if Zemax clips | yes, same as control | the same as the control |
| **no aperture line** if Zemax does not | 0 | about 7.27 / 9.03 um (RayCrafter with a 12 mm CLAP) |

## What each means for RayCrafter (`zmx_import.floating_aperture`, `zmx_import_apertures`)

Today RayCrafter's import gives a lens face with DIAM x 1 and no aperture a clipping aperture, but
not a mirror. For this file it reads the mirror as having "no aperture in the file, so Zemax blocks
nothing", but its mirror outline is round and 10 mm across (the DIAM), and it clips: **91 of 469
through, RMS 0.782 / 1.669 um, the same as the control**.

- **Zemax clips (378 stopped, spot as the control): pass for the outline, fail for the note.**
  Give a mirror at a fixed DIAM a clipping aperture like a lens face (drop the "blocks nothing"
  note), and re-check the SMOD4.5 reading (DIAM x 1 on surfaces 1, 2, 20, 21 with no aperture line).
- **Zemax does not clip (0 stopped, spot about 7.3 / 9.0 um): fail.** A mirror at a fixed DIAM, with no
  aperture line, must be unlimited: RayCrafter's outline must not clip it, and the note then
  holds. Optiland #1017 (clips mirrors at a fixed DIAM) would be a mismatch to report.

## Result (Zemax run of 2026-12-20)

**Zemax clips.** Both files stop the same 378 of 469 rays at the mirror, and their spots are equal
(`spot.txt`: 0.670 / 1.395 um at 0 / 1 deg). The prescription lists the no-aperture mirror as
"Floating Aperture, Maximum Radius 5". RayCrafter now gives such a mirror that aperture
(raycrafter 22e4a0e, #272 closed).
