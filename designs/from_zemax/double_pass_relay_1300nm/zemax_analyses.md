# Zemax analyses: double-pass relay at 1.3 um, two paths

What Zemax is asked for, why, and what we expect. The settings are in `zemax_analyses.json`. A
person runs `evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which
writes `Zemax_reference_output/`. Run on 2026-12-25 and 2026-12-27 ("Result", at the end). The predictions below were
written before any run (evaluation #5).

## The design

`back prop start.zmx` is a user's file, unedited, and public with permission. A collimated beam
3 mm across at 1.3 um (Gaussian apodization, factor 1; aperture "float by stop size", the stop on
surface 1) goes through:

1. AC508-075-C and AC508-150-C, a relay that doubles the beam;
2. two AC508-075-C back to back (surfaces 17 to 22), which focus it on a flat mirror (24);
3. the same two lenses on the way back (surfaces 27 to 32, whose curvatures, glasses and distances
   are pickups from 22 to 17);
4. AC508-300-C and AC508-200-C, which narrow it to two thirds;
5. two mirrors tilted by 7 degrees, 700 mm apart, and 500 mm to the image.

The two configurations are two paths, one for each polarisation:

| | Configuration 1 | Configuration 2 (saved) |
|---|---|---|
| Fold mirror before the double pass | 13 | none |
| Fold mirrors after it | none | 35, 38, 41 |
| 7 degree mirrors (`PRAM` 51 and 54) | +7, then -7 | -7, then +7 |
| Lens curvatures (`CRVT` 17 to 22) | the AC508-075-C's, signs turned over | rounded: 0.026 for 0.025582 /mm, for example |
| Distances 16 and 23 | 26.4 and 25 mm | 26.983 and 25.2 mm |

## What is tested

- **A double pass.** The return lenses are pickups. RayCrafter first read the material "picked up
  from air" as glass of index 1.5, and in configuration 1 kept configuration 2's curvatures, so the
  return lenses were bent the wrong way
  ([raycrafter #585](https://github.com/raycrafter-optical-design/raycrafter/issues/585)).
- **Both configurations**, each made current in Zemax and read back (`also_each_configuration`,
  as for `configurations_two_lenses`).
- **Apertures the beam just fills.** Surfaces 6, 7 and 11 have a clear aperture equal to the height
  of the ray from the pupil's edge, to the last digit.
- **An image narrower than the beam.** The image has a clear aperture of 1.5 mm radius, picked up
  from surface 1; the beam there is wider.

## Systems

| System | What | Why |
|---|---|---|
| `own_fields` | The file untouched, in configuration 2 | Is it read correctly? Rays, spot, ray fan, Seidel |
| `own_fields_configurations` | Both configurations in turn: the system as Zemax holds it, first-order numbers, rays at the image | Are the pickups and the editor's rows followed? |
| `own_fields_afocal` | Configuration 2 with "Afocal Image Space" ticked | The output is nearly collimated, so the wavefront needs a plane reference |
| `own_fields_afocal_configurations` | Both configurations in turn with "Afocal Image Space" ticked: first-order numbers, rays, fans, wavefront, Huygens PSF (asked for since 2026-12-27) | Configuration 1's wavefront and PSF |

**Left out:** field analyses (one field, on axis), MTF and focus scans (the image is not at a
focus).

## The known answers

- **Beam size.** With each lens at its catalogue focal length the beam's radius is
  1.5 x 150/75 = 3 mm at the double pass, the same after it, and 3 x 200/300 = **2.0 mm** after the
  last lens. The real edge ray should be within 1 % of that: 1.992 mm (configuration 2).
- **Direction.** Every fold is by 45 or 7 degrees and each pair of 7 degree mirrors undoes its own
  tilt, so the chief ray reaches the image along **exactly -y**, in both configurations.
- **Zemax's own numbers in the file.** The file stores the semi-diameters Zemax computed in
  configuration 2 on four surfaces. They are the heights of the ray from the pupil's edge:

| Surface | Stored by Zemax | A separate ray trace of the file's surfaces |
|---|---|---|
| 15 | 2.967920 mm | 2.967920 mm |
| 46 | 2.855423 mm | 2.855423 mm |
| 50 | 1.992211 mm | 1.992211 mm |
| 57 (image) | 1.767715 mm | 1.767715 mm |

The separate trace uses neither RayCrafter nor Optiland (Schott's Sellmeier formulas, flat and
spherical surfaces). RayCrafter lands within 1e-9 mm of it at the image, on each of 6 rings, in both
configurations.

## Predictions

RayCrafter, with raycrafter #585 fixed (branch `rc-585-air-pickup-2`), and the separate trace, which
agree to the digits shown:

| Quantity | Configuration 1 | Configuration 2 |
|---|---|---|
| Effective focal length | 1570.387 mm | 1722.532 mm |
| Edge ray's height at surface 46 | 2.869166 mm | 2.855423 mm |
| Edge ray's height at surface 50 | 1.980195 mm | 1.992211 mm |
| Edge ray's height at the image (its automatic semi-diameter) | 1.848518 mm | 1.767715 mm |
| Largest ray height at the image, and the pupil radius it is from | 1.8799 mm, from 1.36 mm | 1.8036 mm, from 1.35 mm |
| Chief ray's height at the image | 0 | 0 |
| RMS spot radius at the image, Gaussian weight | 1434.25 um | 1381.54 um |
| The same, every ray counted alike | 1619.4 um | 1557.6 um |
| Light inside the image's 1.5 mm clear aperture, Gaussian weight | 52 % | 56 % |
| Chief ray at the double pass's mirror (24), global x, y, z | 0, 114.4, 450.38 mm | 0, 0, 565.563 mm |
| At the first 7 degree mirror (52) | 0, -977.3, 450.38 mm | 0, -917.3, 390.38 mm |
| At the second (55) | 0, -298.093, 619.725 mm | 0, -238.093, 221.035 mm |
| At the image (57), going along -y | 0, -798.093, 619.725 mm | 0, -738.093, 221.035 mm |

RayCrafter alone gives an RMS wavefront against a plane of 0.098 waves (configuration 1) and 0.082
waves (configuration 2). This depends on where the plane is: the separate trace gives 0.083 waves
just behind the last lens in configuration 2, and 0.076 at the image.

The largest height at the image is not the edge ray's: spherical aberration turns the outermost
rays inwards. That is why Zemax's semi-diameter there (1.7677 mm) is less than the largest ray
RayCrafter draws (1.79 mm with 6 rings).

**Not known beforehand:**

- whether Zemax stops the edge ray at surfaces 6, 7 and 11, whose clear apertures it just fills. A
  rounding error decides. Then the outermost ring of `rays_at_image.csv` is vignetted; RayCrafter's
  rims let such a ray pass;
- whether each Zemax window leaves out the rays outside the image's clear aperture. We expect its
  ray fan to (raycrafter #228), and its RMS spot operand not to.

## Huygens PSF of the parallel light: predictions of 2026-12-27, before any run of it

RayCrafter gives the PSF and the Strehl ratio of light that leaves parallel since raycrafter #596, as an
angle, as Zemax's Huygens PSF does with Afocal Image Space ticked. `huygens_psf` is therefore no longer
in `skip`. The run of 2026-12-25 has none; that of 2026-12-27 has it (results at the end). RayCrafter (dev 8cdfa915) gives:

| Quantity | Configuration 1 | Configuration 2 |
|---|---|---|
| Strehl ratio | 0.647 | 0.734 |
| RMS wavefront from a plane | 0.103 waves | 0.087 waves |
| Strehl ratio with the divergence taken out | 0.968 | 0.969 |
| Airy radius | 444 urad | 444 urad |

- **What the run checks:** the Strehl ratio of configuration 2, in `own_fields_afocal`, and the Strehl
  ratio and RMS wavefront of configuration 1, in `own_fields_afocal_configurations`: match within the
  tolerances every design uses. `own_fields_afocal_configurations` makes configuration 2 again: it must
  give what `own_fields_afocal` does.
- **Not a prediction:** configuration 2's RMS wavefront. Zemax gave it on 2026-12-25 (0.0871657 waves,
  `own_fields_afocal/fields.csv`), and RayCrafter agrees to 1e-8 waves.
- **A check without RayCrafter:** the Strehl ratio worked out from Zemax's own OPD fan of that run, with
  the file's Gaussian amplitude, is 0.7342; with the best divergence taken out, 0.968.
- `own_fields` gets a Huygens PSF too. It is on the image plane 500 mm on, where the beam is 3.6 mm
  wide, with the wavefront measured from a sphere: it is not compared.

## Pass

- **Both configurations:** `uv run python -m evaluation_tools.from_zemax.configuration_import`
  prints `PASS` for all three checks of this design: every row and every return curvature is what
  RayCrafter applies; the chief ray is within 1 um, the RMS spot within 1 % and the focal length
  within 0.01 %; and Zemax's saved copy reads the same.
- **Configuration 2:** the page's rows, with the tolerances every design uses
  (`evaluation_tools/pages/tolerances.py`).

If a return curvature is not what Zemax holds, RayCrafter's reading of `CURV ... 4 <surface>
<scale>` is wrong, and with it raycrafter #585's fix. If only the RMS spot differs, compare it with
the unweighted number above first.

## Run

On the Zemax PC, in `evaluation\evaluation_tools\from_zemax`:

```
uv run make_zemax_reference.py double_pass_relay_1300nm --list
uv run make_zemax_reference.py double_pass_relay_1300nm --overwrite
```

`--overwrite` replaces the run that is there (`DEVELOPING.md`, "An old Zemax run").

## Result (run of 2026-12-25, no failed step)

- **Rays:** all 331 rays of each configuration reach the image, none in error or vignetted, and
  RayCrafter's land within 1e-6 mm of Zemax's in both.
- **The beam at the image:** 3.76 mm across in configuration 1 and 3.61 mm in configuration 2, wider
  than the image's clear aperture (3 mm). No ray is marked vignetted there.
- **`configuration_import`** (RayCrafter dev 082c8a17): `PASS` for all three checks of this design. The
  rays of both configurations are within 1e-11 mm of Zemax's.
- **The page's rows** (configuration 2): RayCrafter has 10 matches and 1 Fail. The Seidel sums are a
  different definition, and so are the Zernike terms, 0.356 waves apart (Z4): the light leaves nearly
  collimated, and RayCrafter measures the wavefront from a plane, Zemax from a sphere centred on the
  image. In `own_fields_afocal`, where Zemax takes a plane too, all terms agree to 2e-9 waves (scored,
  a match). The Fail is the PSF, which RayCrafter declined for collimated light until raycrafter #596 (see
  the predictions of 2026-12-27).
- Optiland cannot load the file.

## Result (run of 2026-12-27, no failed step)

The Huygens PSF of the parallel light, against the predictions written before the run:

| Strehl ratio | Predicted | Zemax |
|---|---|---|
| Configuration 1 | 0.647 | 0.649 |
| Configuration 2 | 0.734 | 0.735 |

- The RMS wavefront from a plane agrees to about 1e-9 waves in both configurations. Configuration 1's (0.103
  waves) was a prediction.
- `own_fields_afocal_configurations` gives configuration 2 the Strehl ratio that `own_fields_afocal` does.
- Everything the run of 2026-12-25 had made still passes in `configuration_import`; that run is in
  the git history, commit ce244c057 (`superseded/2026-12-25_settings_changed/`).
