# Zemax analyses: a floating stop whose clear aperture is wider than its semi-diameter

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-23 (see "Result" at the end). This is a probe, not a lens: no page is built for it (no
`design.json`, like `coordbrk_tilt_order`). Its pair is `../floating_stop_diam12p7_clap5/`.

## The design

`floating_stop_diam5_clap12p7.zmx` was written by RayCrafter's Save ZMX (dev b33f3158) for a
Thorlabs LB1676-A whose front is the stop, filled by object points 0 and 5 mm high 150 mm in front
of it at 550 nm, image 300 mm behind the lens: "Float By Stop Size" (`FLOA`), real ray aiming
(`RAIM 0 2 ...`), the stop on a curved surface (R = 102.4 mm). Then, by hand, the stop's fixed
semi-diameter was made 5 mm (`DIAM 5.0 1`) and its clear aperture left at 12.7 mm (`CLAP 0.0
12.7`), the case of raycrafter #557 (the test file of RayCrafter's `test_zmx_import_object.py`).
Save ZMX never writes such a file.

## What is tested ([raycrafter #557](https://github.com/raycrafter-optical-design/raycrafter/issues/557))

Which size Zemax's floating stop fills when its clear aperture differs from its semi-diameter.
Optiland 0.7.1 aims its real rays at the clear aperture (its paraxial EPD is still 2 x DIAM = 10
mm); RayCrafter's import leaves such a stop unfilled since #550 and traces the file as Optiland
does, 0.005 mm from it at the image.

## What is read

`Zemax_reference_output/own_fields/`, nothing set or read by hand: `surfaces.csv`, surface 1
(the stop), `max_radius_mm` (how far the 469 rays of each field reach on it, the stopped ones
too) and `vignetted`; `fields.csv`, `entrance_pupil_diameter_mm` (Zemax's EPDI; the stop is in
front of the lens, so it is its own entrance pupil). `rays_at_image.csv` gives the image position
of the ray at pupil (0, 1) as a second check.

## Expected

| If Zemax fills | Rays reach on the stop | EPDI | Rays stopped | Ray (0, 1) at the image, y (0 / 5 mm object) |
|---|---|---|---|---|
| DIAM (its manual's "stop surface semi-diameter") | 5.000 mm | 10.0 mm | 0 | -0.1820 / -10.0368 mm |
| CLAP (as Optiland and RayCrafter) | 12.700 mm | 25.4 mm | 0 (or the outer ring, 72, on the rim) | -1.0712 / -10.8903 mm |

The image positions are Optiland 0.7.1's trace of this file (CLAP) and of the same file without
its `CLAP` line (DIAM; RayCrafter's import fills that stop and gives the same rays to 3e-8 mm).
RayCrafter's import of this file (dev b33f3158): 12.700 / 12.673 mm on the stop, -1.0712 /
-10.8852 mm at the image.

**Pass** (the run decides): `uv run python -m evaluation_tools.from_zemax.floating_stop_fill`
prints `VERDICT: DIAM` or `VERDICT: CLAP` for both designs: at each field the radius on the
stop and the EPDI within 0.01 mm of that row. **DIAM:** Optiland and RayCrafter differ from Zemax on
such a file: an `Upstream` draft for Optiland (evaluation repo), and RayCrafter's import should fill
the semi-diameter. **CLAP:** nothing to fix; RayCrafter's import may fill such a stop. The two
designs must give the same answer; if not, or if neither, read the numbers.

## Result: Zemax's run of 2026-12-23 (OpticStudio 24.1.3; no failed step, no warning)

**DIAM**, for both designs: `floating_stop_fill` prints `VERDICT: DIAM`. Zemax fills the stop
surface's semi-diameter: here 5.000 mm on the stop at both fields, an EPD of 10.000 mm and no ray
stopped; on the pair, 12.700 mm, 25.400 mm and 408 of 469 rays stopped by the 5 mm clear aperture,
as predicted. Optiland and RayCrafter, which fill the clear aperture, differ from Zemax on such a
file: [evaluation #244](https://github.com/raycrafter-optical-design/evaluation/issues/244) (an `Upstream` draft for Optiland, still to write; RayCrafter's import, raycrafter #557).

**Since:** RayCrafter's import fills a floating stop to its semi-diameter (raycrafter #557, closed 2026-12-23; in the
evaluation pin 23c2d9b0). On this file its on-axis ray (0, 1) lands at -0.18200 mm at the image, Zemax's DIAM row, and
on the pair the 5 mm clear aperture stops the rim ray as Zemax's does. Optiland's side is problem 52, drafted in
[evaluation #259](https://github.com/raycrafter-optical-design/evaluation/issues/259).
