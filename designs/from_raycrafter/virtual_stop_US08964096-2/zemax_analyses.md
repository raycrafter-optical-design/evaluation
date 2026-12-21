# Zemax analyses: Beams pivoting inside the lens, written with a virtual stop (US 8,964,096 example 2)

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. Not yet run.

## The design

The F/1.5 patent lens of `designs/from_zemax/US08964096-2`, imported into RayCrafter as it is.
Its stop is in air in the middle of the lens, and its ray aiming is off, so Zemax aims each beam
through the centre of the paraxial entrance pupil, 29.591 mm behind the first surface. RayCrafter's
imported beams (0, 16 and 23 degrees at 587.56 nm, and the F and C lines on the axis) pivot
there too (`pivot_z_mm`, raycrafter #224). Rebuilt by
`uv run python -m evaluation_tools.from_raycrafter.virtual_stop_designs`.

## What is tested ([raycrafter #433](https://github.com/raycrafter-optical-design/raycrafter/issues/433))

Save ZMX keeps where the beams pivot. The exported file's stop is virtual: surface 1 is a flat
`STOP` in air with no aperture, at the pivot, and its thickness, -29.591 mm, leads back to surface 2,
in the plane of the first lens's front vertex. Nothing is in front of the stop, so Zemax's
paraxial entrance pupil is the stop itself, and with ray aiming off the beams pivot there, as in
the patent file. The real stop in the middle of the lens is written as an ordinary surface.
Before #433 the stop went to the first surface and the beams pivoted there: the 23 degree chief
ray then reaches the image at about 21.00 mm instead of 21.27 mm.

This also shows that Zemax traces a negative thickness in object space as RayCrafter and Optiland
do (Optiland reads both files and gives the same chief rays to 3e-8 mm).

## Expected

The patent file's own numbers in Zemax (`designs/from_zemax/US08964096-2/Zemax_reference_output/
own_fields/fields.csv`): the chief ray at the image at 0, 14.528980 and 21.271456 mm; the
entrance pupil 34.2381 mm across. Here the entrance pupil position is 0 mm (it is surface 1; it is
29.591 mm in the patent file, from its first surface). RayCrafter gives chief rays of 0, 14.528999
and 21.271482 mm, both for the design and for the file read back. The file's pupil is 34.237978 mm
across, Optiland's paraxial value, 1.2e-4 mm less than Zemax's for the patent file, so the spots
may differ from the patent file's by about 0.01 %.

**Pass:** no `as_exported:` warning; the entrance pupil position within 1e-6 mm of 0; each chief
ray within 1e-4 mm of the patent file's in Zemax; the RMS spot radius at each field within 0.1 % of
the patent file's (45.745 um at 23 degrees, `own_fields/field_+23_deg/spot.txt`). **Fail:** a chief
ray at 23 degrees near 21.00 mm (Zemax pivots the beams elsewhere), or an error tracing the negative
thickness. RayCrafter's own rows are as for the patent file (every row Partial, at the level of
rounding).
