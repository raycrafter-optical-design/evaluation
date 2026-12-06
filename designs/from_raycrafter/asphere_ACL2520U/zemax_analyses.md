# Zemax analyses: Asphere ACL2520U

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

Thorlabs ACL2520U-A conic condenser, the right way round, under a collimated 18 mm beam at 587.6 nm, 0 and 1 degree, image at RayCrafter's autofocus.

## What is tested ([raycrafter #160](https://github.com/raycrafter-optical-design/raycrafter/issues/160))

RayCrafter's ZMX export of an asphere (it writes the PARM lines itself), and the rays through it traced by both programs.

## Huygens MTF ([evaluation #86](https://github.com/raycrafter-optical-design/evaluation/issues/86))

Zemax's FFT MTF assumes the pupil index is linear in the direction cosine, and in this design Zemax's own rays depart from that by more than 0.005 at some fields (the plane-fit residual of L and M on px and py, `zemax_reference.pupil_mapping_residual`). At those fields RayCrafter's MTF is to be compared with Zemax's Huygens MTF (`sampling.huygens_mtf`, files `field_*/huygens_mtf.txt` and `huygens_mtf_curves.csv`, no such assumption), at RayCrafter's frequencies, both azimuths, with the usual MTF tolerances; the difference from the FFT MTF and how far Zemax's own two MTFs differ stay in the row's note.

A Huygens MTF is the transform of a PSF on a window of `image samples x pixel`, with a value every 1/window cycles/mm. The first run used the PSF's 128 x 128 samples, a window of 30 to 46 um and a step of 22 to 32 cycles/mm, too coarse and (for the aspheres at 1 deg) smaller than the spot: `from_zemax/huygens_trust.py` does not trust such a run (step over 10 cycles/mm, or window under twice the spot), and the MTF row then keeps the rule it has without a Huygens MTF (Partial where the FFT difference fails and the pupil mapping is uneven): the first run was not trusted. `huygens_mtf_pupil` (`S_512x512` from run 6; the existing run `S_256x256`) and `huygens_mtf_image` (`S_512x512`) give the MTF its own sampling, so the Huygens PSF and Strehl ratio are unchanged; with the pixel of Nyquist at `mtf_max_per_mm` the window is 124 to 183 um and the step 5.5 to 8 cycles/mm. Second run (2026-12-04, Zemax run 5): window 159 um, step 6.3 cycles/mm, 2.9 times the 55 um spot at 1 deg, trusted. RayCrafter differs from the Huygens MTF by 0.014 (0 deg) and 0.086 (1 deg): the row Fails at 1 deg. The first, untrusted run gave 0.019 and 0.178. Where the residual is 0.005 or less the FFT MTF is the comparison.

## Where Zemax's two MTFs weight the pupil differently

Zemax's FFT MTF weights the pupil evenly in direction cosine and its Huygens MTF by the density of rays in direction cosine, where energy conservation (RayCrafter's MTF, raycrafter #236) gives the square root of that density. Where the two Zemax MTFs differ by more than twice the fail limit and that density varies by more than 1.3 times across Zemax's own pupil, a field whose RayCrafter MTF lies between Zemax's two curves is "not comparable" and is not scored (the reasons for each threshold are in `evaluation_tools/pages/tolerances.py`: `MTF_METHODS_APART`, `PUPIL_DENSITY_SPREAD`). All three curves are drawn and the numbers are in the row. A field where RayCrafter is outside the band is scored as before, so a real error is not hidden.

### Run 6 ([raycrafter #176](https://github.com/raycrafter-optical-design/raycrafter/issues/176))

The Huygens MTF is asked for with a `S_512x512` pupil (the existing run used `S_256x256`), and with Zemax's Geometric MTF (`geometric_mtf`, files `field_*/geometric_mtf*`), to see whether the 1 degree gap, where Strehl is 0.009, is in the Huygens method or in RayCrafter.

## Physical Optics Propagation (evaluation #160)

Zemax's FFT and Huygens MTFs differ here by more than the scale S (0.03), so the MTF rows are
"Zemax unsure". `"pop"` asks `make_zemax_reference.py ... --only pop` to run Zemax's Physical
Optics Propagation (a uniform beam from the entrance pupil to the image) at the fields listed, as
a third method that uses neither shortcut. The irradiance is stored in `pop/` and its MTF is
shown on the page; it is not scored.
