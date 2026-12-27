# Zemax analyses: the Diesel2p mesoscope, one scan path

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. **Not run in Zemax yet.**

## The design

RayCrafter's instrument "Diesel2p" at its defaults, on an empty bench
(`python -m evaluation_tools.from_raycrafter.diesel2p_designs` builds it again). The lenses are the published ones:
Yu, C.-H., Stirman, J. N., Yu, Y., Hira, R. & Smith, S. L., "Diesel2p mesoscope with dual independent scan engines for
flexible capture of dynamics in distributed neural circuitry", Nature Communications 12, 6639 (2021),
doi 10.1038/s41467-021-26736-4, Supplementary Figures 2 to 4 (CC BY 4.0). In the order the light meets them:

- a uniform collimated beam at 910 nm, 8 mm wide (`ENPD 8`), 100 mm in front of the X galvo. There is no aperture stop:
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

## Expected (RayCrafter 43b3ba85), written before any run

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
  page scores them at rest only. They are to be read against the table above when the run is in.

**Pass:** no `as_exported:` warning and none that the file has other than nine configurations; in every configuration
the chief ray and the rays one by one within 1e-4 mm of RayCrafter's, and the same rays stopped; at rest the focal
length within 0.01 %, the RMS spot radius within 1 % and the Strehl ratio within 0.01; in the four side positions the
Strehl ratio of `huygens_psf.txt` within 0.01 of the table.

## Checked without Zemax (2026-12-27)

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
