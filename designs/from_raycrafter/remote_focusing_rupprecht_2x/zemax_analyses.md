# Zemax analyses: remote_focusing_rupprecht_2x, the mirror at rest and moved

What Zemax is asked for and why, for this design and `remote_focusing_rupprecht_2x_moved_1p00mm`. The settings are in each one's `zemax_analyses.json`. **Zemax was run on 2026-12-28**, after this was written. A person runs `evaluation_tools/from_zemax/run_zemax_session.py` (`RUN_ZEMAX.md` beside it); nothing is set by hand in OpticStudio.

## The design

One of the systems of RayCrafter's instrument "Remote focusing" ([raycrafter #605](https://github.com/raycrafter-optical-design/raycrafter/issues/605)), its other inputs at
their defaults. A 30 mm achromat in front of the mirror and a 2x telescope. The focal lengths are those of Rupprecht, P., Prendergast, A.,
Wyart, C. & Friedrich, R. W., Biomed. Opt. Express 7, 1656 (2016), [doi 10.1364/BOE.7.001656](https://doi.org/10.1364/BOE.7.001656); the lenses are catalogue ones.
A 2.4 mm Gaussian beam at 920 nm goes through a cube, a wave plate and the lenses in front of a small mirror, comes back through all of
them, and goes over two scanners to an Olympus 20x/1.0 W objective from its patent, focused in water. 3 x 3 scan points, each a
configuration; both scanners are at rest in configuration 5.

The moved design has the mirror 1.00 mm nearer the lens in front of it. It is a design of its own because RayCrafter writes a configuration only for
each scan position.

Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.instrument_designs`; `export_zmx` writes the `.zmx`.

## What is tested

Lenses met twice, the second time behind a mirror; a cube met twice; and above all how far the focus moves with the mirror.

## Expected (RayCrafter 1e829f79, written before any run)

**The focus moves 59.1 µm deeper** when the mirror moves by 1.00 mm: the image is 2.04150 mm behind the objective with the mirror at rest and
2.10060 mm moved. Each file has its image at RayCrafter's best focus, so Zemax confirms the shift if `huygens_defocus` puts its own
focus within 0.2 µm of the image in both.

The mirror at rest. Strehl through focus: 0.9592 at the image, 0.7965 at +1 µm, 0.7781 at -1 µm.

| Configuration | Scanners (°) | Chief ray x, y (mm) | RMS spot (µm) | RMS wavefront (waves) | Strehl | Light through |
|---|---|---|---|---|---|---|
| 1 | -2.54, -2.54 | +0.10015, +0.09997 | 0.391 | 0.0927 | 0.7399 | 1.000 |
| 2 | -2.54, +0.00 | +0.10053, +0.00000 | 0.268 | 0.0534 | 0.8999 | 1.000 |
| 3 | -2.54, +2.54 | +0.10015, -0.09997 | 0.391 | 0.0927 | 0.7399 | 1.000 |
| 4 | +0.00, -2.54 | +0.00000, +0.10045 | 0.279 | 0.0537 | 0.8984 | 1.000 |
| 5 | +0.00, +0.00 | +0.00000, +0.00000 | 0.242 | 0.0326 | 0.9592 | 1.000 |
| 6 | +0.00, +2.54 | +0.00000, -0.10045 | 0.279 | 0.0537 | 0.8984 | 1.000 |
| 7 | +2.54, -2.54 | -0.10015, +0.09997 | 0.391 | 0.0927 | 0.7399 | 1.000 |
| 8 | +2.54, +0.00 | -0.10053, +0.00000 | 0.268 | 0.0534 | 0.8999 | 1.000 |
| 9 | +2.54, +2.54 | -0.10015, -0.09997 | 0.391 | 0.0927 | 0.7399 | 1.000 |

The mirror moved. Strehl through focus: 0.5754 at the image, 0.5335 at +1 µm, 0.5406 at -1 µm.

| Configuration | Scanners (°) | Chief ray x, y (mm) | RMS spot (µm) | RMS wavefront (waves) | Strehl | Light through |
|---|---|---|---|---|---|---|
| 1 | -2.54, -2.54 | +0.09649, +0.10248 | 2.390 | 0.5769 | 0.2557 | 1.000 |
| 2 | -2.54, +0.00 | +0.09714, +0.00000 | 1.866 | 0.4168 | 0.4135 | 1.000 |
| 3 | -2.54, +2.54 | +0.09649, -0.10249 | 2.390 | 0.5769 | 0.2557 | 1.000 |
| 4 | +0.00, -2.54 | +0.00000, +0.10325 | 1.636 | 0.3594 | 0.4219 | 1.000 |
| 5 | +0.00, +0.00 | +0.00000, +0.00000 | 1.233 | 0.2189 | 0.5754 | 1.000 |
| 6 | +0.00, +2.54 | +0.00000, -0.10326 | 1.636 | 0.3595 | 0.4220 | 1.000 |
| 7 | +2.54, -2.54 | -0.09650, +0.10248 | 2.388 | 0.5766 | 0.2558 | 1.000 |
| 8 | +2.54, +0.00 | -0.09716, +0.00000 | 1.864 | 0.4164 | 0.4136 | 1.000 |
| 9 | +2.54, +2.54 | -0.09650, -0.10249 | 2.388 | 0.5766 | 0.2558 | 1.000 |

Every glass is inside the range of its formula at 0.92 µm, so the indices should agree. If one does not, `instrument_check.py` traces the file with
Zemax's own indices, and says whether that explains the rest.

## Asked for

- `as_exported`, in every configuration: the ordinary run (chief ray, spot, wavefront, Huygens PSF, MTF). Huygens pixels are 0.05 µm.
  The Huygens MTF is asked for beside the FFT one, whose frequency scale is wrong behind two scanners (evaluation #303).
- `index_wavelengths_um`: the index of every glass at 0.5876, 0.7 and 0.92 µm.
- `huygens_defocus`, scanners at rest: the PSF at the image and either side of it, which says where Zemax has the focus; summed over the exit
  pupil's sphere (`auto`) and over a plane (`planar`).

**The beam.** RayCrafter writes the 2.4 mm (1/e²) Gaussian as a 3.6 mm entrance pupil with Zemax's Gaussian apodization, factor 2.25:
intensity exp(-2 x 2.25 r²) at r of the pupil's radius, so 1/e² at 1.2 mm. `as_exported.apodization` makes the run check that Zemax read
that type and factor, and warn if not.

**Not compared:** the light lost and the polarisation. The file has no coatings, and does not hold how the cube shares the light or what the wave plate does. RayCrafter's two-photon numbers are not
compared either: Zemax has none.

## Pass

`instrument_check.py` compares Zemax with `predictions.json`: chief rays within 0.1 µm, Strehl ratios within 0.01 (the site's own limit), the
focus within 0.2 µm, indices within 1e-6. We expect far less for the chief rays and the indices, and up to about 0.005 for the Strehl
ratios: that is how far the plain trace below is from RayCrafter. Zemax gives the highest of its pixels, which lies up to 0.003 under the
peak between them. The page's other rows have the site's usual limits.

## Checked without Zemax

The exported file was traced by `zmx_plain_trace.py`, which uses neither RayCrafter nor Optiland, and the Strehl ratios summed from its rays. Its
chief rays, Strehl ratios and focus pass the same limits; the largest Strehl difference in the seven designs is 0.004. It takes RayCrafter's
indices, so it says nothing about the glasses, and it is not a Zemax result.

## Result (Zemax run of 2026-12-28)

No step failed. Every number is inside the limits above (`instrument_check.py`; the page shows the main ones):

| | Predicted | Zemax |
|---|---|---|
| Focus behind the objective, mirror at rest | 2.04153 mm | 2.04153 mm |
| Focus behind the objective, mirror moved | 2.10055 mm | 2.10058 mm |
| So the focus moves deeper by | 59.02 µm | 59.05 µm |
| Strehl ratio, scanners at rest, mirror at rest | 0.9592 | 0.9600 |
| Strehl ratio, the scan position that differs most, mirror at rest | 0.7399 | 0.7420 |
| Where the light lands, the scan position that differs most, mirror at rest | 0.10015 mm | 0.10015 mm |
| Refractive index, the medium that differs most, mirror at rest | 1.3266789 | 1.3266790 |
| Strehl ratio, scanners at rest, mirror moved | 0.5754 | 0.5778 |
| Strehl ratio, the scan position that differs most, mirror moved | 0.4219 | 0.4286 |
| Where the light lands, the scan position that differs most, mirror moved | 0.09649 mm | 0.09649 mm |

**Strehl ratios.** Some differ by more than the 0.005 expected, by up to 0.0078 in the six designs (Rupprecht, mirror moved, +1 µm), inside the limit of 0.01.
RayCrafter sums the light from the exit pupil of the fast scanner, 2 mm from the focus; Zemax's exit pupil is at infinity, and it counts every ray the same. Summed that
way RayCrafter comes nearer where the difference was above 0.005, but up to 0.0043 is left (the same objective twice, mirror moved, +1 µm). **The cause of what is left is not known.**

The page's rows that are not a full match are the ray slopes and, for Rupprecht with the mirror moved, the RMS wavefront. `instrument_causes.py` puts the cause of
each to a test, and the Strehl ratios that differ most, over the scan positions and through focus; its numbers are in `raycrafter_analysis/causes_check.json`.
