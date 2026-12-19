# Zemax analyses: the parabolic scan engine

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

RayCrafter's example "Parabolic scan engine (OAP relay)" (Help > Examples), saved as it opens: the
parabolic scan engine (PSE) of Holdsworth, Sharafutdinova, Sanderson and van Helden, "Off-axis
parabolic optical relays: almost perfect imaging", Proc. SPIE 8011, 80112D (2011),
doi:10.1117/12.903430, as RayCrafter's OAP scanner relay instrument (`layout` "at_foci",
`arrangement` "U"). A collimated 5 mm beam at 790 nm (f/20), source plane at z = 20 mm; scanner 1 at
z = 60 mm (7 mm, scans in x, across the OAPs' plane, turn 0); OAP 1 (90 degrees, RFL 100 mm, parent
focal length 50 mm, 50.8 mm across) at z = 160 mm, its parent focus on scanner 1's pivot, so it
`collimates`; OAP 2, the same, at z = 360 mm, turning the light back (the U), focusing onto scanner
2's pivot at z = 460 mm (7 mm, scans in y, turn 90). Both scanners -10 to +10 degrees (optical; the
mirrors turn 5) in 5 steps, pattern "grid": 25 scan positions. An aperture 20 mm across at
z = 475 mm (the back aperture, the paper's scan lens entrance), the image 1 mm behind it, 16 mm
behind scanner 2's pivot.

## What is tested ([raycrafter #367](https://github.com/raycrafter-optical-design/raycrafter/issues/367), [#375](https://github.com/raycrafter-optical-design/raycrafter/issues/375), [#376](https://github.com/raycrafter-optical-design/raycrafter/issues/376), [#387](https://github.com/raycrafter-optical-design/raycrafter/issues/387))

The PSE's claim: every chief ray leaves OAP 1 parallel to its parent axis (it comes from the parent
focus), and OAP 2 sends all such rays to its own focus, so each meets scanner 2's pivot, whatever the
scan position. The beam itself meets each OAP off its axis; in the U the two parents share one axis
and OAP 2 undoes OAP 1's coma, so the beam leaves nearly perfect (0.0074 waves), the same at every
scan position across the OAPs' plane. The file has Afocal Image Space ticked and 25 configurations
(`MNUM 25 13`, configuration 13 at rest), with `PRAM` rows for both scanners' breaks, as
`scanner_relay_4f_ideal`; `as_exported` runs it at rest, `as_exported_configurations` each
configuration, compared with RayCrafter's field at the same pair of angles
(`from_raycrafter/scan_configurations.py`).

The chief ray on scanner 2's face is not traced by `make_zemax_reference.py` (it traces the
configurations to the image). It leaves the pivot: so in every configuration the chief ray at the
image is 16 mm times its slope from the axis, and traced back along its direction from there it
passes through the pivot. Both are read from the chief ray at the image (position and slope) that
`configurations.csv` and `rays_at_image.csv` hold.

## Expected

RayCrafter (branch `pse-367`, commit 646a4f9, which writes the same export as 7f7b2d3 before the
branch was rebased), per configuration (scanner 1, scanner 2 in degrees, optical; the chief ray at
the image, x and y in mm, and its slopes; the miss from scanner 2's pivot, square to the ray):

| Config | Scanners | Chief x | Chief y | Slope x | Slope y |
|---|---|---|---|---|---|
| 1 | -10, -10 | +2.864754 | -2.821232 | +0.179047 | -0.176327 |
| 3 | -10, 0 | +2.821232 | 0 | +0.176327 | 0 |
| 5 | -10, +10 | +2.864754 | +2.821232 | +0.179047 | +0.176327 |
| 7 | -5, -5 | +1.405166 | -1.399819 | +0.087823 | -0.087489 |
| 13 | 0, 0 | 0 | 0 | 0 | 0 |
| 15 | 0, +10 | 0 | +2.821232 | 0 | +0.176327 |
| 21 | +10, -10 | -2.864754 | -2.821232 | -0.179047 | -0.176327 |
| 25 | +10, +10 | -2.864754 | +2.821232 | -0.179047 | +0.176327 |

(The signs are RayCrafter's axes; the comparison maps them as for `scanner_relay_4f_ideal`.) In all
25: chief ray at the image = 16 mm x its slope to 1e-12 mm, a miss from scanner 2's pivot under
1e-13 mm, RMS wavefront error 0.0074 waves (65 x 65 pupil grid) against a plane wave, the same in every
configuration to 1e-5 waves, and a divergence of 15.56 urad (a tenth of lambda / D = 158 urad).
The RMS row mostly checks the beam's divergence: about 94% of its variance is defocus, and with
the defocus taken away 0.0019 waves are left (the coma and astigmatism OAP 2 leaves undone).

**Pass:** no `as_exported:` warning and none that the file has other than 25 configurations; in
every configuration the chief ray at the image within 1e-4 mm of RayCrafter's and its slope within
1e-6, so that traced back it passes within 1e-3 mm of scanner 2's pivot; the rays one by one
likewise; and Zemax's RMS wavefront error (its Wavefront Map, Afocal Image Space) 0.0074 waves within
0.001 waves in every configuration. `scan_configurations.py` compares the chief ray, the divergence
and the rays one by one; the wavefront per configuration is in the run's analysis windows
(`configuration_<n>/field_0_deg/`) but no row compares it yet: that row is to be added with the
first run.

## Probe: which intersection with the first parabola (raycrafter #367)

The run of 2026-12-17 stopped all 331 rays on OAP 1 in every configuration. The file puts the
point where the light meets the mirror (P) at local y = +100 mm; Zemax's chief ray hit y = -100 mm,
the other intersection, behind it. At exactly 90 degrees the ray runs parallel to the mirror's
vertex plane, so both points have the same z. The probe traces the export as it is and four
exports whose parent axis is tilted by 1e-6 or 1e-3 degrees either way (`probes/`, written by
`evaluation_tools/from_raycrafter/oap_probe_exports.py`):

```
uv run make_zemax_reference.py --only probe parabolic_scan_engine
```

It writes `Zemax_reference_output/probe/probe.csv`: for each file and for surfaces 8 and 11 (the
two parabolas) the chief ray's position, and the rays stopped of 331.

**Pass**, for a file: chief y = +100 mm at surface 8 (within 0.01 mm) and no ray stopped. The
control (`parabolic_scan_engine.zmx`) is expected to repeat y = -100 mm and 331 stopped. A 1e-6
degree tilt moves rays by about 4e-6 mm, inside this design's limits; the 1e-3 degree ones only
show whether a tilt settles the choice. If none passes, the export needs another form.
