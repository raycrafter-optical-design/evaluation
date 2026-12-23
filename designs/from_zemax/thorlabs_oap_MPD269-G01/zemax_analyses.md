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

Thorlabs' file has one field, at 0 deg. Zemax is given 0 and 1 deg: `own_fields.set_fields` with
`add_missing_fields` (`make_zemax_reference.set_own_fields`) sets the file's field to 0 deg and adds
1 deg, every value read back, on every load. Optiland is given the same two fields
(`optiland_fields.py`, in `analyze_zmx` and `compare_optiland`), so both trace 1 deg.

## Expected (by geometry; not yet confirmed by Zemax)

For a collimated beam on the axis the reflected rays all meet at one point: RMS spot 0 on
axis (a paraboloid has no spherical aberration for a collimated beam at any offset). At 1 degree
the spot shows coma. Optiland, which reads the `SCBD` decentre itself since 0.7.0 (upstream issue 5; until then
`zemax_text` expanded it into a coordinate break), puts every on-axis ray at y = -152.4 mm,
z = 76.2 mm in front of the mirror's vertex plane (its parent focal point); tests/test_unit/test_thorlabs_oap.py checks this.

**Pass:** Zemax reads the file with no warning; the on-axis RMS spot is under 0.01 um; the
focus is where the test says; and RayCrafter and Optiland agree with Zemax on the 1 degree spot.
Optiland 0.6.3 as released (without our `SCBD` expansion) ignored the decentre, so the beam met
the paraboloid on its own axis and the aperture was in the wrong place. RayCrafter (since raycrafter #376) imports the file; it is given the same two fields, written into
a copy of the file so that its import places each beam (`compare_raycrafter.import_system`). Both are results
to show, per CLAUDE.md "Failures must be prominent".


## Geometric MTF and the Strehl ratio of about 0 ([raycrafter #560](https://github.com/raycrafter-optical-design/raycrafter/issues/560))

At 1 degree the wavefront is too steep for a diffraction calculation (RMS 21.73 waves in
RayCrafter, 21.63 in Zemax's map): RayCrafter (dev since raycrafter #551) reports its Strehl
ratio as about 0 and gives a geometric MTF, from where the rays land, multiplied by the
diffraction limit. Zemax's Geometric MTF is asked for at both fields (`sampling.geometric_mtf`):
to 15 cycles/mm, a 128 x 128 pupil of rays, and "Multiply by diffraction limit" set on through
the ZOS-API (`zemax_settings.geometric_mtf_analysis`; its setting names are not yet checked in
Zemax). The FFT MTF and the rest keep their settings; the run is pending because the settings
changed, and the earlier run goes to `superseded/`.

**Expected (RayCrafter dev b33f3158), 1 degree:** Strehl ratio 0 (bound 0.00019; Zemax's Huygens
PSF gave 0.000); geometric MTF at 1 / 2 / 3 cycles/mm: tangential 0.443 / 0.149 / 0.044, sagittal 0.388 / 0.128 / 0.040.
On the axis it is the diffraction limit, 0.964 (tangential) and 0.965 (sagittal) at 15 cycles/mm: Zemax's would be 1.000 there if the diffraction
limit were not applied, so the axis shows that the setting took.

**Pass:** `compare_raycrafter` (with a RayCrafter that has #551) writes
`geometric_mtf_worst_difference` for each field in `raycrafter_analysis/zemax_comparison.json`:
within 0.03 at every one of RayCrafter's frequencies up to Zemax's 15 cycles/mm, both azimuths,
at 0 and 1 degree; and `strehl_about_zero` at 1 degree, against Zemax's 0.000.
