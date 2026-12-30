# Zemax analyses: Thorlabs GBE02-B beam expander (two black boxes)

What Zemax is asked for and why (raycrafter #628). The settings are in `zemax_analyses.json`. A person runs one
command (`evaluation_tools/from_zemax/RUN_ZEMAX.md`, "The beam expanders").

## The design

Thorlabs' file of the GBE02-B ([product page](https://www.thorlabs.com/item/GBE02-B)), `GBE02-B-Zemax-ZAR.zar`,
unchanged. It is not in git: it goes in `vendor/`. Lengths from the first mechanical surface:

| | mm |
|---|---|
| Input mounting plane | 3.0 |
| Input group's box | 9.4 to 11.9, 12.7 mm across |
| Output group's box | 39.84 to 49.14, 22 mm across |
| Output mounting plane, last mechanical surface | 49.02, 52.02 |

The beam is 8.5 mm across (Gaussian), on axis only. There are two configurations, 0.78 and 0.98 um. The second moves
the input group 0.112 mm towards the light; the rest stays where it is. That is the focus ring.

## What it is for

Each group gets a surrogate of its own, so that the gap between them can be changed as the focus ring does. The two
together must then give what Zemax gives through the maker's whole file, in both configurations.

- **The groups** (`box_groups`): the sampler takes one box at a time out of the file, in memory, with a flat stop 2 mm in
  front of it. It first checks that the box alone sends rays where it did in the whole file.
- **The whole file** (`own_fields`): as it is, in each configuration, and in each with "Afocal Image Space" ticked, as the
  light leaves parallel.

## How far it is sampled

| | Beam radius | Angle | Why |
|---|---|---|---|
| Input group | 6.6 mm | 6 degrees | just past its rim (6.35 mm); a beam not quite straight |
| Output group | 11.5 mm | 18 degrees | just past its rim (11 mm); the input group spreads light to about 11 degrees, and 6 more |

Wavelengths: 0.62 to 1.07 um. The coating is for 0.65 to 1.05; a HeNe laser and 1.064 um are included.

## Expected, written before the run

| | Expected | Why |
|---|---|---|
| Magnification, 0.78 um | 1.98 (within 0.02) | the file's saved beam: 8.42 mm in radius at the image, for 4.25 in |
| Magnification, 0.98 um | the same within 0.01 | the gap changes by 0.11 mm of about 33 |
| Marginal ray's angle behind it | under 0.1 mrad, both configurations | the maker set the gap for each |
| RMS wavefront, 0.78 um | under 0.07 waves | sold as diffraction limited; not known for this file |
| Own beam | all passes | 4.25 mm in a 6.35 mm lens |

## What counts as a pass

1. **The session:** all five steps say `worked`, and `run.json` has no failed step.
2. **The fit**, for each group: `fit_blackbox.py` ends with `FIT PASS`: 0.1 um at the image and 0.01 waves in the path
   (evaluation #33). If it fails only near the edge, the rays beyond a smaller angle are left out and it is fitted
   again; that needs no Zemax.
3. **The two together**, in each configuration, against Zemax's rays of the whole file: ray heights within 1e-4 mm,
   directions within 1e-6, RMS wavefront within 0.01 waves, and no ray wrongly passed or blocked.

A row above that is outside its range is a finding to explain, not a failure.

## Left out, and why

- **Fields off the axis** in the whole file: it has none. The groups are checked at angles of their own.
- **Transmission** is only probed: Zemax may not model the loss in a black box.
