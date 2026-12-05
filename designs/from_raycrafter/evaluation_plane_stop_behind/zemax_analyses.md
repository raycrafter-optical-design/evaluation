# Zemax analyses: evaluation plane with the stop behind it

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run 8 (2026-12-05).

## The design

A new design (round 11), made in RayCrafter as `evaluation_plane_stop_behind.raycrafter`, with real
Thorlabs lenses in the layout of the unit test's paraxial `objective_like` system:

| z (mm) | Element |
|---|---|
| 50 | AC254-200-A (f = 200 mm), a 0.55 um beam |
| 250.32 | **the evaluation plane**, at RayCrafter's nearest focus |
| 300 | a 3 mm iris, **the stop** (Zemax: `FloatByStopSize`, semi-diameter 1.5 mm) |
| 400 | AC254-080-A (f = 80 mm), then the image |

Fields 0 and 0.25 degrees, with the fields filling the stop. The light that leaves the plane
spreads to the iris, so the iris, not the first lens, sets the pupil. A design cut off at the plane
would take the first lens rim as its stop; RayCrafter aims by the whole design instead.

**Why this one:** `evaluation_plane` with `truncated: false`. Zemax cannot delete the surfaces
behind the plane (the stop would go with them), so only the whole system is run, with a dummy
surface at z = 250.32 mm (after surface 3, 193.82 mm behind it) and the analyses taken there.

## What is run

`as_exported` (the file exactly as exported, at its own fields) and
`as_exported_evaluation_plane_whole_design`: the chief ray and 331 rays traced to the dummy surface,
and its Wavefront Map, FFT MTF and FFT PSF (the analyses with a `Surface` setting). The spot comes
from the rays. Zemax's field curvature, distortion, Spot Diagram, fans and Huygens PSF have no
`Surface` setting, so they are not given at the plane here.

## Look at first

Whether the wavefront and FFT PSF at a surface in front of the stop are meaningful to Zemax (where
it centres its reference sphere at a surface that is not the image is not documented; 4f_scan_system
checks it). If its RMS wavefront at the plane is far from RayCrafter's, check the Wavefront Map's
reference first. Run 8: Zemax's map at the plane leaves out the defocus to the paraxial focus
(on axis 0.0044 waves, while its own rays there give 0.0295 and RayCrafter 0.0294), so the
wavefront, Strehl and MTF rows at the plane are not scored (see 4f_scan_system). The stop behind the plane shows most in the MTF: aimed as a cut-off design would
be (the 8 mm beam), the cone at the plane is two thirds as wide as the stopped one, and so is its MTF cutoff.

## Tolerances

As for the image-plane checks (`evaluation_tools/pages/tolerances.py`).
