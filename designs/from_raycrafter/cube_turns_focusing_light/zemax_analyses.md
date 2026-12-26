# Zemax analyses: a beam splitter cube that turns focusing light

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/run_zemax_session.py` with the design's name (`RUN_ZEMAX.md` beside it).
Nothing is set by hand in OpticStudio. Run in Zemax on 2026-12-26 (the end of this file).

## The design

A Thorlabs AC254-100-A and, 50 mm behind it in its focusing beam, a 10 mm N-SF1 beam splitter cube that turns the light
to +y (`Bench.add_beam_splitter_cube`); the image is in air 41.017 mm beyond the cube's side. The beam is 8 mm wide at
632.8 nm, at 0, 1.5 and 3 degrees in y. The cube cuts about 2 % of the last field.

Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.beam_splitter_cube_designs`; `export_zmx` writes the `.zmx`.

## What is tested ([raycrafter #592](https://github.com/raycrafter-optical-design/raycrafter/issues/592))

The file has the cube's glass on both sides of a mirror, which no Zemax run in this repository had before:

| Surface | | Glass behind | Distance behind (mm) | Aperture, half widths x, y (mm) |
|---|---|---|---|---|
| 5 | the face the light enters | N-SF1 | 5 | 5, 5 |
| 6 | break, 45 degrees about x | | 0 | |
| 7 | the diagonal, a mirror | N-SF1, by Zemax's rule for mirrors | 0 | 5, 7.0711 |
| 8 | break, 45 degrees about x | | -5 | |
| 9 | the side face the light leaves by | air | -41.017 | 5, 5 |

## Expected (RayCrafter, pin 8cec5499; written before any run)

At the image, x and y in Zemax's own axes there:

| Field | Chief ray x, y (mm) | RMS spot radius (µm) | Light through | RMS wavefront (waves) | Strehl | MTF at 10 / 20 / 30 / 50 cycles/mm, tangential | sagittal |
|---|---|---|---|---|---|---|---|
| 0 degrees | 0, 0 | 9.5495 | 100 % | 0.1253 | 0.517 | 0.832 / 0.611 / 0.417 / 0.194 | the same |
| 1.5 degrees | 0, 2.613750 | 7.1828 | 100 % | 0.0953 | 0.691 | 0.870 / 0.713 / 0.565 / 0.347 | 0.852 / 0.663 / 0.491 / 0.268 |
| 3 degrees | 0, 5.226896 | 3.4092 | 97.8 % | 0.0603 | 0.866 | 0.889 / 0.771 / 0.658 / 0.457 | 0.894 / 0.780 / 0.667 / 0.468 |

The focal length is 100.1244 mm. The share of light depends a little on the pattern of rays (97.8 to 98.0 %).

In Zemax's global coordinates (surface 1 at 0, 0, 0; mm): the entry face at (0, 0, 76.5), the diagonal at (0, 0, 81.5),
the side face at (0, 5, 81.5), the image at (0, 46.017, 81.5).

Chief rays at the cube (x, y in Zemax's axes at the surface, mm): surface 5, (0, 0), (0, 1.6479), (0, 3.2959); surface 9,
(0, 0), (0, 1.7682), (0, 3.5365).

What a mistake would look like. The numbers are a trace of our own through copies of the file with the fault in them
(`tests/test_unit/zmx_light_trace.py`), by Zemax's documented rules:

| If | then | seen in |
|---|---|---|
| the glass were lost behind the diagonal | RMS spots of 492, 490 and 481 µm; chief rays at y = 2.262 and 4.523 mm | spots, chief rays |
| the whole cube were air | RMS spots of 108, 111 and 117 µm; chief rays at y = 2.700 and 5.398 mm | spots, glasses |
| the diagonal's half widths were swapped | 51 % of the light through at 3 degrees; 0 and 1.5 degrees unchanged | light through, outline |
| they were read as full widths | 77 % through at 1.5 degrees, 16 % at 3 degrees; 0 degrees unchanged | light through, outline |
| full widths stood in their place | no light changes, as the side face cuts the same rays | outline only |
| the distance behind the diagonal had the other sign | RMS spots of 175, 172 and 164 µm; the image at y = 36.017 mm in space | spots, `surfaces.csv` |
| the light were turned to the other side | no spot and no light changes; the image at (0, -46.017, 81.5) mm in space | `surfaces.csv` only |

## Pass

- `uv run python -m evaluation_tools.from_raycrafter.cube_pass_check` (any machine, after both cube designs have run) says
  PASS on every line: each surface's place within 1e-8 mm and its axes within 1e-9 (Zemax's global matrices in
  `surfaces.csv`), the cube whole and the image where RayCrafter has them, each chief ray within 1e-6 mm in x and in y.
- `compare_zemax`: every ray at the image within its limits, the same rays stopped ("Round trip" rows), the diagonal's half
  widths (Zemax's own, from `Zemax_layouts/layouts.json`), and spot, wavefront, Strehl ratio, MTF and footprints Match.
- The f-number is a definition: RayCrafter's is of the light that gets through on the axis.

There is one mirror, an odd number, so Zemax's Huygens PSF sums over the sphere of the opposite sign (evaluation #84), and
no Huygens MTF is asked for. The FFT MTF, the FFT PSF and the wavefront map do not depend on that.

Our own trace of the exported file gives RayCrafter's chief rays. That is not a Zemax result: a rule of Zemax's that we
read wrongly would be wrong in both.

## Result (Zemax run of 2026-12-26)

The predictions above are left as they were written. `cube_pass_check` says PASS on every line: each surface is within
2.1e-14 mm of its place, the side face at (0, 5, 81.5) and the image at (0, 46.017, 81.5), so Zemax keeps the glass behind the
diagonal and turns the light to +y. None of the faults of the table is there.

| Field | Chief ray y (mm) | RMS spot radius (µm) | Light through | Strehl | MTF at 10 / 20 / 30 / 50 cycles/mm, tangential | sagittal |
|---|---|---|---|---|---|---|
| 0 degrees | 0 | 9.5495 | 100 % | 0.515 | 0.831 / 0.608 / 0.414 / 0.192 | the same |
| 1.5 degrees | 2.613750 | 7.1828 | 100 % | 0.690 | 0.869 / 0.711 / 0.563 / 0.345 | 0.851 / 0.661 / 0.489 / 0.266 |
| 3 degrees | 5.226896 | 3.4077 | 97.4 % | 0.868 | 0.888 / 0.771 / 0.657 / 0.455 | 0.894 / 0.779 / 0.666 / 0.466 |

The Strehl ratios of the first two fields are converged from Zemax's own wavefront (its Huygens PSF gives 0.528 and 0.698 on its
grid); the last is its Huygens PSF's. The spot at 3 degrees and the light through are those of Zemax's 4921 rays. Its FFT MTF is
0.003 from the MTF of its own rays, which is RayCrafter's to 6e-5.

The footprint rows first failed, though Zemax's rays meet the faces where RayCrafter's do: the two programs print the limits
of different rays. RayCrafter's are of every ray that arrives at a face, Zemax's leave out each ray that is stopped anywhere in
the system. So the rays that get through the face are compared, one by one (`from_raycrafter/footprint_comparison.py`): 121, 121 and 104 rim rays at the
entry face, 121, 121 and 102 at the side face, the same rays in both programs to 1e-14 mm. Of the 121 rays of the last field the
entry face stops 17 in both. Two more pass beyond the diagonal's edge: Zemax stops them at the diagonal (surface 7), RayCrafter
at the side face, which they miss too.

Every row of the comparison is Match.
