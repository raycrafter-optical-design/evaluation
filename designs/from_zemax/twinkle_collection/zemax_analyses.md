# Zemax analyses: TWINKLE collection optics

What Zemax is asked for, why, and which tool each result tests. The settings are in
`zemax_analyses.json`. A person runs `evaluation_tools/from_zemax/make_zemax_reference.py`, which
writes `Zemax_reference_output/`. Optiland is tested on its own; RayCrafter (its `dev` branch) has its
own column and does not stand in for Optiland.

## The design

Light collection, not imaging: an 18.4 mm beam at 0.546 um, a fold mirror, two lenses, a dichroic used
as a second fold mirror, a filter, an aspheric condenser and a 2.5 mm radius detector aperture. Fields
from -10 to 12 degrees. The spot is millimetres wide and the Strehl ratio about 0.003, so what matters
is **how much light gets through, what blocks the rest, and where it lands**.

## The system

| System | What it is |
|---|---|
| `own_fields` | The file untouched, at its own eight fields |

## The analyses

| # | Zemax result | Files in `own_fields/` | Question it answers | Optiland | RayCrafter |
|---|---|---|---|---|---|
| A1 | Index of each glass | `system.json` | N-BK7 and B270 | yes | yes |
| A2 | Position and orientation of each surface, how far rays reach | `surfaces.csv` | Two folds in different planes; the asphere | yes | reach only |
| B1 | 1261 rays per field at the detector, and the surface that blocks each | `rays_at_image.csv` | Ray by ray: same place, same rays blocked, by the same surface | **main test** | share blocked |
| B2 | Relative illumination, 0 to 12 degrees | `relative_illumination*` | The authors' plot, as numbers | yes | **plot** (vignetting) |
| B3 | Chief ray, RMS spot | `fields.csv`, `field_scan.csv`, `field_*/spot.txt` | | yes | yes |
| B4 | Ray fans | `field_*/ray_fan*` | Through the asphere | yes | **plot** |
| B5 | RMS spot against focus | `rms_spot_vs_focus*` | | yes | **plot** |
| C1 | Seidel coefficients | `seidel.txt` | Third order, with the asphere | yes | no |

`vignetteCode` in `rays_at_image.csv` is the number of the surface that blocks the ray (0: none).
Zemax's RMS operands may count blocked rays, so spots are compared from the rays that get through.

## Left out, and why

Wavefront, Zernikes, MTF, PSF, Strehl, field curvature and distortion: there is no image to speak of.

## Known beforehand

- RayCrafter `dev` loads the file without its two apertures in air (surfaces 1 and 16). Surface 16 is the detector
  aperture, so its vignetting will differ for that reason alone (raycrafter #22).
- If Zemax has no B270 the script stops before analysing anything.

## Wavefront maps: retired (2026-12-23)

`wavefront_map` was asked for on 2026-12-04 and is back in `sampling.skip`: a collection optic forms no image, and its
wavefront (300 to 940 waves) means nothing (Rob: "we don't measure wavefront. We measure collection and footprint
size"; evaluation #225, WP3d). The maps of the run already made stay in `Zemax_reference_output/`; no row reads them,
at any date (`progress/retired.json`). A step only added to `skip` makes the design pending for nothing.

## Collection and footprint size (evaluation #225, WP3d)

What the design is scored on instead, all from the run already made (no new step; `from_zemax/collection.py`):

| Row | Zemax's numbers | Optiland | RayCrafter |
|---|---|---|---|
| Share of the light that gets through | `rays_at_image.csv` and `surfaces.csv`: the share of the 1261 launched rays of each field that reach the detector, its own aperture counted | the same rays | its vignetting analysis, against the range Zemax's rings allow (as before) |
| Footprint on the detector, every field | `rays_at_image.csv`: the largest distance from the axis and the x and y widths of the rays that reach the image plane | its rays at the same pupil points | its rays at the same pupil points |
| Footprint on the surfaces that matter | `surfaces.csv`: the largest ray radius on surfaces 5, 8, 12, 14 and 16 (`design.json`, `collection`), at the fields where Zemax stops no ray | its row "Largest ray radius on every surface" (every surface, every field) | `Bench.footprint_diagram` |
