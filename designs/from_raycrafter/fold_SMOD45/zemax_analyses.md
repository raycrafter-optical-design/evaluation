# Zemax analyses: SMOD4.5 folded, exported by RayCrafter

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

SMOD4.5 imported into RayCrafter with its fold mirror and exported again: five angles at 850 nm. The ideal objective is widened to 50 mm.

## What is tested ([raycrafter #159](https://github.com/raycrafter-optical-design/raycrafter/issues/159))

A folded Zemax file read and written again by RayCrafter. The design as authored is on the SMOD4.5 page.

## Huygens MTF ([evaluation #86](https://github.com/raycrafter-optical-design/evaluation/issues/86))

Zemax's FFT MTF assumes the pupil index is linear in the direction cosine, and in this design Zemax's own rays depart from that by more than 0.005 at some fields (the plane-fit residual of L and M on px and py, `zemax_reference.pupil_mapping_residual`). At those fields RayCrafter's MTF is compared with Zemax's Huygens MTF (`sampling.huygens_mtf`, files `field_*/huygens_mtf.txt` and `huygens_mtf_curves.csv`, no such assumption), at RayCrafter's frequencies, both azimuths, with the usual MTF tolerances. The difference from the FFT MTF stays in the row's note, and so does how far Zemax's own FFT and Huygens MTFs differ from each other. Where the residual is 0.005 or less the FFT MTF is the comparison.
