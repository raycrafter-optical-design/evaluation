# Zemax analyses: Catalogue cylinders: anamorphic beam expander, power in x

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which
writes `Zemax_reference_output/`. Rebuilt by
`python -m evaluation_tools.from_raycrafter.cylinder_designs`.

## The design

Thorlabs LK1662L1-A and ACY254-100-A, turned 90 degrees (power in x), 47.7975 mm apart, a 2x expander in x, then an AC254-100-A 20 mm behind; a collimated 8 mm beam at 0 and 0.5 degrees, at the d, C and F lines; image at the d line's best focus. The expander is made afocal at the d line in its power section (RayCrafter's paraxial x and y sections, `cylinder_focus.section_summaries`); the other section passes it unchanged, so the image is anamorphic: f/12.5 in one section, about f/6.25 in the other. Every lens is read from RayCrafter's catalogue as the vendor's file gives it.

## What is tested ([raycrafter #365](https://github.com/raycrafter-optical-design/raycrafter/issues/365))

The same turned 90 degrees, power in x, so the 0.5 degree field lies along the cylinders' axes, and the rectangular LK1662L1-A is turned with them. Catalogue cylinders as RayCrafter reads them from the vendor's files (raycrafter #365): a rectangle, a cylindrical achromat of two glasses, both sections' focal lengths at three wavelengths. The standard set (rays, spots, fans, wavefront, Strehl ratio, MTF, encircled energy), Zemax's Huygens MTF beside its FFT MTF (its rays depart from a plane in the pupil by 0.013), and the `sections` step: each section's effective and back focal lengths at d, F and C by a paraxial ray and a near-axis real ray, and `EFLX` / `EFLY`. Zemax's own first-order data (`EFFL`, pupils) are of the y-z section alone.

## Expected (RayCrafter, branch `cylinder-catalogues-365`)

Each section's first order (mm; the back focal length from the last surface):

| Wavelength (Zemax's number) | Section | EFL | BFL |
|---|---|---|---|
| d (1) | y | 100.0698 | 97.1636 |
| d (1) | x | 50.0318 | 97.1636 |
| F (2) | y | 100.0249 | 97.1270 |
| F (2) | x | 49.9679 | 97.7004 |
| C (3) | y | 100.1563 | 97.2462 |
| C (3) | x | 50.1213 | 97.0636 |

- Image from the last surface: 96.3716 mm.
- RMS spot at d, 0 and 0.5 degrees: 27.072, 29.507 um.
- RMS wavefront at d, 0 and 0.5 degrees: 0.4373, 0.4413 waves; Strehl ratio 0.0449, 0.0529.

## What counts as a pass

- No `as_exported:` warning; the glasses' indices at d, F and C within 1e-5.
- `sections/by_wavelength.csv`: every section's effective and back focal length at every wavelength within 0.01 % (or 0.002 mm) of the table above, by both rays; an afocal section is infinite in both. `EFLX` and `EFLY` agree with the d rows.
- The standard set within the usual tolerances of the comparison pages.
