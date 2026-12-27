# Zemax analyses: Light guide, 5 mm core, NA 0.59: two condensers onto a 4 mm detector

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it), which writes
`Zemax_reference_output/`. First run on 2026-12-13 (OpticStudio 24.1.3).

## The design

A 5 mm core fibre end, NA 0.59, at the front focus of an ACL5040U aspheric condenser (flat side to the fibre) with a second ACL5040U behind it, autofocused onto a round 4 mm detector, 555 nm, even radiance within the NA. The image of the core is 1:1, so the detector (4 mm) is smaller than it.

## What Zemax is asked for

One step, `light_guide_rays` (raycrafter #330). Every ray of `light_guide_rays.npz` (262144 rays,
SHA-256 `87a18bf7dfd1500f...`) is traced by the batch ray trace `CreateDirectUnpol` from surface 0, the
fibre face, to the image surface, with ray aiming off, and each ray's raw result (error code,
vignetting code, x, y, z, L, M, N, ...) is written to `as_exported/light_guide_rays_traced.npz`. A ray
with an error is traced to each surface in turn to find which surface stopped it. There are no field
analyses: a light guide has none that mean anything (RayCrafter returns them empty), and the
exported file holds neither the detector nor the guide's light.

## Why a ray set, not Zemax's own sampling

The fibre's radiance is even in the direction sine within its NA, and even over the core. Zemax's
object points spread rays evenly across the pupil plane, that is in tan(theta), which weighs the
cone's edge by cos^4(theta) (RayCrafter's own comment on #330: 15 % at NA 0.39). So the rays are
drawn from the definition of the source (`from_raycrafter/light_guide_rays.py`: a scrambled Sobol
sequence, position uniform by area on the core, direction sines uniform in the disc of radius NA)
and committed, so that Zemax and RayCrafter trace the same rays.

## What is compared

`from_raycrafter/light_guide_throughput.py`. Zemax's throughput is the share of the rays with no
error, no vignetting and x^2 + y^2 <= (D/2)^2 at the image surface (D = 4 mm); its error is
binomial. RayCrafter's is its Light delivered: the share of all the light the guide emits. Two verdict rows: the
throughput (match within 0.5 points, partial within 2) and the same rays traced through RayCrafter's own
optic, the share whose fate differs (match within 0.1 %, partial within 1 %). The losses by place are
a table, with no verdict.

## What RayCrafter gives (pin 192aa4f)

Collected 1.000 of the light the guide emits; delivered of that 0.6385; **throughput 0.639**.
A 1:1 image of a 5 mm core on a 4 mm detector: (4/5)^2 = 0.64, so the area limits it and the lenses lose nothing.
