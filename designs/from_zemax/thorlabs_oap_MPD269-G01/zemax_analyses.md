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
the spot shows coma. Optiland, with `SCBD` expanded into a coordinate break by
`zemax_text.expand_surface_tilts` (upstream issue 5), puts every on-axis ray at y = -152.4 mm,
z = 76.2 mm in front of the mirror's vertex plane (its parent focal point); tests/test_unit/test_thorlabs_oap.py checks this.

**Pass:** Zemax reads the file with no warning; the on-axis RMS spot is under 0.01 um; the
focus is where the test says; and RayCrafter and Optiland agree with Zemax on the 1 degree spot.
Optiland read as released (without the `SCBD` expansion) ignores the decentre, so the beam meets
the paraboloid on its own axis and the aperture is in the wrong place. RayCrafter refuses the file
("The curved mirror at surface 2 is tilted or decentred (SCBD); RayCrafter's curved mirrors are on
the axis, at normal incidence.", at the pinned commit): a Fail row, shown first on the page and
counted on the landing page (`compare_raycrafter` records it without a Zemax run). Both are results
to show, per CLAUDE.md "Failures must be prominent".
