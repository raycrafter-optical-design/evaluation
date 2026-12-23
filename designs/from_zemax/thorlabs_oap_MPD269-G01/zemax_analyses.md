# Zemax analyses: Thorlabs MPD269-G01 90 degree off-axis parabolic mirror

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. The `.zmx` is Thorlabs' file as downloaded, unchanged.

## Why this design exists

lens_vault, a support repository, builds the lens catalogues that RayCrafter reads. It no longer
leaves mirrors out, so off-axis parabolic mirrors (OAPs) will go in once Optiland and RayCrafter are shown to treat them as Zemax does. The lens_vault
check (focal length only) passes for an OAP even when the geometry is wrong, so the evidence has
to come from a Zemax trace.

## The design

Parent paraboloid R = -152.4 mm, conic -1 (parent focal length 76.2 mm). The file puts the mirror's surface decentred by
-152.4 mm in y (`SCBD`), and an aperture of radius 25.4 mm decentred by +152.4 mm (`OBDC`), so a beam on the
axis meets the paraboloid 152.4 mm from its axis. A -90 degree coordinate break follows, and the
image is 76.2 mm after the mirror. The reflected focal length (RFL) is 152.4 mm.

## Fields

Thorlabs' file has one field, at 0 deg. Zemax is given 0, 0.0045 and 0.009 deg:
`own_fields.set_fields` with `add_missing_fields` (`make_zemax_reference.set_own_fields`) sets the
file's field to 0 deg and adds the other two, every value read back, on every load. Optiland is
given the same three fields (`optiland_fields.py`, in `analyze_zmx` and `compare_optiland`), and
RayCrafter imports a copy of the file with them (`compare_raycrafter.import_system`).

**Why these two (Rob, 2026-12-23).** The evaluation first added 1 degree. There Zemax's wavefront
is 21.7 waves RMS and its spot 287.6 um: no diffraction number means anything, and
an OAP is not used so far off its axis. Zemax's own field scan (`optiland_analysis/zemax_comparison.json`,
`own_fields.scan`) is linear in field: 1.1049 waves at 0.05 degree (22.10 waves per degree; 21.73 at 1 degree). So 0.0045 and 0.009 degree give about
0.099 and 0.199 waves RMS, a Strehl ratio of about 0.68 and 0.21: a small field where the
mirror is near the diffraction limit, and one where it is clearly not. 1 degree is retired from
the scores at every date (`progress/retired.json`). Until Zemax is run on the new fields, the
page shows the old run at 0 degree only.

## Expected (by geometry; not yet confirmed by Zemax)

For a collimated beam on the axis the reflected rays all meet at one point: RMS spot 0 on
axis (a paraboloid has no spherical aberration for a collimated beam at any offset). Off the axis
the spot shows coma. Optiland, which reads the `SCBD` decentre itself since 0.7.0 (upstream issue 5; until then
`zemax_text` expanded it into a coordinate break), puts every on-axis ray at y = -152.4 mm,
z = 76.2 mm in front of the mirror's vertex plane (its parent focal point); tests/test_unit/test_thorlabs_oap.py checks this.

**Pass:** Zemax reads the file with no warning; the on-axis RMS spot is under 0.01 um; the
focus is where the test says; and RayCrafter and Optiland agree with Zemax on the spots off the axis.
Optiland 0.6.3 as released (without our `SCBD` expansion) ignored the decentre, so the beam met
the paraboloid on its own axis and the aperture was in the wrong place. RayCrafter (since raycrafter #376) imports the file; it is given the same fields, written into
a copy of the file so that its import places each beam (`compare_raycrafter.import_system`). Both are results
to show, per CLAUDE.md "Failures must be prominent".


## Geometric MTF ([raycrafter #551](https://github.com/raycrafter-optical-design/raycrafter/issues/551), [#560](https://github.com/raycrafter-optical-design/raycrafter/issues/560))

RayCrafter (dev since raycrafter #551) gives a geometric MTF, from where the rays land, multiplied
by the diffraction limit. Zemax's Geometric MTF is asked for at every field (`sampling.geometric_mtf`):
to 300 cycles/mm (the cutoff is 545), a 128 x 128 pupil of rays, and "Multiply by
diffraction limit" set on through the ZOS-API (`zemax_settings.geometric_mtf_analysis`; its setting
names are not yet checked in Zemax). At 0.009 degree the spot (RMS radius about 2.55 um,
Airy radius 2.24 um at f/3.33) is too small for the rays alone to give the
diffraction MTF, so the two MTFs differ, and the geometric one is checked on its own.

**Expected (RayCrafter dev 7c4b9fcb, which has #551):** RMS wavefront 0.099 and 0.199 waves,
Strehl ratio 0.679 and 0.207 at 0.0045 and 0.009 degree. At 200 cycles/mm, tangential,
diffraction MTF 0.421 / 0.171 and geometric MTF 0.263 / 0.075 at the two fields; geometric at 100
and 300 cycles/mm: 0.648 / 0.372 and 0.047 / 0.016. On the axis the geometric MTF is the
diffraction limit, 0.540 (tangential) and 0.541 (sagittal) at 200 cycles/mm: Zemax's would be near 1 there if the diffraction limit
were not applied, so the axis shows that the setting took.

**Pass:** `compare_raycrafter` (with a RayCrafter that has #551) writes
`geometric_mtf_worst_difference` for each field in `raycrafter_analysis/zemax_comparison.json`:
within 0.03 at every one of RayCrafter's frequencies up to Zemax's 300 cycles/mm, both
azimuths, at every field.
