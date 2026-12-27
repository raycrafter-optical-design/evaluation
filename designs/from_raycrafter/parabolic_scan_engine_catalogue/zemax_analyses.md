# Zemax analyses: the parabolic scan engine built from catalogue parts

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

RayCrafter's example "Parabolic scan engine from catalogue parts" (Help > Examples), saved on
2026-12-21. The example has since got a scan lens in place of the aperture, and its second galvo sends
the light the other way; this design stays as Zemax ran it. It is the parabolic scan
engine of `parabolic_scan_engine` (Holdsworth et al., Proc. SPIE 8011, 80112D, 2011) built by hand,
as a user would, from two Thorlabs MPD249-P01 off-axis parabolas (90 degrees, RFL 101.6 mm, 50.8 mm
across) between a Thorlabs QS7X-AG and a QS7Y-AG galvo, 1, 2, 2 and 1 RFL apart, in a U. The
galvos turn about an axis 0.5 mm behind the face; each face is on its parabola's parent focus.
The light of `parabolic_scan_engine`: a 5 mm beam at 790 nm, each galvo -10 to +10 degrees
(optical) in 5 steps, the grid of 25 scan positions (`MNUM 25 13`), a 20 mm back aperture.

## What is tested ([raycrafter #483](https://github.com/raycrafter-optical-design/raycrafter/issues/483), [#495](https://github.com/raycrafter-optical-design/raycrafter/issues/495), [#367](https://github.com/raycrafter-optical-design/raycrafter/issues/367))

That a PSE built from catalogue parts does what the instrument's does: every chief ray meets the
second galvo's face (within 3 um: the pivot's depth moves the face by d(1 - cos phi)), and the beam
leaves every configuration nearly perfect. The first OAP collimates (light from its focus) behind a mirror:
it is written with its own axes turned half a turn about x (the same mirror), as Zemax otherwise
meets it behind the ray and stops every ray (`parabolic_scan_engine`, raycrafter #367). The galvos' polygon plates are written as the
rectangles that hold them; the 5 mm beam is cut by neither.

## Expected

RayCrafter (pin in `zmx_export.json`), 10 hexapolar rings (331 rays, none stopped). The chief ray
at the image (mm), per configuration (scanner 1, scanner 2 in degrees, optical):

| Config | Scanners | Chief x | Chief y |
|---|---|---|---|
| 1 | -10, -10 | +2.866800 | -2.823715 |
| 3 | -10, 0 | +2.823715 | 0 |
| 5 | -10, +10 | +2.866716 | +2.818272 |
| 7 | -5, -5 | +1.405755 | -1.400464 |
| 13 | 0, 0 | 0 | 0 |
| 15 | 0, +10 | 0 | +2.818272 |
| 21 | +10, -10 | -2.861356 | -2.823715 |
| 25 | +10, +10 | -2.861272 | +2.818272 |

RMS spot radius 1.770 to 1.798 um. (The signs are RayCrafter's axes, mapped as for
`scanner_relay_4f_ideal`.)

**Pass:** no `as_exported:` warning and none that the file has other than 25 configurations; no ray
stopped; in every configuration the chief ray within 1e-4 mm of RayCrafter's and the rays one by
one likewise (`scan_configurations.py`).
