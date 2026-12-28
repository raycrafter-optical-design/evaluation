# Zemax analyses: TWINKLE tube lens, exported by RayCrafter

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`.

## The design

The TWINKLE tube lens imported into RayCrafter with its fold mirror and curved image and exported again: 0, 0.5 and 1 degree at 920 nm.

The beams start at z = 0, 120 mm in front of the fold mirror, and pivot at the front of the first tube lens (z = 270), where the
file's stop used to be. Until 2026-12-21 the project put its source plane there, behind the mirror, which RayCrafter refuses since
raycrafter #486 (it opened such a file with the source moved to z = 0). The export now writes the pivot as a virtual stop
(raycrafter #433): a flat surface 1 at the lens, with a thickness of -270 mm back to the source plane, in front of the fold. The
run of 2026-12 on the old export, with the stop on the lens, is in the git history, commit ce244c057
(`superseded/6dc820f2_39f09504/`); Zemax must give the same chief rays as it.

**Pass (the virtual stop through a fold):** chief rays at the image within 1e-4 mm of 0, 3.305403 and 6.608777 mm (RayCrafter;
that run gave 3.3054029 and 6.6087766). **Fail:** near 3.305722 and 6.610779 mm, the beams pivoting at the source
plane instead.

## What is tested ([raycrafter #159](https://github.com/raycrafter-optical-design/raycrafter/issues/159))

A fold out of the side plane and a curved image, read and written again by RayCrafter. The mirror clips the beam off axis.

## Footprint diagram ([raycrafter #238](https://github.com/raycrafter-optical-design/raycrafter/issues/238))

Zemax's Footprint Diagram (all fields, the primary wavelength) at surface 6, the front of the first tube lens, where the beams pivot (element 1), as `as_exported/footprint_surface_6.txt` (Ray X and Y Min and Max, Max Radius), and the rays round the rim of each field's pupil traced to it (`footprint_rim_rays_surface_6.csv`, the same 121 pupil points as RayCrafter's `Bench.footprint_diagram`). The galvo mirror is 150 mm before the lens, so a scanned beam is shifted and clipped by the mirror before it reaches the lens: a footprint where rays are stopped earlier than the surface, which tests that both programs lose the same rim rays. Tests `Bench.footprint_diagram`. Only the surfaces named in `zemax_analyses.json` (`footprint`) are done; a fold mirror cannot be (RayCrafter's footprint declines a tilted face), nor can a design whose cut beam is compared ray by ray (`cut_beam`).

## Result (Zemax run of 2026-12-21)

A pass for the rebuild: Zemax's chief rays at the image are 0, 3.3054029 and 6.6087766 mm, as in
the run before it, and RayCrafter's to 2e-14 mm. Zemax's output differs from that run only where
the beams start: the entrance pupil position (0, was 270 mm) and the path lengths. The footprint at
the lens front matches.

Match: the three distortion rows. Zemax's distortion is -0.0511 % f-tan at the edge; RayCrafter gave
-0.0236 % until its distortion grid kept the selected beam's offset at every angle, so that its beams
did not pivot at the lens (raycrafter #490, fixed). With the grid's beams pivoted, RayCrafter gives
-0.0511 %, as Zemax does (pin dfccea4).
