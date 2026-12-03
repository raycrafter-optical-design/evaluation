# Zemax analyses: AC254-050-A as an objective at infinity

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

A Thorlabs AC254-050-A turned to work as an objective: the object on its front focal plane (555 nm), an 8 mm stop 0.5 mm behind it that the fields fill, object heights 0, 1.5 and 3 mm. Every point leaves collimated. The lens is a Thorlabs AC254-050-A (N-BAF10 and SF10), its more curved (crown) face to the object, as the catalogue places it. The light leaves collimated, so RayCrafter ticks
"Afocal Image Space" in the file. The image plane is 50 mm behind the last surface; where it is
does not matter.

## What is tested ([raycrafter #166](https://github.com/raycrafter-optical-design/raycrafter/issues/166))

Distortion of a finite object imaged at infinity, measured on the leaving angles (Afocal Image Space, #166), on a real lens. RayCrafter's value agrees, by reversibility, with its beam distortion of the lens turned round.

**Why this one:** A real lens, so a small distortion: does Zemax's afocal grid distortion for object-height fields agree with RayCrafter's slope against height?

**Expected:** RayCrafter: distortion +0.0170 % at 1.5 mm and +0.0681 % at 3 mm (the grid's corner); scale -1/f = -0.019944 per mm.

## What is run

One system, `as_exported`: `objective_at_infinity_AC254-050-A.zmx` exactly as RayCrafter exported it, at its own fields, with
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
