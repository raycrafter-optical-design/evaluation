# Zemax analyses: Scanner relay with a scan and tube lens

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

RayCrafter's scanner relay instrument (`add_instrument("scanner_relay", ...)`): a collimated
2 mm beam at 532 nm from z = 0, scanner 1 at z = 100 mm (scans in x, turn 0), ideal lenses
f1 = 50 mm (z = 150) and f2 = 100 mm (z = 300), scanner 2 at z = 400 mm (scans in y, turn 90).
Both mirrors are 10 mm across and scan -8 to +8 degrees (optical) in 5 steps; pattern "grid", so
all 25 pairs of angles are scan positions. Behind it an ideal scan lens f = 40 mm 40 mm after
scanner 2 (z = 440), an ideal tube lens f = 160 mm 240 mm after scanner 2 (z = 640), and the image,
the back aperture, 160 mm behind the tube lens (z = 800). The source plane was moved in front of
scanner 1 (the instrument leaves it on the first lens). Built with RayCrafter's `Bench`.

## What is tested ([raycrafter #366](https://github.com/raycrafter-optical-design/raycrafter/issues/366), [#387](https://github.com/raycrafter-optical-design/raycrafter/issues/387))

The relay images scanner 1 onto scanner 2, and the scan and tube lens image scanner 2 onto the back
aperture (magnification -4), so in no scan position may the chief ray walk on the back aperture.
The light leaves collimated: the file has Afocal Image Space ticked, 25 configurations (`MNUM 25
13`, configuration 13 at rest) with `PRAM` rows for both scanners' breaks. `as_exported` runs the
file at rest, `as_exported_configurations` each configuration, compared with RayCrafter's field at
the same pair of angles (`from_raycrafter/scan_configurations.py`: the chief ray at the image, the
divergence of the leaving light, and the rays one by one, carried on from Zemax's exit pupil to the
image).

## Expected

RayCrafter: chief ray at the back aperture (0, 0) mm to 1e-14 in all 25 configurations. The
slope after lens 2 at 8 degrees of scanner 1 is (f1/f2) tan 8 deg = 0.0702704 (#366); at the back
aperture the scan and tube lens divide it by 4: the chief ray's slope is 0.0175676 for scanner 1 at
8 deg and 0.0351352 for scanner 2 at 8 deg. The beam there is 16 mm across (RMS radius 5.657 mm at
rest), and its divergence under 1e-10 urad.

The chief ray on scanner 2's face (0 in every configuration) is not compared directly: RayCrafter's
`Bench.footprint_diagram` refuses a fold mirror's face, and `make_zemax_reference.py` traces the
configurations only to the image. As the back aperture is scanner 2's image through ideal lenses, a
chief ray at 0 there is one at 0 on scanner 2.

**Pass:** no `as_exported:` warning and none that the file has other than 25 configurations; in
every configuration the chief ray within 1e-4 mm of RayCrafter's (0, 0), and the rays one by one
likewise (positions and slopes).
