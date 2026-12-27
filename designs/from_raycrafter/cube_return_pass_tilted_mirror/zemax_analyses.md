# Zemax analyses: out through a beam splitter cube and back, turned by it

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/run_zemax_session.py` with the design's name (`RUN_ZEMAX.md` beside it).
Nothing is set by hand in OpticStudio. Run in Zemax on 2026-12-26 (the end of this file).

## The design

Light goes straight through a 12.7 mm N-BK7 beam splitter cube and, 30 mm on, an AC254-100-A, to a flat 25.4 mm mirror
90 mm behind the lens, tilted by 1.3 degrees towards 30 degrees. It comes back through the lens (`Bench.send_light_back`), off the axis
in x and y, and the cube's diagonal turns it out of the cube's side (+x), to an AC254-150-A 25 mm away and the image. The
beam is 6 mm wide at 632.8 nm, at 0 and 1 degree in y. The cube cuts a little under 1 % of each field on the way back.

Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.beam_splitter_cube_designs`; `export_zmx` writes the `.zmx`.

## What is tested ([raycrafter #592](https://github.com/raycrafter-optical-design/raycrafter/issues/592))

The cube is in the file twice: surfaces 2 and 3 are a block of glass, 13 to 17 the cube with its diagonal. The distances run
backwards after the return mirror, so those of the second cube have the other sign than in `cube_turns_focusing_light`,
and the breaks turn about y:

| Surface | | Distance behind (mm) | Aperture, half widths x, y (mm) |
|---|---|---|---|
| 7, 8, 9 | break, return mirror, break (order flag 1) | -90 behind 9 | |
| 13 | the face the light comes back to | -6.35 | 6.35, 6.35 |
| 14 | break, 45 degrees about y | 0 | |
| 15 | the diagonal, a mirror in the glass | 0 | 8.9803, 6.35 |
| 16 | break, 45 degrees about y | 6.35 | |
| 17 | the side face the light leaves by | 25 | 6.35, 6.35 |

## Expected (RayCrafter, pin 8cec5499; written before any run)

At the image, x and y in Zemax's own axes there:

| Field | Chief ray x, y (mm) | RMS spot radius (µm) | Light through | RMS wavefront (waves) | Strehl | MTF at 10 / 20 / 30 cycles/mm, tangential | sagittal |
|---|---|---|---|---|---|---|---|
| 0 degrees | -0.561785, -0.324347 | 4.9963 | 99.3 % | 0.0255 | 0.974 | 0.719 / 0.455 / 0.235 | 0.718 / 0.455 / 0.231 |
| 1 degree | -0.566043, -3.872961 | 1.0987 | 99.3 % | 0.0053 | 0.999 | 0.733 / 0.473 / 0.242 | 0.727 / 0.467 / 0.235 |

The focal length is -204.1733 mm. The share of light depends a little on the pattern of rays (99.2 to 99.3 %).

In Zemax's global coordinates (surface 1 at 0, 0, 0; mm): surface 13 at (0, 0, 52.7), where surface 3 is; the diagonal at
(0, 0, 46.35), half way between surfaces 2 and 3; the side face at (6.35, 0, 46.35); the image at (228.67, 0, 46.35).

Chief rays at the cube (x, y in Zemax's axes at the surface, mm): surface 13, (3.7392, 2.1588), (3.7376, 3.6753); surface
17, (3.7628, 2.1724), (3.7611, 3.5467).

What a mistake would look like. The numbers are a trace of our own through copies of the file with the fault in them
(`tests/test_unit/zmx_light_trace.py`), by Zemax's documented rules:

| If | then | seen in |
|---|---|---|
| the glass were lost behind the diagonal | RMS spots of 186 and 189 µm; chief rays at (-0.740, -0.427) and (-0.742, -2.904) mm | spots, chief rays |
| the whole cube were air on the way back | RMS spots of 2.01 and 3.89 µm; chief rays at (-0.5653, -0.3264) and (-0.5695, -3.8538) mm | spots, chief rays, glasses |
| the diagonal's half widths were swapped | 67 % of the light through in both fields | light through, outline |
| they were read as full widths | 27 % and 15 % through | light through, outline |
| full widths stood in their place | no light changes, as the side face cuts the same rays | outline only |
| the distance behind the diagonal had the other sign | RMS spots of 12.1 and 7.4 µm; the image at x = 215.97 mm in space | spots, `surfaces.csv` |
| the light were turned to the other side | no spot and no light changes; the image at (-228.67, 0, 46.35) mm in space | `surfaces.csv` only |

## Pass

- `uv run python -m evaluation_tools.from_raycrafter.cube_pass_check` (any machine, after both cube designs have run) says
  PASS on every line: as for `cube_turns_focusing_light`, and what is met twice (the cube, each face of the lens) stands
  where it stood, within 1e-8 mm.
- `compare_zemax`: every ray at the image within its limits, the same rays stopped ("Round trip" rows), the diagonal's half
  widths (Zemax's own, from `Zemax_layouts/layouts.json`), and spot, wavefront, Strehl ratio, MTF and footprints Match.
- The f-number is a definition: RayCrafter's is of the light that gets through on the axis.

There are two mirrors, an even number, so Zemax's Huygens PSF has the usual sign. No Huygens MTF is asked for.

Our own trace of the exported file gives RayCrafter's chief rays. That is not a Zemax result: a rule of Zemax's that we
read wrongly would be wrong in both.

## Result (Zemax run of 2026-12-26)

The predictions above are left as they were written. `cube_pass_check` says PASS on every line: each surface is within
2.0e-13 mm of its place, the cube of the way back stands where the first one stood to 9.2e-14 mm, and the light leaves it on the
+x side, to the image at (228.67, 0, 46.35). None of the faults of the table is there.

| Field | Chief ray x, y (mm) | RMS spot radius (µm) | Light through | Strehl | MTF at 10 / 20 / 30 cycles/mm, tangential | sagittal |
|---|---|---|---|---|---|---|
| 0 degrees | -0.561785, -0.324347 | 4.9970 | 99.0 % | 0.970 | 0.717 / 0.451 / 0.231 | 0.716 / 0.452 / 0.226 |
| 1 degree | -0.566043, -3.872961 | 1.0987 | 98.7 % | 0.994 | 0.731 / 0.471 / 0.239 | 0.726 / 0.465 / 0.233 |

The spots and the light through are those of Zemax's 4921 rays; RayCrafter lets the same number of them through. The share
predicted, 99.2 to 99.3 %, was of RayCrafter's own patterns of rays. Zemax's FFT MTF is 0.003 to 0.005 from the MTF of its own
rays, which is RayCrafter's to 6e-5.

The footprint rows first failed, though Zemax's rays meet the faces where RayCrafter's do: the two programs print the limits
of different rays. RayCrafter's are of every ray that arrives at a face, Zemax's leave out each ray that is stopped anywhere in
the system. So the rays that get through the face are compared, one by one (`from_raycrafter/footprint_comparison.py`): 111 and 106 rim rays at the face the
light comes back to, 108 and 103 at the side face, the same rays in both programs to 2e-12 mm. The first face stops the 10 and 15
others in both. Three more of each field pass beyond the diagonal's edge: Zemax stops them at the diagonal (surface 15),
RayCrafter at the side face, which they miss too.

Every row of the comparison is Match but the f-number (0.39 %), as expected (shown on the page as a different definition, not counted; by RayCrafter's own definition it matches, since raycrafter 20accdff finds the edge of a cut beam finely): RayCrafter's, 34.16, is of the light that
gets through, Zemax's, 34.03, of the 6 mm beam as set. The focal lengths agree.
