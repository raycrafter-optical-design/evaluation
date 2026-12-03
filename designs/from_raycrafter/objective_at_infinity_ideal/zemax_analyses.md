# Zemax analyses: Ideal objective, object imaged at infinity

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

An ideal (paraxial) lens of f = 10 mm with the object on its focal plane (object-space NA 0.25, 555 nm), object heights 0, 0.25 and 0.5 mm: every point leaves as a collimated beam. The lens is an ideal (paraxial) lens, f = 10 mm, 10 mm across. The light leaves collimated, so RayCrafter ticks
"Afocal Image Space" in the file. The image plane is 50 mm behind the last surface; where it is
does not matter.

## What is tested ([raycrafter #166](https://github.com/raycrafter-optical-design/raycrafter/issues/166))

Distortion of a finite object whose light leaves collimated, measured on the leaving angles (Afocal Image Space), as RayCrafter has done since #166: none, with a scale of -1/f = -0.1 per mm, wherever the image plane is.

**Why this one:** It isolates the convention: with no aberration, any distortion Zemax reports is a difference in how its Afocal Image Space measures object-height fields (angle, tangent or sine of the leaving ray against the object height), not in the optics.

**Expected:** Grid distortion 0 %. Leaving chief ray slope -h / 10 for object height h (mm): -0.025 at 0.25 mm, -0.05 at 0.5 mm.

## What is run

One system, `as_exported`: `objective_at_infinity_ideal.zmx` exactly as RayCrafter exported it, at its own fields, with
the same analyses as the other afocal designs (`keplerian_telescope_no_eye/zemax_analyses.md`).
What matters here is D4: the distortion curve and the grid distortion, on the leaving angles.

## Look at first

`afocal_image_space` in `system.json` must be true. The leaving chief rays' directions (L, M, N
in `fields.csv`) give the slopes M / N that RayCrafter compares with the object height. Does
Zemax's grid distortion use tan, sin or the angle of the leaving ray? Compare its numbers with
the slopes before reading anything into a difference.

The run records all of it: `as_exported/grid_distortion.txt` has the maximum distortion and the
units of its columns.

## Suggested tolerances (to settle when the Zemax numbers are in)

| Quantity | Match | Partial |
|---|---|---|
| Ray directions at the image | 1e-8 | 1e-5 |
| Distortion | 0.005 percentage points | 0.05 |

## Left out, and why

- **MTF, PSF against focus:** with an afocal output Zemax gives them per mrad; not what is tested.
- **Chromatic analyses:** one wavelength.
