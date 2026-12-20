# Zemax analyses: control for `mirror_fixed_diam_no_aperture` (raycrafter #272)

The same file as `../mirror_fixed_diam_no_aperture/` with one added line on the mirror (surface 2),
`CLAP 0.0 5.0 0.0`: a circular clear aperture of radius 5 mm, the DIAM's size. Read, run and judged
as described there.

**Pass:** 378 of the 469 rays of each field have `vignetteCode` != 0 (91 through), RMS spot
0.782 um on axis and 1.669 um at 1 deg (RayCrafter: 91 through, the same spot). If Zemax does not
stop 378 here, the check's assumptions (hexapolar rings, 0.875 mm apart) are wrong: do not read the
no-aperture result.

## Result (Zemax run of 2026-12-20)

**Zemax clips.** Both files stop the same 378 of 469 rays at the mirror, and their spots are equal
(`spot.txt`: 0.670 / 1.395 um at 0 / 1 deg). The prescription lists the no-aperture mirror as
"Floating Aperture, Maximum Radius 5". RayCrafter now gives such a mirror that aperture
(raycrafter 22e4a0e, #272 closed).
