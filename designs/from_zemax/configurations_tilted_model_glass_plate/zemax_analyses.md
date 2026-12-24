# Zemax analyses: a tilted plate of a model glass in three configurations

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run. This is a probe, not a lens: no page is built for it (no
`design.json`). Its pair, with the method, is `../configurations_two_lenses/`.

## The design

A Thorlabs AC254-100-A under collimated 10 mm beams at 0 and 1 degree, 550 nm, and a 2 mm plate of
a model glass 60 mm from the lens's front, turned about x in the converging light.
`configurations_tilted_model_glass_plate.zmx` is RayCrafter's Save ZMX (pin 7d02fc04): a
coordinate break turns the plate (surface 4), and the return break (surface 7) carries the axis
back. `evaluation_tools/from_zemax/configuration_designs.py` adds three configurations and makes
the return break's tilt pick up minus the plate's (`PPAR 3 4 -1`). The file is saved in
configuration 1. Zemax has not opened it before this run.

| Row | Configuration 1 | 2 | 3 |
|---|---|---|---|
| `PRAM 4`, parameter 3 (the plate's tilt about x) | 10 deg | 20 deg | 30 deg |
| `PRAM 7`, parameter 2 (the return break's decentre: 2 mm x tan of the tilt) | 0.352654 mm | 0.727940 mm | 1.154701 mm |
| `MIND 5` (the model glass's index) | 1.5168 | 1.6 | 1.7 |
| `MABB 5` (its Abbe number) | 64.17 | 40 | 30 |
| `THIC 7` (image distance: RayCrafter's best focus) | 62.283 mm | 62.290 mm | 62.231 mm |

## What is tested ([raycrafter #524](https://github.com/raycrafter-optical-design/raycrafter/issues/524))

As `configurations_two_lenses`, for the operands it lacks: `PRAM` with its parameter number, the
`PPAR` pickup that follows it, and `MIND` and `MABB` on a model glass. A file whose
configurations only turn breaks is a scan, which RayCrafter imports whole; this one changes the
glass too, so a single configuration can be chosen.

## What is read

As `configurations_two_lenses`: `Zemax_reference_output/own_fields_configurations/`.

## Run

On the Zemax PC, in `evaluation\evaluation_tools\from_zemax`:
`uv run make_zemax_reference.py configurations_two_lenses configurations_tilted_model_glass_plate` (both designs at once). Then, on any machine:
`uv run python -m evaluation_tools.from_zemax.configuration_import`.

## Expected (RayCrafter, pin 7d02fc04)

| Configuration | Chief ray height at the image (0 / 1 deg) | RMS spot radius (0 / 1 deg) |
|---|---|---|
| 1 | -0.120577 / 1.624777 mm | 0.5498 / 1.2829 um |
| 2 | -0.273648 / 1.471019 mm | 1.7493 / 1.7696 um |
| 3 | -0.468687 / 1.274840 mm | 3.9331 / 3.7933 um |

The chief rays' x is 0. The EFL, 100.03547 mm in every configuration, is that of the plate
straight in both programs: it is shown, not scored. Optiland 0.7.1's trace of each configuration
gives the same chief rays to 5e-6 mm.

**Pass:** as `configurations_two_lenses` (one command checks both designs), without the EFL. In
`rows_as_applied`, the return break's tilt must be minus the plate's in every configuration.

## Result (Zemax run of 2026-12-24)

**Pass.** `configuration_import` passes all three checks. PRAM with a PPAR follower, MIND, MABB and THIC are what Zemax applies in each configuration. The chief rays agree to 0.0000 µm and the RMS spots to about 1e-15 mm, and RayCrafter reads Zemax's saved copy as the original.
