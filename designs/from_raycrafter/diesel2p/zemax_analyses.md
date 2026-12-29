# Zemax analyses: the Diesel2p mesoscope, one scan path

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Since
2026-12-29 the instrument has a Gaussian beam, and Zemax was run on it that day ("Measured with the Gaussian beam"). The run of 2026-12-27 was of
an evenly lit 8 mm beam (below).

## The design

RayCrafter's instrument "Diesel2p" at its defaults, on an empty bench
(`python -m evaluation_tools.from_raycrafter.diesel2p_designs` builds it again). The lenses are the published ones:
Yu, C.-H., Stirman, J. N., Yu, Y., Hira, R. & Smith, S. L., "Diesel2p mesoscope with dual independent scan engines for
flexible capture of dynamics in distributed neural circuitry", Nature Communications 12, 6639 (2021),
doi 10.1038/s41467-021-26736-4, Supplementary Figures 2 to 4 (CC BY 4.0). In the order the light meets them:

- a collimated Gaussian beam at 910 nm, 5.33 mm wide at 1/e² and cut at 8 mm (`ENPD 8`, `GFAC 2.25 1`), from 100 mm in
  front of the X galvo. There is no aperture stop:
  the beam's own edge is the pupil, and the file's stop is a flat surface with no opening at the source plane;
- the X galvo (a Thorlabs QS10X-AG, standing for the microscope's own), the 1:1 relay (six cemented doublets), the
  Y galvo (QS10Y-AG), both turning the light by 90 degrees and scanning -19.037, 0 and +19.037 degrees (optical);
- the scan lens (three doublets), the 75 mm polarising cube, met straight through (a block of N-BK7 in the file), the
  tube lens (a singlet and two doublets), the objective (six lenses, one a doublet);
- 0.15 mm of N-BK7, and the image 0.5 mm deep in `SEAWATER`.

The 3 x 3 scan points are nine configurations (`MNUM 9 5`, configuration 5 at rest), with `PRAM` rows for both galvos'
breaks. Each lens face has its own opening, the printed semi-diameter, as a `CLAP`.

## What is tested

- That the nine configurations land the light where RayCrafter does, 2.5 mm each way (the galvo angle is RayCrafter's
  own fit), after two galvos that turn about different axes and a relay between them.
- That both programs stop the same rays where the faces of the lenses cut the beam, at the four corners.
- The focus in a medium at NA 0.52, through 52 surfaces: RMS wavefront error, Strehl ratio, PSF and MTF.
- That Zemax finds every glass by its name: `S-PHM52`, `S-LAH53`, `S-TIH6`, `S-TIH53`, `S-FPL51` (Ohara), `N-SF57`,
  `N-BK7`, `N-SK2`, `LF5` (Schott), `SEAWATER` (Zemax's `MISC`). The file names the three catalogues. If a glass is
  missing (a maker may have withdrawn it since), the script stops with its name and no numbers are written: a result,
  to be reported as it is.

## Expected (RayCrafter 77055fa0), written before any run with this beam

**The rays are those of the first run.** The file differs from the first in one line, `GFAC 2.25 1`: Zemax's Gaussian apodization, intensity
exp(-2 x 2.25 r²) at r of the pupil's radius, so 1/e² at 2.667 mm. It weights the rays and moves none. So the chief rays, the rays through and
each ray's landing point must be the first run's, digit for digit, and so must the focal length, 7.6487 mm, and the f-number, 0.9561.

| Config | Galvos X, Y (deg) | Chief ray x, y (mm) | Rays through, of 331 | RMS spot (um) | RMS wavefront (waves) | Strehl | at Zemax's pixels |
|---|---|---|---|---|---|---|---|
| 1 | -19.037, -19.037 | -2.533106, +2.394493 | 238 | 6.740 | 0.537 | 0.086 | 0.086 |
| 2 | -19.037, 0 | -2.498665, 0 | 331 | 0.505 | 0.0430 | 0.931 | 0.915 |
| 3 | -19.037, +19.037 | -2.533035, -2.394545 | 242 | 6.685 | 0.536 | 0.089 | 0.088 |
| 4 | 0, -19.037 | 0, +2.498622 | 331 | 0.571 | 0.0385 | 0.945 | 0.930 |
| 5 | 0, 0 | 0, 0 | 331 | 0.447 | 0.0437 | 0.928 | 0.928 |
| 6 | 0, +19.037 | 0, -2.498756 | 331 | 0.563 | 0.0384 | 0.945 | 0.916 |
| 7 | +19.037, -19.037 | +2.532998, +2.394427 | 243 | 6.675 | 0.537 | 0.087 | 0.086 |
| 8 | +19.037, 0 | +2.498652, 0 | 331 | 0.495 | 0.0430 | 0.931 | 0.910 |
| 9 | +19.037, +19.037 | +2.532928, -2.394480 | 241 | 6.636 | 0.535 | 0.090 | 0.089 |

"At Zemax's pixels" is the highest on a grid of 0.25 um with one pixel at the chief ray, which is what Zemax gives. A plain trace of the file
(`zmx_plain_trace`, neither RayCrafter nor Optiland) with the same weights has 0.915, 0.929, 0.928, 0.915 and 0.910 there in configurations
2, 4, 5, 6 and 8, and 0.079 to 0.081 in the corners.

What we expect to be hard:

- **MTF at rest.** With the even beam it was Partial: the programs sum the light from different places, and the beam's sharp edge spreads on its
  way to the lenses (raycrafter #601). The Gaussian is down to 1.1 % of its peak at its edge. RayCrafter's MTF now hardly depends on where the
  light is summed from (2e-5 between the exit pupil and 1 m away), so it should match Zemax's Huygens MTF. It is 0.945, 0.817, 0.486, 0.208
  and 0.057 at 100, 200, 400, 600 and 800 cycles/mm.
- **The exit pupil is 0.79 mm behind the image.** Zemax's RMS wavefront is about a sphere that small: with the even beam it was 0.006 waves
  above RayCrafter's in configurations 4 and 6, and 0.07 below in the corners. Something like it is expected here, and is not by itself a fault.
- **The Huygens integral is set to planar** for the same reason (raycrafter #558).
- **Vignetting.** At the corners the lenses' openings stop a quarter of the rays, but only 7 % of the light. Zemax's RMS operands were 0 there
  (evaluation #294).

**Pass:** no `as_exported:` warning (the apodization is checked: Gaussian, 2.25) and nine configurations; every ray within 1e-4 mm of
RayCrafter's and the same rays stopped; at rest the RMS spot within 1 %, the Strehl ratio within 0.01 and the MTF within the site's limit for a
match; in the four side positions the Strehl ratio of `huygens_psf.txt` within 0.01 of the last column.

### Measured with the Gaussian beam (Zemax OpticStudio 24.1.3, 2026-12-29)

No warning, no failed step, nine configurations. **Every part of the pass is met.** The same rays get through as predicted, and every ray is within
7e-13 mm of RayCrafter's. Numbers beside the predictions: `python -m evaluation_tools.from_raycrafter.scan_positions_check`.

| Config | RMS wavefront, Zemax (waves) | predicted | Strehl, Zemax | predicted at Zemax's pixels |
|---|---|---|---|---|
| 1 | none | 0.537 | 0.083 | 0.086 |
| 2 | 0.0431 | 0.0430 | 0.915 | 0.915 |
| 3 | none | 0.536 | 0.085 | 0.088 |
| 4 | 0.0418 | 0.0385 | 0.932 | 0.930 |
| 5 | 0.0435 | 0.0437 | 0.928 | 0.928 |
| 6 | 0.0416 | 0.0384 | 0.917 | 0.916 |
| 7 | none | 0.537 | 0.084 | 0.086 |
| 8 | 0.0430 | 0.0430 | 0.910 | 0.910 |
| 9 | none | 0.535 | 0.085 | 0.089 |

- **MTF at rest: it matches**, as predicted, within 0.0005 of Zemax's Huygens MTF (0.0076 with the even beam).
- **Strehl ratio, side positions.** The old 0.02 to 0.039 was Zemax's pixels, as found then. On the same pixels the two are now within 0.0015.
- **Corners.** Zemax's Strehl ratio is 0.003 to 0.004 lower than predicted. No limit was set for them. The cause is not known. Its RMS operands are 0
  there, as before, so there is no RMS wavefront to compare.
- **RMS wavefront, configurations 4 and 6**: 0.003 higher in Zemax, as expected. (Its exit pupil is 0.594 mm behind the image, not the 0.79 mm written above.) A plain trace of the file that measures from Zemax's exit pupil
  gives Zemax's number in all five configurations it has one for, within 0.0001.
- **Zernike terms at rest: a difference that was not foreseen**, 0.018 waves in Z4. Zemax fits them over the whole 8 mm opening, RayCrafter over the beam's
  5.33 mm. The plain trace, fitted over 8 mm, gives Zemax's terms within 1e-5 waves, and over 5.33 mm RayCrafter's within 1e-6: the circle is the
  whole difference. Zemax's printed terms cannot show it: they leave out up to 0.022 waves of its wavefront, and read inside the smaller circle they
  are still 0.0023 off, a Fail. Its Wavefront Map, fitted inside that circle, gives RayCrafter's terms within 2e-6 waves, so the row is shown as a
  different definition (`zemax_beam.zernike_inside_circle`).

## The run with an even beam (2026-12-27)

All of this is of the evenly lit 8 mm beam that the instrument had until 2026-12-29. The file and Zemax's output are in
`superseded/43b3ba85_1fad9cf0/` and stay there: `diesel2p_wave_check` reads them, as the evidence for raycrafter #601.

### Expected then (RayCrafter 43b3ba85), written before that run

| Config | Galvos X, Y (deg) | Chief ray x, y (mm) | Rays through, of 331 | RMS spot (um) | RMS wavefront (waves) | Strehl |
|---|---|---|---|---|---|---|
| 1 | -19.037, -19.037 | -2.533106, +2.394493 | 238 | 8.122 | 0.557 | 0.070 |
| 2 | -19.037, 0 | -2.498665, 0 | 331 | 1.349 | 0.0558 | 0.884 |
| 3 | -19.037, +19.037 | -2.533035, -2.394545 | 242 | 8.145 | 0.551 | 0.071 |
| 4 | 0, -19.037 | 0, +2.498622 | 331 | 1.864 | 0.0518 | 0.896 |
| 5 | 0, 0 | 0, 0 | 331 | 0.851 | 0.0465 | 0.919 |
| 6 | 0, +19.037 | 0, -2.498756 | 331 | 1.826 | 0.0514 | 0.897 |
| 7 | +19.037, -19.037 | +2.532998, +2.394427 | 243 | 8.087 | 0.554 | 0.069 |
| 8 | +19.037, 0 | +2.498652, 0 | 331 | 1.284 | 0.0558 | 0.885 |
| 9 | +19.037, +19.037 | +2.532928, -2.394480 | 241 | 8.152 | 0.559 | 0.069 |

First order, at rest: focal length 7.6487 mm in size, f-number 0.9561, the paraxial focus 0.5084 mm behind the
coverslip. The MTF ends at 1149 cycles/mm (NA 0.523).

What we expect to be hard, and how each would show:

- **The exit pupil is 0.79 mm behind the image.** The stop is 100 mm in front of the X galvo, not on it, and the lenses
  image it there. Zemax's reference sphere is then very small. On the axis this moves the RMS wavefront only from 0.0463
  (a distant pupil) to 0.0459 waves, and the Strehl ratio from 0.919 to 0.920. In the corners, where the rays land up
  to 0.03 mm apart, it can move it by a tenth of a wave or more: a difference there is not by itself a fault.
- **The Huygens integral is set to planar** (`huygens_integral`), as Zemax's Auto summed over that small sphere on a
  design with its exit pupil 1.4 mm from the image and was wrong out of focus (`immersion_object_under_coverslip`,
  raycrafter #558). A planar sum does not use the sphere.
- **Zemax's FFT MTF** had the wrong frequency scale (by 1.08) behind two galvos (evaluation #303). The Huygens MTF is
  asked for as well, on a 128 um window (over twice the widest spot, 62 um), a step of 7.8 cycles/mm.
- **Vignetting.** At the corners a quarter of the beam is lost: on the second and third faces of the scan lens's first
  doublet (semi-diameters 15 and 23.5 mm) and the 30 mm faces of its second. The relay and the four side positions lose nothing. In
  front of the Y galvo the light is scanned in one direction only.
- **Zemax's RMS operands count the rays that openings stop**, so at the corners they are not the numbers above
  (evaluation #72), or are 0 if such a ray cannot be traced further (#294). The page then gives no verdict on "Scan
  positions: RMS spot radius"; the rays one by one are still compared.
- **The wavefront, Strehl ratio and MTF of each scan position** are in the run (`configuration_<n>/field_+0_deg/`), but the
  page scores them at rest only. They are set against the table above in "Measured".

**Pass:** no `as_exported:` warning and none that the file has other than nine configurations; in every configuration
the chief ray and the rays one by one within 1e-4 mm of RayCrafter's, and the same rays stopped; at rest the focal
length within 0.01 %, the RMS spot radius within 1 % and the Strehl ratio within 0.01; in the four side positions the
Strehl ratio of `huygens_psf.txt` within 0.01 of the table.

### Measured (Zemax OpticStudio 24.1.3, 2026-12-27)

No warning and no failed step. Zemax found every glass. In all nine configurations the chief ray is the predicted one to every
digit above, the same rays get through, and the rays agree one by one within 7e-13 mm.

| Config | Rays through, of 331 | RMS spot, Zemax (um) | predicted | RMS wavefront, Zemax (waves) | predicted | Strehl, Zemax | predicted |
|---|---|---|---|---|---|---|---|
| 1 | 238 | 8.27 | 8.12 | 0.491 | 0.557 | 0.067 | 0.070 |
| 2 | 331 | 1.349 | 1.349 | 0.0562 | 0.0558 | 0.858 | 0.884 |
| 3 | 242 | 8.77 | 8.15 | 0.488 | 0.551 | 0.067 | 0.071 |
| 4 | 331 | 1.864 | 1.864 | 0.0607 | 0.0518 | 0.876 | 0.896 |
| 5 | 331 | 0.851 | 0.851 | 0.0459 | 0.0465 | 0.918 | 0.919 |
| 6 | 331 | 1.826 | 1.826 | 0.0601 | 0.0514 | 0.858 | 0.897 |
| 7 | 243 | 8.83 | 8.09 | 0.490 | 0.554 | 0.066 | 0.069 |
| 8 | 331 | 1.284 | 1.284 | 0.0560 | 0.0558 | 0.850 | 0.885 |
| 9 | 241 | 8.72 | 8.15 | 0.484 | 0.559 | 0.068 | 0.069 |

In the corners Zemax's operands are 0, so the spot there is that of Zemax's own 331 rays and the wavefront is its Wavefront
Map's with the tilt taken away. Neither is the same sum as the prediction's.

**The pass rule was not met.** Everything in it was, but for the Strehl ratio of the four side positions, which was to be within
0.01 and is 0.020 to 0.039 lower in Zemax. Where the predictions were wrong
(`python -m evaluation_tools.from_raycrafter.diesel2p_wave_check` gives these numbers from a plain trace of the file):

- **Strehl ratio, side positions.** The rule forgot Zemax's pixels. Zemax gives the highest of them, 0.25 um apart, and the
  peak lies between two. The plain trace has 0.883, 0.892, 0.894 and 0.883 at the peak (RayCrafter is within 0.005) and 0.857,
  0.868, 0.849 and 0.849 at Zemax's pixels (Zemax is within 0.009). Zemax's own 13 x 13 pixels round the peak are the plain
  trace's to 0.009, so they are where we take them to be. Of the last 0.009 most goes if the reference sphere is turned to the
  other side of the image, which Zemax's Huygens PSF was found to do wherever its exit pupil position is positive (evaluation
  #84), as here: 0.856, 0.879, 0.861 and 0.848, within 0.003 of Zemax, and the pixels within 0.005.
- **RMS wavefront, configurations 4 and 6.** The prediction itself was poor: it was taken on 33 rays across the pupil.
  RayCrafter reports 0.0547 and 0.0543, as the plain trace does for a distant reference sphere (0.0547, 0.0544). Zemax's
  0.0607 and 0.0601 fit a sphere of 0.594 mm, the exit pupil it lists (0.0605, 0.0599). So the difference is the reference sphere.
  In the corners the same trace gives 0.56 for a distant sphere (RayCrafter 0.554 to 0.557), 0.50 for one of 0.79 mm and 0.48
  for 0.594 mm, about Zemax's 0.484 to 0.491.
- **MTF at rest** was expected to match, and is 0.0076 from Zemax's Huygens MTF (raycrafter #601). With the galvos stopped
  RayCrafter sums the light from the exit pupil, 0.79 mm from the image. Against the MTF of the plain trace's rays, each a plane
  wave, it is up to 0.0104 high; summed from 2, 5, 20 and 1000 mm 0.0044, 0.0018, 0.0006 and 0.0002. Zemax's Huygens MTF is
  0.0041 from that MTF, its FFT MTF 0.0024.
  **That does not make RayCrafter the wrong one.** Plane waves put the beam's sharp edge at the lenses, and in the file it is at
  the source plane, 99.5 mm in front of their front focal plane. Carried from there by Fresnel's integral, with the same traced
  phases, the MTF is up to 0.033 above the plane waves', 0.023 above RayCrafter's, 0.030 above Zemax's Huygens and 0.033
  above its FFT. The wavefront bends too fast at the beam's edge (4 waves/mm^2, over fringes 0.3 mm wide) for rays to say what
  the light is there. A beam with a soft edge, as a laser's, has no such fringes.
- **Zemax's FFT MTF** was expected to have a wrong frequency scale. It does not.

## Checked without Zemax (2026-12-27)

These are of the rays, which the Gaussian beam does not change. The second was made again on the new file, with the same result.

Neither check replaces Zemax: both read the design as we believe Zemax does.

- **The straight system from the printed tables** (`evaluation_tools/from_raycrafter/diesel2p_snell_check.py`): the
  tables, the makers' glass formulas and Snell's law written out again. At rest, rays at 0, 1, 2, 3 and 4 mm (the edge of the
  pupil) land where RayCrafter's do to 2.4e-11 mm, with the same path to 1.1e-7 waves; the edge ray is 4.012 um off the axis.
- **The exported file, all nine configurations** (`python -m evaluation_tools.from_raycrafter.zmx_plain_trace
  diesel2p`): a plain vector trace of the `.zmx` with its breaks, mirrors and openings. 331 rays each: within 5.1e-11 mm of
  RayCrafter's, and the same rays stopped, every one.
- **Optiland 0.7.1's own reader**, one configuration's tilts at a time: the same rays stopped in all nine, the rays within 2.3e-4 mm.
  All of that is the sea water: Optiland does not have Zemax's `SEAWATER` and makes a glass from the file's n_d and V_d
  (1.33415 at 910 nm in place of 1.33314). With its index in the plain trace the two agree to 5.1e-11 mm.
