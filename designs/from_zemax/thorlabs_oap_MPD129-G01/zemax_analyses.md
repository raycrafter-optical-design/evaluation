# Zemax analyses: Thorlabs MPD129-G01 90 degree off-axis parabolic mirror

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. The `.zmx` is Thorlabs' file as downloaded, unchanged.

## Why this design exists

lens_vault, a support repository, builds the lens catalogues that RayCrafter reads. It no longer
leaves mirrors out, so off-axis parabolic mirrors (OAPs) will go in once Optiland and RayCrafter are shown to treat them as Zemax does. The lens_vault
check (focal length only) passes for an OAP even when the geometry is wrong, so the evidence has
to come from a Zemax trace.

## The design

Parent paraboloid R = -50.8 mm, conic -1 (parent focal length 25.4 mm). The file puts the mirror's surface decentred by
-50.8 mm in y (`SCBD`), and an aperture of radius 12.7 mm decentred by +50.8 mm (`OBDC`), so a beam on the
axis meets the paraboloid 50.8 mm from its axis. A -90 degree coordinate break follows, and the
image is 25.4 mm after the mirror. The reflected focal length (RFL) is 50.8 mm.

## Fields

Thorlabs' file has one field, at 0 deg. Zemax is given 0, 0.006 and 0.012 deg:
`own_fields.set_fields` with `add_missing_fields` (`make_zemax_reference.set_own_fields`) sets the
file's field to 0 deg and adds the other two, every value read back, on every load. Optiland is
given the same three fields (`optiland_fields.py`, in `analyze_zmx` and `compare_optiland`), and
RayCrafter imports a copy of the file with them (`compare_raycrafter.import_system`).

**Why these two (Rob, 2026-12-23).** The evaluation first added 1 degree. There Zemax's wavefront
is 16.1 waves RMS and its spot 144.8 um: no diffraction number means anything, and
an OAP is not used so far off its axis. Zemax's own field scan (`optiland_analysis/zemax_comparison.json`,
`own_fields.scan`) is linear in field: 0.8244 waves at 0.05 degree (16.49 waves per degree; 16.22 at 1 degree). So 0.006 and 0.012 degree give about
0.099 and 0.198 waves RMS, a Strehl ratio of about 0.68 and 0.21: a small field where the
mirror is near the diffraction limit, and one where it is clearly not. 1 degree is retired from
the scores at every date (`progress/retired.json`). Zemax was run on the new fields on
2026-12-23: see "Result" at the end.

## Expected (by geometry; confirmed by Zemax)

For a collimated beam on the axis the reflected rays all meet at one point: RMS spot 0 on
axis (a paraboloid has no spherical aberration for a collimated beam at any offset). Off the axis
the spot shows coma. Optiland, which reads the `SCBD` decentre itself since 0.7.0 (upstream issue 5; until then
`zemax_text` expanded it into a coordinate break), puts every on-axis ray at y = -50.8 mm,
z = 25.4 mm in front of the mirror's vertex plane (its parent focal point); tests/test_unit/test_thorlabs_oap.py checks this.

**Pass:** Zemax reads the file with no warning; the on-axis RMS spot is under 0.01 um; the
focus is where the test says; and RayCrafter and Optiland agree with Zemax on the spots off the axis.
Optiland 0.6.3 as released (without our `SCBD` expansion) ignored the decentre, so the beam met
the paraboloid on its own axis and the aperture was in the wrong place. RayCrafter (since raycrafter #376) imports the file; it is given the same fields, written into
a copy of the file so that its import places each beam (`compare_raycrafter.import_system`). Both are results
to show, per CLAUDE.md "Failures must be prominent".


## Geometric MTF ([raycrafter #551](https://github.com/raycrafter-optical-design/raycrafter/issues/551), [#560](https://github.com/raycrafter-optical-design/raycrafter/issues/560))

RayCrafter (dev since raycrafter #551) gives a geometric MTF, from where the rays land, multiplied
by the diffraction limit. Zemax's Geometric MTF is asked for at every field (`sampling.geometric_mtf`):
to 400 cycles/mm (the cutoff is 818), a 128 x 128 pupil of rays, and "Multiply by
diffraction limit" set on through the ZOS-API (`zemax_settings.geometric_mtf_analysis`; its setting
names are not yet checked in Zemax). At 0.012 degree the spot (RMS radius about 1.71 um,
Airy radius 1.49 um at f/2.22) is too small for the rays alone to give the
diffraction MTF, so the two MTFs differ, and the geometric one is checked on its own.

**Expected (RayCrafter dev 7c4b9fcb, which has #551):** RMS wavefront 0.099 and 0.198 waves,
Strehl ratio 0.684 and 0.214 at 0.006 and 0.012 degree. At 200 cycles/mm, tangential,
diffraction MTF 0.584 / 0.352 and geometric MTF 0.505 / 0.171 at the two fields; geometric at 100
and 300 cycles/mm: 0.778 / 0.620 and 0.261 / 0.092. On the axis the geometric MTF is the
diffraction limit, 0.681 (tangential) and 0.687 (sagittal) at 200 cycles/mm: Zemax's would be near 1 there if the diffraction limit
were not applied, so the axis shows that the setting took.

**Pass:** `compare_raycrafter` (with a RayCrafter that has #551) writes
`geometric_mtf_worst_difference` for each field in `raycrafter_analysis/zemax_comparison.json`:
within 0.03 at every one of RayCrafter's frequencies up to Zemax's 400 cycles/mm, both
azimuths, at every field.

## Result: Zemax's run of 2026-12-23 (OpticStudio 24.1.3; no failed step, no warning)

As expected. On the axis the RMS spot is 1.2e-11 um. At 0.006 and 0.012 degree Zemax gives
0.0988 and 0.1976 waves RMS (Wavefront Map), a Huygens Strehl ratio of 0.685 and 0.214
(expected 0.684 and 0.214) and an RMS spot of 0.891 and 1.782 um. Its FFT MTF at 200 cycles/mm,
tangential, is 0.591 and 0.351 (expected 0.584 and 0.352).

Zemax's Geometric MTF, tangential, against RayCrafter dev's expected numbers above: at 100
cycles/mm 0.786 and 0.626 (0.778, 0.620), at 200 0.513 and 0.173 (0.505, 0.171), at 300 0.266
and 0.093 (0.261, 0.092). On the axis at 200 cycles/mm it is 0.692 and 0.686 (tangential,
sagittal), the diffraction limit, so "Multiply by diffraction limit" took. The pass rule (within
0.03 at every frequency) is scored once the RayCrafter pin has #551 (evaluation #225, WP8); at
these points every value is within 0.011.

At the pin (492ce4a9, without #551) both tools trace Zemax's rays to 1e-11 mm. RayCrafter's
Strehl ratios (0.682, 0.213) match; its MTF is within 0.0097 to 0.0117 of Zemax's FFT MTF at
the three fields (Partial, raycrafter #409). Optiland's Strehl ratios (0.678, 0.210) are 0.0066
below Zemax's Huygens PSF (Partial) and agree with the Strehl ratio of Zemax's own Wavefront Map
(0.677, 0.210).

## Result at the pin with #551 (evaluation #225, WP8)

RayCrafter dev 54b0ced7 (with #551): its geometric MTF is within 0.0107, 0.0085 and 0.0061 of Zemax's
Geometric MTF at 0, 0.006 and 0.012 degree, so the pass holds (the row is Partial against the MTF's
0.005 match limit; the most on the axis, where both are the diffraction limit: raycrafter #409). Scored at Zemax's own frequencies (its `geometric_mtf.txt`) since evaluation #256; against its plot series it was 0.0107, 0.0085 and 0.0060.
