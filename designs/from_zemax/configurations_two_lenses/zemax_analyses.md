# Zemax analyses: two lenses in three configurations

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run. This is a probe, not a lens: no page is built for it (no
`design.json`, like `floating_stop_*`). Its pair is `../configurations_tilted_model_glass_plate/`.

## The design

A Thorlabs AC254-100-A (the stop on its front) and an LA1509-A behind it, under collimated beams
of 10 mm at 0, 1 and 2 degrees. `configurations_two_lenses.zmx` is RayCrafter's Save ZMX (pin
7d02fc04) of that bench, with three configurations added by
`evaluation_tools/from_zemax/configuration_designs.py`. A dummy surface 4 splits the gap and
picks up surface 3's thickness (`PZUP`). The file is saved in configuration 1. Zemax has not
opened it before this run.

| Row | Configuration 1 | 2 | 3 |
|---|---|---|---|
| `THIC 3` (half the gap; surface 4 picks it up) | 11.75 mm | 20 mm | 30 mm |
| `THIC 6` (image distance: RayCrafter's best focus) | 39.924 mm | 27.158 mm | 24.466 mm |
| `CRVT 6` (the singlet's back) | 0 | -0.002 /mm | 0.004 /mm |
| `CONN 5` (its front) | 0 | -0.5 | -1 |
| `GLSS 5` | N-BK7 | N-SF11 | N-BAF10 |
| `SDIA 5` | 12.7 mm | 11 mm | 10 mm |
| `APER` (entrance pupil diameter) | 10 mm | 8 mm | 6 mm |
| `XFIE 2` (field 2's x angle) | 0 | 0.5 deg | 1 deg |
| `YFIE 3` (field 3's y angle) | 2 deg | 3 deg | 1.5 deg |
| `WAVE 1` | 0.5876 um | 0.55 um | 0.65 um |

## What is tested ([raycrafter #524](https://github.com/raycrafter-optical-design/raycrafter/issues/524))

RayCrafter's import of one configuration of a file (`Bench.from_zmx(path, configuration=k)`). It
writes configuration k's rows of the multi-configuration editor into the file's text. Only
`THIC` and `SDIA` rows had been seen in real files; the other rows' format came from a
hand-made file. Three questions: does Zemax apply each row to what RayCrafter applies it to; does
the import of k give Zemax's numbers of k; and does RayCrafter's parser read the rows of the file
as Zemax saves it?

## What is read

`Zemax_reference_output/own_fields_configurations/`, nothing set or read by hand (a new step of
the script, `own_fields.also_each_configuration`): for each configuration, made current with the
ZOS-API's `MCE.SetCurrentConfiguration` (as for the galvo designs), `configuration_<k>/system.json`
(every surface, the fields, the wavelengths and the aperture as Zemax holds them, and each
coordinate break's parameters) and a row per field of `configurations.csv` (EFL, entrance pupil,
chief ray at the image, RMS spot about the centroid). `saved_by_zemax.zmx` is the file as Zemax
saves it, and `system.json` the editor's rows as Zemax reports them.

## Run

On the Zemax PC, in `evaluation\evaluation_tools\from_zemax`:
`uv run make_zemax_reference.py configurations_two_lenses configurations_tilted_model_glass_plate` (both designs at once). Then, on any machine:
`uv run python -m evaluation_tools.from_zemax.configuration_import`.

## Expected (RayCrafter, pin 7d02fc04)

| Configuration | Fields (x, y), deg | EFL | Chief ray height at the image (fields 1 / 2 / 3) | RMS spot radius |
|---|---|---|---|---|
| 1 | (0, 0), (0, 1), (0, 2) | 57.54231 mm | 0 / (0, 1.003445) / (0, 2.006774) mm | 1.4516 / 2.0682 / 4.7975 um |
| 2 | (0, 0), (0.5, 1), (0, 3) | 50.98779 mm | 0 / (0.444790, 0.889647) / (0, 2.668164) mm | 0.8695 / 1.0666 / 3.5238 um |
| 3 | (0, 0), (1, 1), (0, 1.5) | 72.00532 mm | 0 / (1.256696, 1.256696) / (0, 1.885267) mm | 0.1296 / 0.6166 / 0.6840 um |

Optiland 0.7.1's trace of each configuration, written out by RayCrafter's own
`with_configuration`, gives the same chief rays to 1e-6 mm.

**Pass:** `uv run python -m evaluation_tools.from_zemax.configuration_import` prints `PASS` for
all three checks of both designs:
- **rows_as_applied:** every row's value in every configuration is what Zemax holds for its
  target (to 1e-9, relative), and surface 4's thickness is surface 3's.
- **numbers:** at every configuration and field, the same fields, wavelength and entrance pupil,
  the chief ray within 1 um, the RMS spot within 1 % (or 15 nm) and the EFL within 0.01 %.
- **saved_copy:** RayCrafter's parser reads from `saved_by_zemax.zmx` every cell Zemax reports
  (to 1e-7), and each configuration of the saved copy imports as of this file (to 1e-9).

A FAIL line names the row, configuration or field. A row Zemax applies elsewhere, or a saved
copy RayCrafter misreads, is a fix to RayCrafter's `zmx_configurations.py`; a field whose numbers
differ while every row agrees is a fault of the import itself.

## Result (Zemax run of 2026-12-24)

**Pass.** `configuration_import` passes all three checks. Every editor row (THIC with a PZUP follower, CRVT, CONN, GLSS, SDIA, APER, XFIE, YFIE, WAVE) is what Zemax applies in each configuration. The chief rays agree to 0.0000 µm, the RMS spots to about 1e-15 mm, and the focal lengths are 57.54231, 50.98779 and 72.00532 mm in both programs. RayCrafter reads Zemax's saved copy as the original. Zemax saves the rows as written, except that it quotes a GLSS glass name.

The ZOS-API reports a field's or wavelength's number from 0 (XFIE 1 and YFIE 2 for the file's rows 2 and 3, WAVE 0 for wavelength 1), where the file counts from 1; the check allows for that.
