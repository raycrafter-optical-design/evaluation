# Zemax analyses: TWINKLE excitation path

What Zemax is asked for, why, and which tool each result tests. The settings are in
`zemax_analyses.json`. A person runs `evaluation_tools/from_zemax/make_zemax_reference.py`, which
writes `Zemax_reference_output/`. Optiland is tested on its own; RayCrafter (its `dev` branch) has its
own column and does not stand in for Optiland.

## The design

The whole two-photon excitation path at 0.92 um: a galvo, the scan lens, three fold mirrors, the tube
lens, a tilted dichroic plate in transmission, and an ideal objective (a paraxial surface, f = 7.2 mm).
22 configurations turn the galvo from -10 to +10 degrees (-4 appears twice, -3 not at all; +3 is also
configuration 1). The authors judged it by the two-photon PSF and by where its focus is at each angle.

## The system

| System | What it is |
|---|---|
| `as_authored` | The file untouched, at every galvo angle |

No field sweep: the tilted plate breaks the symmetry, so fields could not stand in for the galvo.

## The analyses

| # | Zemax result | Files in `as_authored/` | Question it answers | Optiland | RayCrafter |
|---|---|---|---|---|---|
| A1 | Index of each glass, what the configurations drive | `system.json` | | yes | no |
| A2 | Position and orientation of each surface | `surfaces.csv` | Galvo, three folds, tilted plate (issues 5 to 7) | yes | no |
| B1 | Chief ray at the image: position, direction, path | `configurations.csv` | Scan position and linearity | **main test** | yes (as authored) |
| B2 | 331 rays with OPD | `rays_at_image.csv` | Ray by ray; OPD is refused by Optiland (issue 8) | positions | no |
| B3 | How far rays reach on each surface, the back aperture (36) among them | `surfaces.csv` | Against the authors' stored values too | yes | no |
| C1 | RMS spot and RMS wavefront against galvo angle | `configurations.csv` | | spot | yes |
| C2 | RMS spot and RMS wavefront through focus | `galvo_*/rms_*_vs_focus*` | Focus offset against angle, the authors' first curve | spot | no |
| C3 | Huygens PSF with Strehl ratio | `galvo_*/huygens_psf*` | Squared, the authors' radial width | refused | no |
| C4 | Wavefront map, Zernikes, fans | `galvo_*/` | Where the aberration comes from | refused | no |

The detailed angles are the even ones from -10 to 10 degrees.

Surface 1 has a circular aperture of 1 mm radius, smaller than the 2.195 mm beam: a ray outside it
has `vignetteCode` 1 but is traced on. Comparisons say which rays are counted.

## RayCrafter

`dev` once refused the file (tilted galvo, raycrafter #168; tilted plate, #151). Since #205 to #207 it
loads it, one beam per galvo angle, and is compared with `as_authored` at each angle: chief ray, RMS
spot and RMS wavefront (`configurations.csv`). There is no field sweep: equivalent beams would not do,
because of the plate.

## Left out, and why

- **MTF:** the authors judge the PSF. **Axial width of the PSF:** needs the PSF at many planes; the
  authors' MATLAB did that. It can be added if C2 and C3 do not settle the question.
