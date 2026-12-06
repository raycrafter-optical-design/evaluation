# Zemax analyses: SMOD4.5 folded, exported by RayCrafter

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

SMOD4.5 imported into RayCrafter with its fold mirror and exported again: five angles at 850 nm. The ideal objective is widened to 50 mm.

## What is tested ([raycrafter #159](https://github.com/raycrafter-optical-design/raycrafter/issues/159))

A folded Zemax file read and written again by RayCrafter. The design as authored is on the SMOD4.5 page.

## Huygens MTF ([evaluation #86](https://github.com/raycrafter-optical-design/evaluation/issues/86))

Zemax's FFT MTF assumes the pupil index is linear in the direction cosine, and in this design Zemax's own rays depart from that by more than 0.005 at some fields (the plane-fit residual of L and M on px and py, `zemax_reference.pupil_mapping_residual`). At those fields RayCrafter's MTF is to be compared with Zemax's Huygens MTF (`sampling.huygens_mtf`, files `field_*/huygens_mtf.txt` and `huygens_mtf_curves.csv`, no such assumption), at RayCrafter's frequencies, both azimuths, with the usual MTF tolerances; the difference from the FFT MTF and how far Zemax's own two MTFs differ stay in the row's note.

A Huygens MTF is the transform of a PSF on a window of `image samples x pixel`, with a value every 1/window cycles/mm. The first run used the PSF's 128 x 128 samples, a window of 30 to 46 um and a step of 22 to 32 cycles/mm, too coarse and (for the aspheres at 1 deg) smaller than the spot: `from_zemax/huygens_trust.py` does not trust such a run (step over 10 cycles/mm, or window under twice the spot), and the MTF row then keeps the rule it has without a Huygens MTF (Partial where the FFT difference fails and the pupil mapping is uneven): the first run was not trusted. `huygens_mtf_pupil` (`S_512x512` from run 6; the existing run `S_256x256`) and `huygens_mtf_image` (`S_512x512`) give the MTF its own sampling, so the Huygens PSF and Strehl ratio are unchanged; with the pixel of Nyquist at `mtf_max_per_mm` the window is 124 to 183 um and the step 5.5 to 8 cycles/mm. Second run (2026-12-04, Zemax run 5): window 183 um, step 5.5 cycles/mm, spots of 0.7 to 6.3 um, trusted at every field. RayCrafter differs from the Huygens MTF by 0.147 to 0.203 (the first, untrusted run gave 0.137 to 0.192), and Zemax's own FFT and Huygens MTFs by 0.146 to 0.167: the finer grid did not move it, so the grid is not the cause. The cause (review of round 4, log 2026-12-04): this tangent-law ideal lens at NA 0.64 has a ray density in direction cosine that varies 2.7 times across the pupil; Zemax's Huygens MTF weights the pupil by that density (each ray the same amplitude), its FFT MTF and RayCrafter's not at all, and conservation of energy gives its square root, so neither of Zemax's two is exact here (raycrafter #236). Where the residual is 0.005 or less the FFT MTF is the comparison.

## Footprint diagram ([raycrafter #238](https://github.com/raycrafter-optical-design/raycrafter/issues/238))

Zemax's Footprint Diagram (all fields, the primary wavelength) at surface 18, the SMOD objective's back aperture (the ideal lens, element 6), as `as_exported/footprint_surface_18.txt` (Ray X and Y Min and Max, Max Radius), and the rays round the rim of each field's pupil traced to it (`footprint_rim_rays_surface_18.csv`, the same 121 pupil points as RayCrafter's `Bench.footprint_diagram`). Where the five fields' beams land on the objective after the fold: the same quantity as the footprints the SMOD4.5 authors saved (their text: x +-10.3417, y -11.5586 to 10.3130 mm), so it tests the fold and the field walk. RayCrafter's own numbers already equal those of the author's plot. Tests `Bench.footprint_diagram`. Only the surfaces named in `zemax_analyses.json` (`footprint`) are done; a fold mirror cannot be (RayCrafter's footprint declines a tilted face), nor can a design whose cut beam is compared ray by ray (`cut_beam`).

## Where Zemax's two MTFs weight the pupil differently

Zemax's FFT MTF weights the pupil evenly in direction cosine and its Huygens MTF by the density of rays in direction cosine, where energy conservation (RayCrafter's MTF, raycrafter #236) gives the square root of that density. Where the two Zemax MTFs differ by more than twice the fail limit and that density varies by more than 1.3 times across Zemax's own pupil, a field whose RayCrafter MTF lies between Zemax's two curves is "not comparable" and is not scored (the reasons for each threshold are in `evaluation_tools/pages/tolerances.py`: `MTF_METHODS_APART`, `PUPIL_DENSITY_SPREAD`). All three curves are drawn and the numbers are in the row. A field where RayCrafter is outside the band is scored as before, so a real error is not hidden.

### Run 6 ([raycrafter #176](https://github.com/raycrafter-optical-design/raycrafter/issues/176))

The Huygens MTF is asked for with a `S_512x512` pupil (the existing run used `S_256x256`) at the same pixel, to confirm that the gap on the aberration-free axis is amplitude and not sampling; SMOD4.5 is asked for `S_1024x1024`.

## Physical Optics Propagation (evaluation #160)

Zemax's FFT and Huygens MTFs differ here by more than the scale S (0.03), so the MTF rows are
"Zemax unsure". `"pop"` asks `make_zemax_reference.py ... --only pop` to run Zemax's Physical
Optics Propagation (a uniform beam from the entrance pupil to the image) at the fields listed, as
a third method that uses neither shortcut. The irradiance is stored in `pop/` and its MTF is
shown on the page; it is not scored.
