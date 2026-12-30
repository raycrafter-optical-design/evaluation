# Zemax analyses: Thorlabs GBE03-C beam expander (two black boxes)

What Zemax is asked for and why (raycrafter #628). It is the GBE02-B's plan
([its page](../GBE02-B/zemax_analyses.md) has the reasons), for another magnification or coating. A person runs one
command for all the expanders (`evaluation_tools/from_zemax/RUN_ZEMAX.md`, "The beam expanders").

## The design

Thorlabs' file of the GBE03-C ([product page](https://www.thorlabs.com/item/GBE03-C)), `GBE03-C-Zemax-ZAR.zar`,
unchanged. It is not in git: it goes in `vendor/`. Lengths from the first mechanical surface:

| | mm |
|---|---|
| Input mounting plane | 3.0 |
| Input group's box | 7.79 to 10.29, 12.7 mm across |
| Output group's box | 70.20 to 83.25, 38 mm across |
| Output mounting plane, last mechanical surface | 82.00, 85.50 |

The beam is 9 mm across, on axis only. There are 3 configurations, 1.064, 1.31 and 1.55 um. The focus ring moves the
input group towards the light from where it is at 1.064 um: 0.345 mm at 1.31 um, 0.748 mm at 1.55 um.

## How far it is sampled

| | Beam radius | Angle |
|---|---|---|
| Input group | 6.6 mm (its rim: 6.35) | 6 degrees |
| Output group | 19.8 mm (its rim: 19) | 18 degrees |

Wavelengths: 1.02 to 1.68 um (coated for 1050 to 1650 nm). The numbers are in `evaluation_tools/blackbox/beam_expanders.py`.

## Expected, written before the run

| | Expected | Why |
|---|---|---|
| Magnification, 1.55 um | 2.98 (within 1 %) | the file's saved beam: 13.4 mm in radius at the image, for 4.5 in |
| Marginal ray's angle behind it | under 0.1 mrad, each configuration | the maker set the gap for each |
| RMS wavefront | under 0.07 waves | sold as diffraction limited; not known for this file |
| Own beam | all passes | 4.5 mm in a 6.35 mm lens |

## What counts as a pass

1. **The session:** each step says `worked`, and `run.json` has no failed step.
2. **The fit**, for each group: `fit_blackbox.py` ends with `FIT PASS`: 0.1 um at the image and 0.01 waves in the path
   (evaluation #33).
3. **The two together**, in each configuration, against Zemax's rays of the whole file: ray heights within 1e-4 mm,
   directions within 1e-6, RMS wavefront within 0.01 waves, and no ray wrongly passed or blocked.

A row above that is outside its range is a finding to explain, not a failure.
