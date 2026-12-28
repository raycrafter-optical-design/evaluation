# Zemax analyses: remote focusing, the mirror at three positions

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/run_zemax_session.py` with the three names below (`RUN_ZEMAX.md` beside it).
Nothing is set by hand in OpticStudio, and no step is new. Run in Zemax on 2026-12-28 (the end of this file).

## The design

RayCrafter's example "Remote focusing" ([raycrafter #603](https://github.com/raycrafter-optical-design/raycrafter/issues/603)).
A 6 mm uniform beam at 920 nm, on the axis, goes straight through a 12.7 mm N-BK7 beam splitter cube and a 2 mm
quarter-wave plate. A Thorlabs 354240-B asphere (f = 8 mm) focuses it through its 0.25 mm window on a flat mirror. The light comes
back through all of them (`Bench.send_light_back`), the cube turns it out of its side, and a 1:1 relay of two
AC254-100-B takes it to a second 354240-B, which stands still. The mirror moves; the focus of the second lens moves
twice as far, and one lens undoes the spherical aberration that the other has away from its focus.

There is one design for each position of the mirror:

| Design | Gap from the first lens's window to the mirror |
|---|---|
| `remote_focusing` | 0.69681 mm, the lens's focus: the example as it is |
| `remote_focusing_mirror_0p60mm` | 0.6 mm |
| `remote_focusing_mirror_0p80mm` | 0.8 mm |

They are not configurations of one file: RayCrafter writes a Zemax configuration only for each scan position, and an exported
file is not edited by hand. The image is at the smallest spot in each, as RayCrafter's autofocus puts it.

Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.remote_focusing_designs`; `export_zmx` writes the `.zmx`.

## What is tested

- **Where the focus goes** as the mirror moves, at f/1.3, where the depth of focus (wavelength / NA^2) is about 6 um.
- **How sharp it is.** The first asphere is met twice, the second time turned round and behind a mirror, so its
  conic constant and its terms in r^4 to r^10 must have the right signs there (surface 13).
- **A cube met twice** ([raycrafter #592](https://github.com/raycrafter-optical-design/raycrafter/issues/592)), as in `cube_return_pass_tilted_mirror`: surfaces 1 and 2, then 16 to 20.
- **A glass no design here had:** D-ZK3M, from Zemax's LIGHTPATH catalogue. If OpticStudio lacks it the run stops and says so, before anything is analysed.

The file has no polarisation and no coatings: its diagonal turns all the light. RayCrafter's own example sends all of it through too.

## Expected (RayCrafter 34ba1891, the same at the pin 25c48c59; written before any run)

The gap is from the second lens's window to the image. The same two best focuses are given for each position of the mirror: the
smallest spot, and the least RMS wavefront.

| Mirror gap (mm) | Best focus | Gap (mm) | RMS wavefront (waves) | Strehl | f-number |
|---|---|---|---|---|---|
| 0.69681 | smallest spot | 0.69791 | 0.01272 | 0.9936 | 1.3176 |
| | least RMS wavefront | 0.69745 | 0.00698 | 0.9981 | 1.3176 |
| 0.60000 | smallest spot | 0.88634 | 0.02858 | 0.9688 | 1.2922 |
| | least RMS wavefront | 0.88725 | 0.01796 | 0.9874 | 1.2922 |
| 0.80000 | smallest spot | 0.48554 | 0.03363 | 0.9563 | 1.3452 |
| | least RMS wavefront | 0.48673 | 0.02046 | 0.9838 | 1.3452 |

So the focus moves by +0.188 mm for a mirror 0.097 mm nearer, and by -0.212 mm for one 0.103 mm farther. With a plane reference in place of
the exit pupil's sphere RayCrafter's Strehl ratios differ by 0.0001 at most. The f-number is 1 / (2 sin a) of the beam's edge, not Zemax's working
or paraxial one. All the light gets through. The RMS spot radius at the smallest spot is 0.18, 0.37 and 0.45 um.

What a mistake would look like (our own trace of a copy of the file with the fault in it):

| If | then |
|---|---|
| the asphere's higher terms were lost on the way back | an RMS wavefront of more than 1 wave in all three |
| their signs, or the curvature's, were wrong there | the beam does not get through |
| the cube were air on the way back | no change with the mirror at 0.697 mm; at 0.6 and 0.8 mm the focus 3.1 and 3.8 um nearer, Strehl 0.954 and 0.941 |

## Asked for

- `as_exported`: the ordinary run at the smallest spot. Huygens pixels are 0.05 um (the first dark ring is 1.5 um from the peak), the MTF goes to 800 cycles/mm (the cutoff is about 825).
- `as_exported_quick_focus`: where Zemax puts the smallest spot.
- `huygens_defocus`: the Huygens PSF at both best focuses, summed over the exit pupil's sphere (Zemax's own choice, `auto`) and over a plane (`planar`).

## Pass

- `uv run python -m evaluation_tools.from_raycrafter.remote_focusing_check` (any machine, after the run) says PASS on every line: Quick Focus's gap within
  1 um of the prediction, and each Strehl ratio within 0.005.
- `compare_zemax`: every ray at the image within its limits, and spot, wavefront, Strehl ratio, MTF and footprints Match at the site's usual tolerances.

There are two mirrors, an even number, so Zemax's Huygens PSF has the usual sign.

**If `auto` fails and `planar` passes,** Zemax's sphere is the cause, not the design. If only the gap of the least RMS wavefront is off, compare the spot first: it is of the rays alone.

## Checked before the run, without Zemax

`remote_focusing_check` traces the exported files by plain vector refraction (`zmx_plain_trace.py`: no RayCrafter, no Optiland, the glasses from
their makers' formulas). It gives all six gaps to 0.01 um, the RMS wavefronts to 0.0001 waves and the Strehl ratios to 0.0005. That is not
a Zemax result: a rule of Zemax's that we read wrongly would be wrong in both.

## Result (Zemax run of 2026-12-28)

The predictions above are left as they were written. No step failed and there was no warning. `remote_focusing_check` says PASS on
every line, and none of the faults of the table is there.

| Mirror gap (mm) | Quick Focus's gap (mm) | Strehl there, predicted | Zemax | Strehl at the least RMS wavefront, predicted | Zemax |
|---|---|---|---|---|---|
| 0.69681 | 0.69791 | 0.9936 | 0.9935 | 0.9981 | 0.9981 |
| 0.60000 | 0.88634 | 0.9688 | 0.9681 | 0.9874 | 0.9878 |
| 0.80000 | 0.48554 | 0.9563 | 0.9562 | 0.9838 | 0.9842 |

Quick Focus's gaps are the predicted ones to 0.00001 mm. Zemax's Strehl ratios are the same over the sphere (`auto`) and over the plane (`planar`).

Every row of `compare_zemax` is Match. With the mirror at 0.6 mm the two MTF rows are 0.0096 from Zemax's FFT MTF, beyond the 0.005 of a Match:
they match only because that MTF takes the direction cosine as linear in the pupil ([#263](https://github.com/raycrafter-optical-design/evaluation/issues/263)).
RayCrafter made to do the same is 0.0047 from it. The exact MTF of Zemax's own rays is no reference there: how the rays are weighted moves it by
0.0076, more than its guard allows (`exact_mtf.py`). At the other two positions the guards hold, and RayCrafter is within 0.0001 of it.
