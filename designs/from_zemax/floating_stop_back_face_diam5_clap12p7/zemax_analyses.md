# Zemax analyses: a floating stop inside the system whose clear aperture is wider than its semi-diameter

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-25 (10:33): see "Result of the run". This is a probe, not a lens: no page is built for it (no
`design.json`, like `../floating_stop_diam5_clap12p7/`, whose file it is with the stop moved).

## The design

`floating_stop_diam5_clap12p7.zmx` (RayCrafter's Save ZMX of a Thorlabs LB1676-A whose front is the
stop, its DIAM made 5 mm by hand) with the stop moved, by hand, to the lens's **back** face
(R = -102.4 mm, 3.58 mm of N-BK7 behind the front): there `DIAM 5.0 1` (fixed) under `CLAP 0.0 12.7`;
the front is now `DIAM 12.7` under `CLAP 12.7`. Object points 0 and 5 mm high 150 mm in front of
the lens, 550 nm, image 300 mm behind, "Float By Stop Size" (`FLOA`), real ray aiming
(`RAIM 0 2 ...`). RayCrafter's Save ZMX of its own import of this file writes the same surfaces
(the stop on surface 2, `DIAM 5.0` under `CLAP 12.7`), so the file is also what RayCrafter writes
for a back-face stop the fields fill to 5/12.7 of its rim (raycrafter #564).

## What is tested ([raycrafter #563](https://github.com/raycrafter-optical-design/raycrafter/issues/563))

Zemax fills a floating stop's semi-diameter, not its clear aperture, on a lens's front (the pair's
run of 2026-12-23, evaluation #244). Since #557 RayCrafter's import applies the same rule to a stop
inside the system: here it fills 5 of the 12.7 mm (fraction 0.394). Zemax has not been run on such a
stop. Does it fill the semi-diameter there too?

## What is read

`Zemax_reference_output/own_fields/`, nothing set or read by hand: `surfaces.csv`, **surface 2**
(the stop), `max_radius_mm` (how far the 469 rays of each field reach on it) and `vignetted` (rays
stopped by then, the front's included); `fields.csv`, `entrance_pupil_diameter_mm` (Zemax's EPDI:
the stop's paraxial image through the front, 1.012082 times its diameter, from Optiland's paraxial
EPD of this file and of it with DIAM 12.7); `rays_at_image.csv`, the ray at pupil (0, 1).

## Expected

| If Zemax fills | Rays reach on the stop | EPDI | Ray (0, 1) at the image, y (0 / 5 mm object) |
|---|---|---|---|
| DIAM (as RayCrafter's import) | 5.000 mm | 10.121 mm | -0.1811 / -10.0398 mm |
| CLAP (as Optiland) | 12.700 mm | 25.707 mm | -1.0663 / -10.8938 mm (the 5 mm field's ray is stopped on the front in RayCrafter's trace) |

DIAM row: RayCrafter's import of this file (pin 23c2d9b0 and dev 9bd968f8 give the same, to
1e-6 mm): 5.000 mm on the stop at both fields, -0.181066 / -10.039761 mm at the image, every ray
through; Optiland 0.7.1 gives the same rays for the file without the stop's `CLAP` line. CLAP row:
Optiland's trace of this file as it is (it aims at the 12.7 mm clear aperture), and RayCrafter's
import with the stop's DIAM made 12.7 mm.

**Pass** (the run decides): `uv run python -m evaluation_tools.from_zemax.floating_stop_fill`
prints `VERDICT: DIAM` for `floating_stop_back_face_diam5_clap12p7`: at each field the radius on
the stop and the EPDI within 0.01 mm of the DIAM row. The ray (0, 1) at the image within 1e-4 mm of
the DIAM row is a second check. **DIAM:** RayCrafter's import is right for an interior floating
stop; raycrafter #563 can be closed. **CLAP:** Zemax fills the clear aperture inside the system
but not on a front: the import must tell the two apart (a bug on #563), and Save ZMX of a
partly filled interior stop (`../../from_raycrafter/partly_filled_stop_lens_back_face/`) gives
Zemax another pupil. **none:** read the numbers; the rays stopped (`vignetted`) are only a side
check here, as under CLAP the 5 mm field also loses rays on the front's rim.

## Result of the run (2026-12-25, 10:33, OpticStudio 24.1.3)

No step failed and `run.json` has no warning. **DIAM: pass.** At both fields the 469 rays
reach 5.000000 mm on the stop, the EPDI is 10.120822 mm and none is stopped; the ray (0, 1) lands
at -0.181066 / -10.039761 mm, the DIAM row to 1e-6 mm. Zemax fills the semi-diameter of a floating
stop inside the system too, as RayCrafter's import does.
