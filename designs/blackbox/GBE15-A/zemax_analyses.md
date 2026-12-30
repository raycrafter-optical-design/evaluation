# Zemax analyses: Thorlabs GBE15-A beam expander (two black boxes)

What Zemax is asked for and why (raycrafter #628). It is the GBE02-B's plan
([its page](../GBE02-B/zemax_analyses.md) has the reasons), for another magnification or coating. A person runs one
command for all the expanders (`evaluation_tools/from_zemax/RUN_ZEMAX.md`, "The beam expanders").

## The design

Thorlabs' file of the GBE15-A ([product page](https://www.thorlabs.com/item/GBE15-A)), `GBE15-A-Zemax-ZAR.zar`,
unchanged. It is not in git: it goes in `vendor/`. Lengths from the first mechanical surface:

| | mm |
|---|---|
| Input mounting plane | 3.0 |
| Input group's box | 12.13 to 13.73, 8 mm across |
| Output group's box | 187.41 to 199.11, 46.5 mm across |
| Output mounting plane, last mechanical surface | 198.91, 202.01 |

The beam is 2.5 mm across, on axis only. There are 3 configurations, 0.405, 0.543 and 0.633 um. The focus ring moves the
input group towards the light from where it is at 0.543 um: 0.279 mm at 0.405 um, 0.229 mm at 0.633 um.

## How far it is sampled

| | Beam radius | Angle |
|---|---|---|
| Input group | 4.25 mm (its rim: 4) | 6 degrees |
| Output group | 23.7 mm (its rim: 23.25) | 10 degrees |

Wavelengths: 0.39 to 0.67 um (coated for 400 to 650 nm). The numbers are in `evaluation_tools/blackbox/beam_expanders.py`.

## Expected, written before the run

| | Expected | Why |
|---|---|---|
| Magnification, 0.543 um | 15.2 (within 1 %) | the file's saved beam: 19.04 mm in radius at the image, for 1.25 in |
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
