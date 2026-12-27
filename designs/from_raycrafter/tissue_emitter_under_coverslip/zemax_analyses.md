# Zemax analyses: a tissue phantom's emitter under a coverslip

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. **Not run in Zemax yet.**

## The design

The unscattered light of an emitter 0.3 mm deep in a tissue phantom of index 1.36, on the axis and at its edge (0.5 mm), goes through a 0.17 mm N-BK7 coverslip on the tissue and is imaged at 2x by a Thorlabs AC254-050-A, a 10 mm iris at its back focus and an AC254-100-A. NA 0.1, 520 nm.
The image is at RayCrafter's best focus (z = 280.8144 mm). The scattering of the phantom plays no part: a sequential file
holds only the light that crosses the tissue without being scattered.
`python -m evaluation_tools.from_raycrafter.tissue_emitter_designs` builds it again.

## What is tested

Zemax has not been shown such a file before. The object is inside the tissue, in a model glass (`GLAS ___BLANK`, n_d
1.357325, V_d 55.8, index 1.36 at 520 nm), and the tissue touches the coverslip, so the file has no surface at the tissue's top: the object is in the tissue's glass, 0.3 mm in front of the coverslip.
The cones are about the axis: a telecentric object space (`FTYP 1 1 ...`) with an object-space NA of 0.09993, so that
the iris at the back focus is just filled. The file's stop is the first lens, which a telecentric object space ignores.

## Expected (RayCrafter 43b3ba85), written before any run

| Object height (mm) | Chief ray x, y (mm) | Rays through, of 331 | RMS spot (um) | RMS wavefront (waves) | Strehl |
|---|---|---|---|---|---|
| 0 | 0, 0 | 331 | 3.701 | 0.0660 | 0.844 |
| 0.5 | 0, -0.996422 | 308 | 4.407 | 0.0540 | 0.891 |

Magnification -1.9957. The MTF ends at 193 cycles/mm. The iris (surface 6) stops 23 rays of the edge point, whose
cone the lens's coma moves a little off it.

What we expect to be hard:

- **How Zemax spreads the rays in a telecentric cone.** RayCrafter spreads them evenly in the sine of the angle, as an
  objective fills its back aperture; its export says that the file cannot hold this. A Zemax cone from an object-space NA that is
  not telecentric is even in the tangent. If the telecentric one is even in the sine, the rays agree one by one to about
  1e-8 mm. If it is even in the tangent they differ by up to 2.2e-5 mm on the axis and 3.1e-5 mm at the edge, and
  the row "Rays at the image, ray by ray" is a Partial for that reason alone; the chief rays, the rays stopped and the
  edge of the cone are the same either way.
- **What the NA is measured in.** n sin(angle) with the tissue's index: the edge ray's sine is 0.07348 in the tissue. Were it
  read as the sine itself, the cone would be 1.36 times too wide and the iris would stop about half the rays.
- **A telecentric setting that Zemax does not take from the file.** The run reads it back (`telecentric_object_space` in
  `system.json`) and warns. The edge point's cone would then go to the middle of the first lens, pass the iris 0.6 mm off its
  centre, and lose more rays on one side.

**Pass:** no `as_exported:` warning; each chief ray within 1e-4 mm; the same rays stopped; the RMS spot radius of the axial
point within 1 % and its Strehl ratio within 0.01; the rays one by one within 1e-6 mm, or the two differences above.

## Checked without Zemax (2026-12-27)

This does not replace Zemax: it reads the file as we believe Zemax does. A plain vector trace of the `.zmx`
(`evaluation_tools/from_raycrafter/zmx_plain_trace.py`'s, started from the object with cones even in the sine) gives
RayCrafter's rays within 1.4e-8 mm and stops the same ones, at both points.
