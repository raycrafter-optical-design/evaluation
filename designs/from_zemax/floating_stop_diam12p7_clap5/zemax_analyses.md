# Zemax analyses: a floating stop whose clear aperture is smaller than its semi-diameter

The pair of `../floating_stop_diam5_clap12p7/` (raycrafter #557): the same file with the stop's
fixed semi-diameter 12.7 mm (`DIAM 12.7 1`, the lens's rim, as Save ZMX writes it) and its clear
aperture made 5 mm (`CLAP 0.0 5.0`). Read, run and judged as described there. Run on 2026-12-23: Zemax fills DIAM, as for the
pair (its "Result").

Here the two answers differ also in the rays stopped: if Zemax fills the semi-diameter, real
aiming puts the rim at 12.7 mm and the 5 mm clear aperture stops rings 5 to 12 (5.29 mm and
out), 408 of the 469 rays of each field (61 get through).

## Expected

| If Zemax fills | Rays reach on the stop | EPDI | Rays stopped | Ray (0, 1) at the image, y (0 / 5 mm object) |
|---|---|---|---|---|
| DIAM | 12.700 mm | 25.4 mm | 408 | stopped |
| CLAP (as Optiland and RayCrafter) | 5.000 mm | 10.0 mm | 0 (or the outer ring, 72, on the rim) | -0.1820 / -10.0368 mm |

Optiland 0.7.1 aims at the 5 mm clear aperture (its paraxial EPD is 25.4 mm); RayCrafter's import
(dev b33f3158) leaves the stop unfilled and reaches 5.000 / 4.996 mm on it, -0.1820 / -10.0366 mm at
the image.

**Pass:** as for the pair; `floating_stop_fill` also says whether the rays stopped are as predicted.
