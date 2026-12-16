# Zemax analyses: Newtonian telescope, 200 mm F/5, at prime focus

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

RayCrafter's Newtonian instrument (`add_instrument("newtonian", primary_diameter_mm=200,
focal_ratio=5, offset="off")`), every other input at its default: 1.25 inch barrel, fully lit
field 12.7 mm, stock diagonal (minor axis 46.48 mm, 23.2 % obstruction), four spider vanes 1 mm
wide. Unfolded, the shadow of the diagonal and the vanes are at z = 100 mm, the paraboloid primary
(R 2000 mm, conic -1, 200 mm across, the stop) at z = 950 mm, the diagonal (45 degrees) 850 mm in
front of it and the focus 150 mm beyond (z = 1950 mm). Collimated 200 mm beams at 550 nm, 0, 0.25
and 0.5 degrees; image at prime focus. The diagonal's offset is off, as the ZMX export refuses an
offset diagonal. Built with RayCrafter's `Bench`.

## What is tested ([raycrafter #369](https://github.com/raycrafter-optical-design/raycrafter/issues/369), [#377](https://github.com/raycrafter-optical-design/raycrafter/issues/377))

A live instrument exported: the shadow as a flat surface with `OBSC 0 23.241`, the primary as a
`MIRROR` surface (the stop, Float By Stop Size), the diagonal between coordinate breaks with its
elliptical aperture. The spider vanes are **not** written to the file
([raycrafter #393](https://github.com/raycrafter-optical-design/raycrafter/issues/393), a known
problem; the export says so), so Zemax lets through the light they stop. Zemax's standard set is
run, with its Diffraction Encircled Energy (`encircled_energy`), 12 rings (469 rays).

## Expected

RayCrafter (pinned dev 86b74d3): EFL 1000 mm, F/5. RMS spot radius (about the centroid) 0.000,
8.812 and 18.044 um at 0, 0.25 and 0.5 deg; chief ray at 0, 4.36335 and 8.72687 mm. (#369's
comment gives 8.88 um at 0.25 deg; the pinned RayCrafter gives 8.812 with any number of rings.)
Light stopped: 6.40 % by area (5.40 % the diagonal's shadow, eps squared, and about 1 % the vanes,
#369); RayCrafter's vignetting analysis gives 6.17, 6.83 and 5.67 % at 0, 0.25 and 0.5 deg. Of the
469 rays of 12 rings RayCrafter stops 31, 35 and 22, the shadow's and the vanes'.

**Pass:** no `as_exported:` warning; EFL 1000 mm; the RMS spot radii within 1 % off the axis and
under 0.01 um on it; the rays that get through in both programs land within 1e-4 mm. **Expected to
differ:** the rays stopped, as Zemax has no vanes: it stops only the shadow's rays, and the rays
RayCrafter's vanes stop get through in Zemax (raycrafter #393). That row fails until the export
writes the vanes.
