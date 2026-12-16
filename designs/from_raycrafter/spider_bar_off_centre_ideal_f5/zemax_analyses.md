# Zemax analyses: Ideal F/5 lens behind an off-centre spider bar

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

An ideal lens (f = 100 mm, 25.4 mm across) at z = 100 mm under a 20 mm beam at 550 nm (F/5), from
a source plane at z = 0; at z = 95 mm an obstruction that is only a spider of two vanes 1 mm wide
at 0 degrees (a bar along x, no body), centred at x = 1 mm, y = 1 mm. Beams at 0 and 0.5 degrees;
image at the focus (z = 200 mm). Built with RayCrafter's `Bench` (`add_paraxial_lens`,
`insert_obstruction(95, diameter_mm=0, vane_count=2, vane_width_mm=1, centre_x_mm=1,
centre_y_mm=1)`).

## What is tested ([raycrafter #393](https://github.com/raycrafter-optical-design/raycrafter/issues/393), [#418](https://github.com/raycrafter-optical-design/raycrafter/issues/418))

A spider with no body, decentred: `SPID 1 2 0` with `OBDC 1 1` on a flat surface of its own. The
bar runs along x, so its decentre in x changes nothing within the pupil; the decentre in y
(1 mm, twice its half-width) moves it clear of the axis, so a Zemax that ignored `OBDC` for a
spider would block the rays at y = 0.4 and 0.6 mm instead of those at 1.4 and 1.6 mm.

Besides the standard set (12 rings, 469 rays), the step `spider` (not yet run in Zemax:
`zemax_spider.py`) traces the light through on the axis (a turned grid of rays 600 across, as in
`newtonian_200mm_f5_spider_0deg`) and 9 probes: 5 mm along each arm from the bar's centre,
0.4 mm (blocked) and 0.6 mm (passed) either side of its centreline, and one 5 mm along y from
the centre, where there is no vane (passed).

## Expected

RayCrafter (pinned dev be073ab): EFL 100 mm, F/5; chief ray at 0 and 0.87269 mm.

- Light through on the axis, `Bench.psf(0).fraction_through`: 0.940723. The closed form (a strip
  1 mm wide from y = 0.5 to 1.5 mm across a 20 mm disc) gives 0.936684, so RayCrafter is 0.43 %
  above it: its PSF grid (65 rays across the 20 mm pupil, a ray every 0.31 mm) resolves a 1 mm
  bar coarsely. This row is expected to be Partial (beyond 0.1 %, within 1 %), a finding about
  RayCrafter's number, not the export.
- Probes: the 4 at 0.4 mm from the centreline blocked, the 5 others passed.
- Rays at the 12-ring points: 443 and 444 of 469 through at 0 and 0.5 deg.
- At 0.5 deg RayCrafter's RMS spot radius is NaN: its shadow quadrature gives some rays negative
  weights, and the spot of an ideal lens is a point, so the weighted mean square comes out a
  little below zero. That is a RayCrafter bug, and the RMS spot at 0.5 deg will not match until it
  is fixed.

**Pass:** no `as_exported:` warning (no import error); EFL 100 mm; the probes all as RayCrafter's
(the bar decentred in y); the same rays stopped at every field. The light through within 0.1 % is
the check asked for, and is expected to fail by RayCrafter's grid.
