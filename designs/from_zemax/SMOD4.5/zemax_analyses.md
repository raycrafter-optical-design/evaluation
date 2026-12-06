# Zemax analyses: SMOD4.5 scan system

What Zemax is asked for, why, and which tool each result tests. The settings are in
`zemax_analyses.json`. A person runs `evaluation_tools/from_zemax/make_zemax_reference.py`, which
writes `Zemax_reference_output/`. Optiland is tested on its own; RayCrafter (its `dev` branch) has its
own column and does not stand in for Optiland.

## The design

A galvo scan system: a 4.5 mm beam at 0.85 (primary), 0.94 and 1.10 um, scan lens, beamsplitter cube,
tube lens, 45 degree fold mirror and an ideal 12.5 mm objective (a paraxial surface). Fields 0, 5, 6.5,
7 and 10 degrees. NA about 0.64, so an Airy radius of about 0.8 um. What matters: image height (field of view),
the beams on the back aperture, RMS wavefront and Strehl ratio against field at each wavelength.

## The system

| System | What it is |
|---|---|
| `own_fields` | The file untouched, at its own five fields. The image is flat, so both tools are compared on it |

## The analyses

| # | Zemax result | Files in `own_fields/` | Question it answers | Optiland | RayCrafter |
|---|---|---|---|---|---|
| A1 | Index of each glass, surface positions | `system.json`, `surfaces.csv` | | yes | no |
| A2 | Focal length, f-number, pupils | `fields.csv` | Paraxial engine after the fold (issue 2) | yes | EFL, f-number |
| B1 | 331 rays per field, with OPD, each wavelength | `rays_at_image*.csv` | Ray by ray; OPD through the ideal lens (issues 1, 3) | **main test** | positions |
| B2 | Rays on every surface, the back aperture (21) among them | `surfaces.csv` | Beams on the back aperture | yes | **plot** (0.85 um) |
| C1 | RMS spot and RMS wavefront against field, each wavelength | `field_scan_wavelength_*.csv` | The authors' two plots, as numbers | yes | **plot** |
| C2 | Strehl ratio against field; Huygens PSF | `strehl_vs_field*`, `field_*/huygens_psf*` | | yes | **plot** |
| C3 | Distortion, grid distortion, field curvature | `field_curvature_distortion_*`, `grid_distortion*` | Issue 24 | yes | **plot** |
| C4 | MTF | `field_*/fft_mtf*` | raycrafter #169 | yes | **plot** |
| C4b | Huygens MTF (second run, 2026-12-04: window 160 um, step 6.25 cycles/mm, trusted at every field) | `field_*/huygens_mtf*` | evaluation #86: Zemax's FFT MTF assumes the pupil index is linear in the direction cosine, which its rays here (residual 0.07 to 0.09) do not obey; RayCrafter's MTF is compared with this one instead where the grid is fine enough (`huygens_trust.py`; the first run's step was 25 cycles/mm, the second's is 6.25): it differs by 0.047 on the axis to 0.116 at 10 deg (RayCrafter's MTF now conserves energy, raycrafter #236; it was 0.076 and 0.175), and Zemax's own FFT and Huygens MTFs differ by 0.078 to 0.119, so the finer grid did not remove the difference: Zemax's Huygens MTF weights the pupil by the density of rays in direction cosine, which varies 2.7 times across this NA 0.64 tangent-law pupil, where energy gives its square root (review of round 4, log 2026-12-04; raycrafter #236). The gap is smaller than fold_SMOD45's (0.146) because this file has Gaussian pupil apodization (factor 1), which dims the rim, not because of the pixel; the FFT difference stays in the note | no | **plot** |
| C5 | Wavefront map, Zernikes, ray and OPD fans | `field_*/` | | yes | ray fan |
| C6 | RMS spot against focus, +/-0.02 mm | `rms_spot_vs_focus*` | | yes | **plot** |
| C7 | Seidel coefficients | `seidel.txt` | | yes | no |

`field_scan.csv` and the field folders are at 0.85 um.

## Known beforehand

- The file was saved by OpticStudio 2026 R1 and the Zemax PC has 2024 R1.03. An older version may refuse
  it or read it differently: `status` in `system.json` and the semi-diameters stored in the file tell.
- Optiland's wavefront through an ideal lens is wrong off axis (issue 3); RayCrafter corrects for it.
- The numbers read off the authors' plots stay in `Authors_reference_output/`; exact ones replace
  them in the verdicts.

## Where Zemax's two MTFs weight the pupil differently

Zemax's FFT MTF weights the pupil evenly in direction cosine and its Huygens MTF by the density of rays in direction cosine, where energy conservation (RayCrafter's MTF, raycrafter #236) gives the square root of that density. Where the two Zemax MTFs differ by more than twice the fail limit and that density varies by more than 1.3 times across Zemax's own pupil, a field whose RayCrafter MTF lies between Zemax's two curves is "not comparable" and is not scored (the reasons for each threshold are in `evaluation_tools/pages/tolerances.py`: `MTF_METHODS_APART`, `PUPIL_DENSITY_SPREAD`). All three curves are drawn and the numbers are in the row. A field where RayCrafter is outside the band is scored as before, so a real error is not hidden.

### Run 6 ([raycrafter #176](https://github.com/raycrafter-optical-design/raycrafter/issues/176))

The Huygens MTF is asked for with a `S_1024x1024` pupil and image (the existing run used `S_256x256` and `S_512x512`), the same pixel: the second of the two sizes (fold_SMOD45 uses `S_512x512`) that tell amplitude from sampling on the axis.

## Physical Optics Propagation (evaluation #160)

Zemax's FFT and Huygens MTFs differ here by more than the scale S (0.03), so the MTF rows are
"Zemax unsure". `"pop"` asks `make_zemax_reference.py ... --only pop` to run Zemax's Physical
Optics Propagation (a uniform beam from the entrance pupil to the image) at the fields listed, as
a third method that uses neither shortcut. The irradiance is stored in `pop/` and its MTF is
shown on the page; it is not scored.
