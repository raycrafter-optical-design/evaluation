# Zemax analyses: Newtonian telescope, 200 mm F/5, spider vanes at 0 degrees

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

`newtonian_200mm_f5` detached from RayCrafter's instrument (`detach_instrument`), with its four
1 mm spider vanes turned from 45 to 0 degrees (`set_obstruction(0, vane_angle_deg=0)`), so that
they lie along +x, +y, -x and -y: a paraboloid primary (R 2000 mm, conic -1, 200 mm across, the
stop), the diagonal's shadow (46.482 mm across) and the vanes at z = 100 mm, in front of every
mirror. Collimated 200 mm beams at 550 nm, 0, 0.25 and 0.5 degrees; image at prime focus.

## What is tested ([raycrafter #393](https://github.com/raycrafter-optical-design/raycrafter/issues/393), [#418](https://github.com/raycrafter-optical-design/raycrafter/issues/418))

The vanes exported as Zemax's spider: a surface of its own (`SPID 1 4 0`: width 1 mm, 4 arms,
the first along +x) just behind the shadow's `OBSC 0 23.241`. RayCrafter writes `SPID` only where
the first vane is at a multiple of 360/n degrees from +x (Zemax's spider turns only with
coordinate breaks); the instrument's own vanes are at 45 degrees and are left out
(`newtonian_200mm_f5`). The spider is in front of the fold, so it says nothing of how a spider's
arms are turned behind a fold: that is not yet checked.

Besides the standard set (12 rings, 469 rays), the step `spider` (written for this batch, not yet
run in Zemax: `zemax_spider.py`) traces:

- **the light through on the axis:** a square grid of rays over the entrance pupil, 600 across
  (282,762 rays, turned by 0.5 rad so that no row lies along a vane); the share reaching the
  image. On this design such a grid counts the open area to within 2e-5 of the closed form.
- **probes:** single rays aimed at points 60 mm from the centre along each arm, 0.4 mm (inside
  the 0.5 mm half-width: blocked) and 0.6 mm (outside: passed) either side of its centreline, and
  4 between the arms (passed); traced to the spider's surface and to the image.

## Expected

RayCrafter (pinned dev be073ab): EFL 1000 mm, F/5; chief ray at 0, 4.36335 and 8.72687 mm.

- Light through on the axis, `Bench.psf(0).fraction_through`: 0.935252. The closed form (a disc
  of radius 23.241 mm and four 1 mm strips out of 200 mm) gives 0.936212; RayCrafter's PSF grid
  is 0.10 % below it, so this row sits at the edge of its tolerance.
- Probes: the 8 at +-0.4 mm blocked, the 8 at +-0.6 mm and the 4 between the arms passed.
- Rays at the 12-ring points: 420, 434 and 436 of 469 through at 0, 0.25 and 0.5 deg; RMS spot
  radius of those 0.000, 8.948 and 18.214 um.

**Pass:** no `as_exported:` warning (no import error); EFL 1000 mm; "Spider: share of the light
through, on the axis" within 0.1 % (Match); "Spider: single rays either side of a vane's edge"
with no probe differing; the same rays stopped as RayCrafter at every field.
