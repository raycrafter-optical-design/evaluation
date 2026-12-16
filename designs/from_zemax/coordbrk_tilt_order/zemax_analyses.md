# Zemax analyses: the order of a coordinate break's three tilts

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run. This is a probe, not a lens: no page is built for it
(like `designs/blackbox/Cousa_wide_field`, it has no `design.json`).

## The design

`coordbrk_tilt_order.zmx` is **written by hand** (by an agent, as Zemax-format text; it was never
saved by Zemax), so it is not a file "made in Zemax" or "made in RayCrafter". It is in
`designs/from_zemax/` because Zemax reads it as authored, as for every file there. A collimated
on-axis beam (10 mm, 550 nm) goes through the stop (surface 1) and a coordinate break (surface 2)
tilted **30 degrees about x, 40 about y and 50 about z, order 0** (`PARM 6 0`), whose thickness
puts the **dummy surface** (surface 3, flat) 100 mm along the break's own z axis; the image plane
(surface 4) is 100 mm further on in the same axes.

## What is tested ([evaluation #202](https://github.com/raycrafter-optical-design/evaluation/issues/202), [raycrafter #407](https://github.com/raycrafter-optical-design/raycrafter/issues/407))

The order in which Zemax turns the three tilts. Optiland 0.6.3's reader turns them Rz.Ry.Rx
(confirmed: its dummy surface sits at the `zyx` vertex below). Zemax's documentation for order 0
says about x, then the new y, then the new z (Rx.Ry.Rz), and RayCrafter's export of a collimating
off-axis parabola, which tilts a break about two axes, assumes that.

## What is read

`Zemax_reference_output/own_fields/surfaces.csv` (written for every surface by
`make_zemax_reference.py`, nothing set or read by hand): the row of surface 3, with Zemax's own
**global orientation matrix** (`global_r11` ... `global_r33`, local to global, by rows), the dummy
surface's global vertex (`global_x_mm`, `_y_`, `_z_`, from the stop) and the chief ray's local
position and direction cosines there (`chief_X`, `chief_Y`, `chief_L`, `chief_M`, `chief_N`); the
row of surface 4 gives the chief ray's local position on the image. The global axes are those of
the stop, which the beam travels along (+z). `prescription.txt` (Zemax's own text) is also kept.

## Expected: four predictions, clearly apart

The two orders, each with right-handed tilts (Zemax's positive tilt about x turns y towards z) and,
in case that is the other way, with every tilt negated. `evaluation_tools/from_zemax/
coordbrk_tilt_order.py` computes them (and a test checks Rz.Ry.Rx against Optiland). Matrix rows
are separated by `/`; local `chief_L, M, N` is the third row of the matrix; positions in mm.

| Name | Turn | Global matrix, row by row | Vertex of surface 3 | Chief L, M, N | Chief X, Y on surface 3 | Chief X, Y on the image |
|---|---|---|---|---|---|---|
| `xyz` | Rx.Ry.Rz, right-handed: Zemax's documented order 0 | +0.4924 -0.5868 +0.6428 / +0.8700 +0.3105 -0.3830 / +0.0252 +0.7478 +0.6634 | +64.2788 -38.3022 +66.3414 | +0.0252 +0.7478 +0.6634 | +3.7987 +112.7242 | +7.5975 +225.4484 |
| `zyx` | Rz.Ry.Rx, right-handed: Optiland 0.6.3's reader | +0.4924 -0.4568 +0.7408 / +0.5868 +0.8029 +0.1050 / -0.6428 +0.3830 +0.6634 | +74.0843 +10.5040 +66.3414 | -0.6428 +0.3830 +0.6634 | -96.8909 +57.7350 | -193.7818 +115.4701 |
| `xyz_left` | Rx.Ry.Rz, every tilt negated | +0.4924 +0.5868 -0.6428 / -0.4568 +0.8029 +0.3830 / +0.7408 +0.1050 +0.6634 | -64.2788 +38.3022 +66.3414 | +0.7408 +0.1050 +0.6634 | +111.6713 +15.8333 | +223.3426 +31.6666 |
| `zyx_left` | Rz.Ry.Rx, every tilt negated | +0.4924 +0.8700 +0.0252 / -0.5868 +0.3105 +0.7478 / +0.6428 -0.3830 +0.6634 | +2.5201 +74.7828 +66.3414 | +0.6428 -0.3830 +0.6634 | +96.8909 -57.7350 | +193.7818 -115.4701 |

Any two differ by at least 0.67 in a matrix element and 100 mm in the chief ray's position on
the dummy surface. The chief ray hits the dummy surface 150.7 mm along global z (100 / 0.6634): the
large local positions are that oblique hit, not an error.

**Pass** (the run decides): the matrix of surface 3 is within 1e-5 of one row's, and the other
three are further than 0.05 away; the vertex, `chief_L, M, N` and the positions on surfaces 3 and
4 then agree with that row to 1e-4. `uv run python -m evaluation_tools.from_zemax.coordbrk_tilt_order`
prints which row it is. **`xyz`: the documented order holds; RayCrafter's export is right in
Zemax, and Optiland's reader is the one in error (evaluation #202).** `zyx`: Zemax turns as
Optiland does, and RayCrafter's export of two-axis breaks (the collimating OAP, #407) is wrong
in Zemax. `xyz_left`/`zyx_left`: the order is read as named but Zemax's tilts are left-handed;
every export and reader of tilts is then affected, so look at the matrix itself. None of the four:
read the matrix; the order is neither (a gimbal convention of another kind).

Not tested: order 1 (`PARM 6 1`, tilt z, y, x, then decenter), which neither reader writes.
