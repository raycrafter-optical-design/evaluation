# Zemax analyses: TWINKLE scan lens (alone)

What Zemax is asked for, why, and which tool each result tests. The settings are in
`zemax_analyses.json`. A person runs `evaluation_tools/from_zemax/make_zemax_reference.py`
(`RUN_ZEMAX.md` beside it), which writes `Zemax_reference_output/`.

## The design

A collimated 4.39 mm beam at 0.92 um, a galvo mirror at 45 degrees, then four lenses (KPC070AR.16, LB1199-B, two AC508-200-B) with a focal length
of about 99 mm (f/22.6, so an Airy radius of about 25 um) and a curved image surface (radius 113 mm).
The 18 configurations turn the galvo from -8 to +8 degrees (+7 appears twice), which turns the beam
by about 11.2 degrees. Its merit function is the RMS wavefront over the configurations 0 to 4 and 8
degrees, so wavefront, scan linearity and field curvature are what matter.

## The four systems

| System | What it is | Why |
|---|---|---|
| `as_authored` | The file untouched, in each of its 18 configurations | Tests reading the file: tilted mirror, pickups, configurations |
| `as_authored_flat_image` | The same with a flat image surface | A check apart from the curve |
| `field_sweep` | Galvo straight; the beam tilted by Zemax fields (0, 2.75, 5.5, 8.25 and 11 degrees in y) instead | The file has one field, on axis, so Zemax's field analyses have nothing to scan |
| `field_sweep_flat_image` | The same with a flat image surface | A check apart from the curve |

To make a field sweep, the configuration with the galvo at 0 degrees is kept, surface 1 is moved
onto the galvo (thickness 20 to 0 mm) and made the stop. The beam is collimated there, so on axis
the light is unchanged. Zemax saves each as `system.zmx`, and **all three programs use that file**.

A field sweep is not the galvo scan. A mirror at 45 degrees turned by an angle t about this axis
turns the beam by about 1.41 t in y and slightly in x (`as_authored` shows both), and a field turns
it in y only. Compare each system only with itself.

## The galvo in RayCrafter

RayCrafter has a scan mirror, but it turns in the plane of the fold (the beam by twice the turn), and
its ZMX import refuses a tilted galvo (raycrafter #168). This galvo turns about the other axis:
turned by t, the beam leaves at acos(cos^2 t) to the axis. Everything after the galvo is rotationally
symmetric, so for `as_authored_flat_image` RayCrafter is given ordinary beams, pivoting at the galvo,
at that angle. Distances from the axis, spots and wavefronts are then compared; not x and y apart.

## Who is tested

- **Optiland**: first and on its own, with scripts that import only Optiland (and our patches in
  `load_system.py`). Every number it can compute is compared with Zemax.
- **RayCrafter**: in its own column, for what a user sees: the numbers and **plots of its window**,
  on the two flat-image systems. It is RayCrafter's **`dev` branch**, not the release on PyPI (0.0.7
  has no fold mirrors, so cannot import these files); each result records the commit. It does not stand in for Optiland in Optiland's column: where
  Optiland cannot do something, its cell says so.

| # | Zemax result | Files | Question it answers | Optiland | RayCrafter |
|---|---|---|---|---|---|
| **A** | **Was the file read correctly?** | `as_authored/` | | | |
| A1 | Refractive index of each glass | `system.json` | Same glass data? BK7 and N-BK7 both occur. | yes | yes |
| A2 | Radii, thicknesses, stop, apertures | `system.json`, `prescription.txt` | Same prescription? | yes | yes |
| A3 | What the configurations drive | `system.json` | Is it the galvo tilt, as `zemax_text.py` assumes? | our patch | no |
| A4 | Position and orientation of each surface | `surfaces.csv` | Same folded layout? | yes | galvo at 0 only |
| **B** | **Does it trace the same rays?** | `as_authored/` | | | |
| B1 | Chief ray at the image: position, direction, path | `configurations.csv` | Scan position, linearity and direction against galvo angle | **main test** | height (equivalent beam) |
| B2 | 331 rays at the image, each with its OPD | `rays_at_image.csv` | Ray by ray, so no sampling differences | positions; not OPD (issue 8) | no |
| B3 | How far rays reach on each surface; semi-diameters | `surfaces.csv` | Clearances; settles the odd stored value of surface 4 | yes | no |
| B4 | RMS spot radius (about centroid, about chief ray) | `configurations.csv`, `galvo_*/spot.txt` | Geometric quality against galvo angle | yes | equivalent beam |
| B5 | RMS wavefront, wavefront map, Zernikes, Huygens PSF, MTF | `configurations.csv`, `galvo_*/` | Diffraction quality against galvo angle | galvo at 0 only (issue 8) | wavefront, PSF (equivalent beam) |
| **C** | **First order** | `field_sweep*/fields.csv` | | | |
| C1 | EFL, f-numbers, pupils | | Paraxial engine after a mirror | yes | EFL, f-number |
| **D** | **Aberrations against field** | `field_sweep*/` | | | |
| D1 | Chief ray and 331 rays with OPD, each field | `fields.csv`, `rays_at_image.csv` | Ray by ray, with OPD this time | yes | spot positions |
| D2 | Spot diagram and RMS spot radius against field | `field_scan.csv`, `spot.txt`, `rms_spot_vs_field*` | | yes | **plot** |
| D3 | RMS wavefront and Strehl ratio against field | `field_scan.csv`, `rms_wavefront_vs_field*`, `strehl_vs_field*` | Zemax removes tilt ("centroid"); both references are kept | yes | **plot** |
| D4 | Field curvature, tangential and sagittal | `field_curvature_distortion_*` | | yes | **plot** |
| D5 | Distortion, f-tan and f-theta; grid distortion | `field_curvature_distortion_*`, `grid_distortion*` | Scan linearity of the lens | yes | **plot** |
| D6 | Ray fans and OPD fans | `field_*/ray_fan*`, `opd_fan*` | | yes | **plot** (ray fan) |
| D7 | Wavefront map, 37 standard Zernikes | `field_*/` | Where a wavefront difference comes from | yes | no |
| D8 | FFT MTF, to 50 cycles/mm | `field_*/fft_mtf*` | | yes | **plot** |
| D9 | Huygens PSF with Strehl ratio | `field_*/huygens_psf*` | | yes | **plot** (its own PSF) |
| D10 | RMS spot against focus, +/-3 mm | `rms_spot_vs_focus*` | Best focus of each field | yes | **plot** |
| D11 | Seidel coefficients | `seidel.txt` | Third-order theory after a mirror | yes | no |

"Yes" means we expect the tool to give it, not that it is right. Tried on 2026-12-01 on our own edit of
this file: Optiland ran C1, D2, D3 (at three fields), D4, D5, D7 (on axis), D8 and D11; RayCrafter ran
D3, D4 and its PSF, and loaded the file. The rest of the "yes" cells are untried.

## Plots to make

1. Scan: chief-ray position and its departure from a straight line, against galvo angle (B1).
2. RMS spot and RMS wavefront against galvo angle (B4, B5).
3. Ray-by-ray difference from Zemax at the image, worst ray against angle (B2, D1).
4. Spot diagrams at 0, 4, -4, 8 and -8 degrees, Zemax and tool side by side (B4).
5. RMS spot, RMS wavefront and Strehl against field (D2, D3).
6. Field curvature and distortion (D4, D5).
7. MTF and PSF cross-sections at three fields (D8, D9).
8. RMS spot against focus (D10).

The Optiland plots are drawn here from its numbers. The RayCrafter ones are RayCrafter's own plots,
with Zemax's curve drawn over them, so that what is checked is what its window shows.

## Suggested tolerances (to settle when the Zemax numbers are in)

| Quantity | Match | Partial |
|---|---|---|
| Index of refraction | 1e-6 | 1e-4 |
| Surface positions | 1e-9 mm | 1e-6 mm |
| Ray positions at the image | 1e-6 mm | 1e-3 mm |
| EFL, pupils | 1e-6 of the value | 0.1 % |
| RMS spot from the same rays | 0.1 % | 2 % |
| RMS wavefront | 0.001 waves | 0.01 waves |
| Strehl ratio, MTF | 0.005 | 0.02 |
| Field curvature | 0.01 mm | 0.1 mm |
| Distortion | 0.005 percentage points | 0.05 |

## Left out, and why

- **Chromatic analyses:** the file has one wavelength, 0.92 um.
- **Zemax's own field plots on `as_authored`:** one field on axis, so they would be empty.
- **Coatings and transmission:** depend on coating files that may not be on the Zemax PC.
- **Relative illumination:** the beam fills a small part of the lenses. Vignetted rays are counted (B3).
- **Two-photon PSF:** belongs to the whole excitation path.

## Results

`optiland_analysis/zemax_comparison.json` and `raycrafter_analysis/zemax_comparison.json`, with the
plots in their `figs/`.

## The stop moved onto the galvo ([evaluation #269](https://github.com/raycrafter-optical-design/evaluation/issues/269))

Not part of the reference run: `stop_on_galvo` is added to the run that exists, with
`--only stop_on_galvo twinkle_scan_lens` (written to `Zemax_reference_output/stop_on_galvo/as_authored_flat_image/`,
laid out as `as_authored_flat_image`). The file as authored with a flat image, every configuration, after the stop is
moved from surface 16 (behind the lenses) to surface 4 (the galvo mirror) through Zemax, read back (`moved_stop.json`),
then Zemax's own status and a trace of five rays checked: the bench's equivalent beams use the galvo as the stop, and
the reference sphere of the wavefront is taken about the stop's image.

Prediction (RMS wavefront, `configurations.csv`: `rms_wavefront_centroid_waves` and `..._chief_waves`) at galvo 0, 1, ...,
8 degrees: **0.073021, 0.073660, 0.075593, 0.078852, 0.083476, 0.089496, 0.096926, 0.105765, 0.116024 waves.** If Zemax
gives these to 1e-5, the Partial row of #269 is the reference sphere's stop, and matches like for like; if not, that
finding is wrong.

**Run 2026-12-24 20:32 (no failed step; `moved_stop.json`: surface 16 to 4).** Zemax's RMS wavefront (about the centroid), galvo 0 to 8 degrees, against the prediction (RayCrafter's equivalent beams) and the run with the file's stop:

| galvo (degrees) | file's stop (surface 16) | stop on the galvo | predicted | Zemax - predicted |
|---|---|---|---|---|
| 0 | 0.072302 | 0.073021 | 0.073021 | -4.6e-7 |
| 1 | 0.072930 | 0.073661 | 0.073660 | +1.3e-6 |
| 2 | 0.074826 | 0.075596 | 0.075593 | +3.5e-6 |
| 3 | 0.078017 | 0.078860 | 0.078852 | +7.9e-6 |
| 4 | 0.082537 | 0.083492 | 0.083476 | +1.6e-5 |
| 5 | 0.088407 | 0.089526 | 0.089496 | +3.0e-5 |
| 6 | 0.095626 | 0.096979 | 0.096926 | +5.3e-5 |
| 7 | 0.104179 | 0.105853 | 0.105765 | +8.8e-5 |
| 8 | 0.114059 | 0.116196 | 0.116024 | +1.7e-4 |

Against RayCrafter's own numbers (the comparison's) the difference is 3.5e-11 waves on the axis and 1.7e-4 at 8 degrees (0.0020 with the file's stop, the Partial row). **The prediction holds to 1e-5 up to 3 degrees and to 1.7e-4
(0.15 %) at 8 degrees:** the reference sphere's stop is the cause of nearly all of the row's 0.0020 (91 % at 8 degrees), and the rest grows with the angle. This is a different system (the file's stop is on surface 16), so the Partial row
(file as authored) is not rescored on it; whether to show it as a definition is the operator's decision (evaluation #269).

**Since 2026-12-25** (the operator's decision on evaluation #269): the page compares RayCrafter's equivalent beams with this run in a row of its own ("Galvo scan, Zemax's stop moved to the galvo: RMS wavefront", a match), and the row against the file as authored is shown as a different definition, not scored (`pages/definitions.galvo_wavefront`).
