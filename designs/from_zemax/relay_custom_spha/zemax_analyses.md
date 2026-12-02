# Zemax analyses: relay with custom spherical aberration

What Zemax is asked for, why, and which tool each result tests. The settings are in
`zemax_analyses.json`. A person runs `evaluation_tools/from_zemax/make_zemax_reference.py`
(`RUN_ZEMAX.md` beside it), which writes `Zemax_reference_output/`.

## The design

A collimated 15 mm beam at 0.5876 um through two groups 200 mm apart, each two LA1253 plano-convex
lenses, then 100 mm to a stop in air that is also the image. The file holds an AC254-100-A in each
group as well. Its glass surfaces (5, 6, 12, 13) have 1 as the sixth number of their `HIDE` line,
which we take to be "Ignore This Surface": traced without them, Optiland gives the semi-diameter the
file stores at the stop (7.492432 mm); with them, 15.85 mm (raycrafter #182). Confirmed in OpticStudio on 2026-12-02: its API reports the four surfaces as
ignored (`system.json`), and they are greyed out in the Lens Data Editor.

## Systems

| System | What | Why |
|---|---|---|
| `own_fields` | The file untouched | Is it read correctly? |
| `own_fields_afocal` | The same with "Afocal Image Space" ticked | The output is nearly collimated, so only a plane reference gives a wavefront in which the spherical aberration can be read |

| # | Zemax result | Files | Question it answers | Optiland | RayCrafter |
|---|---|---|---|---|---|
| **A** | **Was the file read correctly?** | `own_fields/` | | | |
| A1 | Which surfaces Zemax ignores, and which the file flags | `system.json`, `prescription.txt` | Is the sixth `HIDE` number the flag? | our patch | yes |
| A2 | How far rays reach on each surface; semi-diameters | `surfaces.csv`, `system.json` | 7.492432 mm at surface 15? | with patch | yes |
| A3 | Index after each surface | `glass_indices.csv` | N-BK7 and the old SF5 | yes | yes |
| **B** | **Same rays?** | `own_fields/` | | | |
| B1 | 331 rays at the image with OPD; EFL and pupils | `rays_at_image.csv`, `fields.csv` | | with patch | positions, EFL |
| B2 | Spot diagram, ray fan | `field_+0_deg/` | | with patch | **plot** |
| **C** | **Spherical aberration** | `own_fields_afocal/` | | | |
| C1 | Wavefront map, 37 standard Zernikes, OPD fan | `field_+0_deg/` | How much spherical aberration does the pair add? | with patch | its wavefront, if it takes the output as collimated |
| C2 | Seidel coefficients, surface by surface | `seidel.txt` | Which surfaces make it | with patch | no |

"With patch": Optiland needs the ignored surfaces taken out first. RayCrafter also moves the image
1 mm back, behind the aperture it makes of the stop: compare its rays at the stop.

## Left out, and why

- **Field analyses:** one field, on axis.
- **MTF, PSF and focus scans:** the image plane is far from any focus.

## Suggested tolerances (to settle when the Zemax numbers are in)

| Quantity | Match | Partial |
|---|---|---|
| Index of refraction | 1e-6 | 1e-4 |
| Ray positions at the stop | 1e-6 mm | 1e-3 mm |
| EFL | 1e-6 of the value | 0.1 % |
| RMS wavefront, Zernike coefficients | 0.001 waves | 0.01 waves |
