# Zemax analyses: Ideal F/5 lens with a central obstruction

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

An ideal lens (f = 500 mm, 120 mm across) at z = 100 mm under a 100 mm beam at 550 nm (F/5), from
a source plane at z = 0; a round obstruction 30 mm across, centred, with no vanes, at z = 95 mm, so
that the pupil is an annulus with eps = 0.3. Beams at 0 and 0.5 degrees; image at the focus
(z = 600 mm). Built with RayCrafter's `Bench` (`add_paraxial_lens`, `insert_obstruction(95,
diameter_mm=30, vane_count=0)`).

## What is tested ([raycrafter #374](https://github.com/raycrafter-optical-design/raycrafter/issues/374))

The `.zmx` writes the obstruction as a flat surface in air with `OBSC 0 15` (blocking radii 0 to
15 mm) and the lens as a `PARAXIAL` surface. Zemax's standard set is run, and, as
`encircled_energy` asks, its Diffraction Encircled Energy at each field
(`diffraction_encircled_energy`; FFT, at Zemax's default reference). The rays are traced with 12
rings, so that no pupil point falls on the obstruction's edge (rings at radii 0.25 and 0.333 of the
pupil; eps is 0.3): 37 of 469 are stopped at both fields.

## Expected

RayCrafter: EFL 500 mm, F/5, MTF cutoff 361.1 cycles/mm. The MTF equals its own diffraction limit
with the obstruction, and at 0.5 deg is within 0.002 of that at 0 deg:

| Cycles/mm | 25 | 50 | 100 | 150 | 200 | 300 |
|---|---|---|---|---|---|---|
| MTF, 0 deg | 0.8730 | 0.7482 | 0.5164 | 0.3690 | 0.3137 | 0.0896 |

Encircled energy (diffraction) at 0 deg: 0.5978 within 2 um, 0.6866 within 3.36 um (the Airy
radius of the full pupil, 3.378 um), 0.8359 within 5 um, 0.9196 within 10 um, 0.9655 within
20 um; 50 % within 1.650 um and 80 % within 4.695 um. At 0.5 deg within 0.002. An annulus of
eps 0.3 at NA 0.1 by the closed form (Mahajan) gives 0.6014, 0.6838, 0.8348, 0.9157 and 0.9608 at
those radii; its MTF 0.8753, 0.7526, 0.5241 at 25, 50, 100 cycles/mm (cutoff 363.6, as F/5 is NA
0.0995, not 0.1).

**Pass:** no `as_exported:` warning; the same 37 rays stopped at each field; Zemax's FFT MTF within
0.01 of RayCrafter's at every frequency, and its encircled energy within 0.01 at every radius
(both in Zemax's own sampling, which `Zemax_reference_output/` records).
