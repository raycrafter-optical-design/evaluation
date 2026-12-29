# Zemax analyses: two LSM54-850 scan lenses back to back

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. **Written before any run of Zemax.** A person runs
`evaluation_tools/from_zemax/run_zemax_session.py` (`RUN_ZEMAX.md` beside it); nothing is set by hand in OpticStudio.

## The design

Two of Thorlabs' LSM54-850 scan lenses take the light from one scan mirror's place to the next, at the same size:

- a 10 mm opening (the stop) at the first mirror's place, where evenly lit 4 mm beams at 980 nm cross at 0, 6.5 and 13 degrees;
- the scan lens the usual way round, 19.86 mm behind it;
- the same lens turned round, 127.67 mm behind the first, with the light's focus between the two;
- the image plane at the second mirror's place, 19.86 mm behind the second lens. The light leaves parallel, so the file has
  Afocal Image Space ticked.

Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.scan_lens_pair_designs`; `export_zmx` writes the `.zmx`.

## Why

RayCrafter's search for a relay between scan mirrors tells its user that this pair does better than every design it finds
([raycrafter #608](https://github.com/raycrafter-optical-design/raycrafter/issues/608)). A scan lens turned round, at such angles, had
never been compared with Zemax.

## The vendor's two files

RayCrafter has one surrogate, fitted to rays through the vendor's "Forward" file, and uses its inverse for the lens turned round. Zemax
is given the vendor's "Reverse" file for that one. Both archives go in `designs/blackbox/LSM54-850/vendor/`. `LSM54-850.ZBB` and
`LSM54-850 reversed.ZBB` are two boxes with two names, so one bench can hold both.

Is "Reverse" the same lens met from the other side, and where does it begin? Zemax's probe of 2026-12-04 has 18 rays through it, from object
heights 0, 7 and 14 mm at 850 nm, which leave at up to about 14.5 degrees. The inverse of RayCrafter's surrogate gives each of them within
3e-11 mm, 8e-13 in slope and 3e-8 waves (`python -m evaluation_tools.blackbox.turned_round_check`), if

- the light enters at the box's own surface, which is the lens face on the focus side;
- the vendor's next plane, 53.0 mm behind it, is 4.7 mm *beyond* the other face. It is the thread of the mount, which the Forward
  file has 4.7 mm in front of its box; the lens is 48.3 mm long in both.

The placeholders have these planes (`black_box_export.PLANE_BEFORE_LENS_MM`). Had the 53.0 mm been taken for the lens, the second mirror's
place would be 4.7 mm off.

## Expected (RayCrafter 77055fa0)

| Angle (deg) | RMS wavefront (waves) | Strehl | Strehl, refocused by itself | Rays through, of 331 | Chief ray y (mm) |
|---|---|---|---|---|---|
| 0 | 0.0006 | 1.000 | 1.000 | 331 | 0 |
| 6.5 | 0.0233 | 0.979 | 1.000 | 331 | +0.0519 |
| 13 | 0.0637 | 0.851 | 0.984 | 331 | -0.0388 |

- The wavefront is measured from a plane, as the light leaves. Most of it is a slight divergence: 0.040 and 0.105 dioptres at 6.5 and
  13 degrees. Without it about 0.002 and 0.020 waves are left. Zemax's `zernike_standard.txt` should say so too, with Z4 taken out.
- Behind an ideal f = 40 mm lens at the second mirror, with one focus for the three angles, the Strehl ratios would be
  0.958, 0.996 and 0.953. Zemax is not asked for this; it follows from its wavefronts.
- On the second mirror the beams stay within 0.052 mm of the beam along the axis, 1.3 % of their width.
- The Airy radius is 0.299 mrad. Zemax's Huygens PSF has pixels of 0.01 mrad (in an afocal file it takes
  `huygens_image_delta_um` as mrad).

The numbers first worked out with the search were of a Gaussian beam cut at its 1/e² width of 4 mm: 0.0006, 0.0228 and 0.0622 waves, Strehl
ratios 1.000, 0.980 and 0.857. An evenly lit beam is the harder test. The rays are the same.

## Pass

No warning in `run.json`, in particular none of the black boxes: two, `LSM54-850.ZBB`, then `LSM54-850 reversed.ZBB`. At every angle
all 331 rays get through; the chief ray and the rays one by one are within 1e-6 mm; the RMS wavefront is within 0.001 waves and the Strehl
ratio within 0.01.

- **The rays agree and the wavefront does not:** the reference is another. The exit pupil is at the second mirror's place in both.
- **The rays are off by the same length times their slope:** a plane is in the wrong place; 4.7 mm would be the thread's.
- **The rays differ otherwise:** what the search tells its user rests on the surrogate's inverse, and is to be withdrawn until that is
  explained.
