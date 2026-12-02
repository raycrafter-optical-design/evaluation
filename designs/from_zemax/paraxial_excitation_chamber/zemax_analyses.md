# Zemax analyses: paraxial excitation into a 30 mm block

What Zemax is asked for, why, and which tool each result tests. The settings are in
`zemax_analyses.json`. A person runs `evaluation_tools/from_zemax/make_zemax_reference.py`
(`RUN_ZEMAX.md` beside it), which writes `Zemax_reference_output/`.

## The design

A 15 mm entrance pupil, a stop 50 mm in front of an ideal lens of f = 50 mm (so telecentric,
NA 0.15), 30.854 mm of air, then 30 mm of a model glass (n_d 1.56, V_d 64.17, dPgF -0.0009) that
runs up to the image: probably the sample chamber of a light-sheet microscope. Fields are paraxial
image heights of 0 and 5 mm. One wavelength, 0.587 um. The file's name says n = 1.52, the glass in
it 1.56.

## System

`own_fields`: the file untouched.

| # | Zemax result | Files | Question it answers | Optiland | RayCrafter |
|---|---|---|---|---|---|
| **A** | **Was the file read correctly?** | | | | |
| A1 | Index after each surface at seven wavelengths, with the file's dPgF and with 0 | `glass_indices.csv`, `glass_indices_without_dpgf.csv` | How far is Optiland's dispersion for a model glass from Zemax's, and how much of that is dPgF? | yes | yes |
| A2 | Prescription, and the model glass as Zemax holds it | `system.json`, `prescription.txt` | Same system? | yes | yes |
| A3 | Chief ray on each surface, with its direction | `surfaces.csv` | Is the 5 mm field a 5.711 deg beam through the stop's centre? | yes | the beam angle |
| **B** | **Same rays?** | | | | |
| B1 | 331 rays at the image, each with its OPD, both fields | `rays_at_image.csv` | Ray positions on an image inside glass | yes | positions |
| B2 | EFL, f-numbers, pupils, chief ray, RMS spot and wavefront | `fields.csv` | First order and image quality | yes | EFL, f-number, RMS spot |
| B3 | Spot diagram, ray fan | `field_*/spot*`, `ray_fan*` | | yes | **plot** |
| **C** | **Diffraction** | | | | |
| C1 | FFT MTF to 500 cycles/mm | `field_*/fft_mtf*` | | yes | **plot** |
| C2 | Wavefront map, Zernikes, OPD fan, Huygens PSF | `field_*/` | Reference for an image inside glass (raycrafter #181) | untried | no: it sees no focus behind the glass |
| C3 | RMS spot and wavefront through focus, +/-0.3 mm | `field_*/rms_*_vs_focus*` | Where is best focus inside the block? | yes | no (#181) |
| **D** | **Against field** | | | | |
| D1 | RMS spot, RMS wavefront and Strehl from 0 to 5 mm | `field_scan.csv`, `*_vs_field*` | | yes | RMS spot |
| D2 | Field curvature, distortion, grid distortion | `field_curvature_distortion_*`, `grid_distortion*` | | yes | distortion |

"Yes" means we expect the tool to give it, not that it is right. None of these has been compared yet.

## Left out, and why

- **Seidel coefficients:** the lens is ideal, so they say nothing about it.
- **Chromatic analyses:** one wavelength. A1 covers the dispersion.

## Suggested tolerances (to settle when the Zemax numbers are in)

| Quantity | Match | Partial |
|---|---|---|
| Index of refraction (model glass) | 1e-5 | 5e-4 |
| Ray positions at the image | 1e-6 mm | 1e-3 mm |
| EFL, f-number | 1e-6 of the value | 0.1 % |
| RMS spot from the same rays | 0.1 % | 2 % |
| MTF | 0.005 | 0.02 |
