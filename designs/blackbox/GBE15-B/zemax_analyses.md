# Zemax analyses: Thorlabs GBE15-B beam expander (two black boxes)

What Zemax is asked for and why (raycrafter #628). It is the GBE02-B's plan
([its page](../GBE02-B/zemax_analyses.md) has the reasons), for another magnification or coating. A person runs one
command for all the expanders (`evaluation_tools/from_zemax/RUN_ZEMAX.md`, "The beam expanders").

## The design

Thorlabs' file of the GBE15-B ([product page](https://www.thorlabs.com/item/GBE15-B)), `GBE15-B-Zemax-ZAR.zar`,
unchanged. It is not in git: it goes in `vendor/`. Lengths from the first mechanical surface:

| | mm |
|---|---|
| Input mounting plane | 3.0 |
| Input group's box | 10.77 to 12.37, 8 mm across |
| Output group's box | 187.40 to 199.10, 46.5 mm across |
| Output mounting plane, last mechanical surface | 198.90, 202.00 |

The beam is 2.5 mm across, on axis only. There are 2 configurations, 0.78 and 0.98 um. The focus ring moves the
input group towards the light from where it is at 0.78 um: 0.667 mm at 0.98 um.

## How far it is sampled

| | Beam radius | Angle |
|---|---|---|
| Input group | 4.25 mm (its rim: 4) | 6 degrees |
| Output group | 23.7 mm (its rim: 23.25) | 10 degrees |

Wavelengths: 0.62 to 1.07 um (coated for 650 to 1050 nm). The numbers are in `evaluation_tools/blackbox/beam_expanders.py`.

## Expected, written before the run

| | Expected | Why |
|---|---|---|
| Magnification, 0.98 um | 15 (within 1 %) | the file's saved beam: 18.78 mm in radius at the image, for 1.25 in |
| Marginal ray's angle behind it | under 0.1 mrad, each configuration | the maker set the gap for each |
| RMS wavefront | under 0.07 waves | sold as diffraction limited; not known for this file |
| Own beam | all passes | 1.25 mm in a 4 mm lens |

## What counts as a pass

1. **The session:** each step says `worked`, and `run.json` has no failed step.
2. **The fit**, for each group: `fit_blackbox.py` ends with `FIT PASS`: 0.1 um at the image and 0.01 waves in the path
   (evaluation #33).
3. **The two together**, in each configuration, against Zemax's rays of the whole file: ray heights within 1e-4 mm,
   directions within 1e-6, RMS wavefront within 0.01 waves, and no ray wrongly passed or blocked.

A row above that is outside its range is a finding to explain, not a failure.
