# Zemax analyses: Asphere ACL2520U

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Thorlabs ACL2520U-A conic condenser, the right way round, under a collimated 18 mm beam at 587.6 nm, 0 and 1 degree, image at RayCrafter's autofocus.

## What is tested ([raycrafter #160](https://github.com/raycrafter-optical-design/raycrafter/issues/160))

RayCrafter's ZMX export of an asphere (it writes the PARM lines itself), and the rays through it traced by both programs.

## Huygens MTF ([evaluation #86](https://github.com/raycrafter-optical-design/evaluation/issues/86))

Zemax's FFT MTF assumes the pupil index is linear in the direction cosine, and in this design Zemax's own rays depart from that by more than 0.005 at some fields (the plane-fit residual of L and M on px and py, `zemax_reference.pupil_mapping_residual`). At those fields RayCrafter's MTF is compared with Zemax's Huygens MTF (`sampling.huygens_mtf`, files `field_*/huygens_mtf.txt` and `huygens_mtf_curves.csv`, no such assumption), at RayCrafter's frequencies, both azimuths, with the usual MTF tolerances. The difference from the FFT MTF stays in the row's note, and so does how far Zemax's own FFT and Huygens MTFs differ from each other. Where the residual is 0.005 or less the FFT MTF is the comparison.
