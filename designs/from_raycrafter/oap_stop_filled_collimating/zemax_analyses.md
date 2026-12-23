# Zemax analyses: Collimating off-axis parabola as the stop the fields fill, 90 degrees, RFL 50.8 mm

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Run on 2026-12-21 (OpticStudio 24.1.3, `run.json`) and compared on the design's page.

## The design

The mirror of `oap_collimating_90deg` (RFL 50.8 mm, 25.4 mm across, turned round to collimate,
at z = 150 mm), made the stop, with the fields filling it: object points on the parent's focus
and 0.5 mm beside it (finite object, source plane on the focus, z = 99.2 mm; NA 0.1 as set, which
filling the stop replaces), 550 nm. The light leaves collimated; the image plane is 100 mm along
the path behind the mirror (z = 250 mm), and the file has Afocal Image Space ticked. Rebuilt by
`uv run python -m evaluation_tools.from_raycrafter.oap_stop_designs`.

## What is tested ([raycrafter #406](https://github.com/raycrafter-optical-design/raycrafter/issues/406))

The stop of a collimating off-axis parabola. The mirror's rim is where the round cylinder of its
diameter about P's line, parallel to the parent's axis, meets the paraboloid. That rim lies in a
plane (parallel to the tangent plane at P, r^2 / (4 f_p) behind it), so seen from the focus it is
an ellipse in the plane across the path at P, off the axis: 13.12 mm either side across the turn,
11.43 mm towards the side the light turns to and 14.82 mm away from it. RayCrafter's stop on an OAP is a disc across the path at P;
for a collimating one it is the disc about the axis that holds that ellipse, 14.8167 mm in
radius, so that the whole face is lit. The fields fill the disc (real ray aiming at the flat
`STOP` surface at P, `FLOA`, `DIAM 14.8167`), and the mirror's aperture (`CLAP 12.7`, `OBDC`)
trims what falls outside the face, in both programs. A round stop of the mirror's radius, as
written before #406, would leave part of the face unlit.

## Expected

RayCrafter, 12 rings (469 rays): 335 rays pass on the focus and 345 at 0.5 mm; the rest are
stopped by the mirror's aperture. RMS radius of the beam where it meets the image plane, about
its centroid: 8.8951 mm and 8.9844 mm; the chief ray at the image at 0 and -0.984252 mm (the
beam leaves at 0.5 / 50.8 rad). The light leaves collimated (afocal RMS 0 on the focus).

**Pass:** no `as_exported:` warning; the same rays stopped (`blocked_rays.py`: none that differ,
bar any within 1e-6 mm of the rim); every ray that passes within 1e-4 mm of RayCrafter's at the
image and 1e-4 in slope (`compare_zemax`); Zemax's afocal RMS spot under 1e-3 mrad on the focus.
**Fail:** different rays stopped, in a band at the rim: Zemax fills a different disc (it did not
take `DIAM` of the flat stop as the disc its real aiming fills). **Expected to fail**, as for
`oap_collimating_90deg`: the focal length row (Zemax gives the parent's focal length).
