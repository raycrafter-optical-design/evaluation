# Zemax analyses: a singlet, then an ideal lens

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it); this design is picked up
by `--pending`. Nothing is set by hand in OpticStudio, and the script needed no new step: every run already
saves the Seidel Coefficients window's text (`as_exported/seidel.txt`, the `seidel` scan), and
`from_zemax/zemax_seidel.py` reads it (S1 to S5 from its waves table, CL and CT from its mm table; the new
reading of CL and CT is written against the text of the earlier runs, not yet against one with a Paraxial surface).

## The design

A Thorlabs LA1509-A (f = 100 mm plano-convex, its convex face to the beam: `add_lens`'s usual orientation) is the stop,
under a 12 mm collimated beam of 587.6 nm light, fields 0 and 3 degrees. An ideal (paraxial) lens of f = 150 mm
sits 60 mm behind its back face, and the image plane is at the paraxial focus (z = 103.465 mm). The export writes the
ideal lens as a Zemax `PARAXIAL` surface (surface 3) and the stop on the singlet's front (surface 1). Rebuilt by
`uv run python -m evaluation_tools.from_raycrafter.seidel_ideal_designs`; `export_zmx` writes the `.zmx`.
The singlet sits convex side first; the other way round is not a design here (its coefficients differ).

## What is tested ([raycrafter #232](https://github.com/raycrafter-optical-design/raycrafter/issues/232), part 3)

The signs and sizes of a real singlet's Seidel terms against Zemax's, and what Zemax prints for a Paraxial surface behind it.

Compared by `from_raycrafter/seidel_ideal_comparison.py` (`"compare_seidel_ideal"` in `design.json`; rows in
`pages/seidel_ideal_section.py`): per surface and summed S1 to S5, CL and CT, Zemax's rows paired in order with
RayCrafter's (one Zemax surface for each RayCrafter row, then the image).

## Expected (RayCrafter, branch `seidel-ideal-232` of raycrafter, not yet on dev; mm)

| Surface | S1 | S2 | S3 | S4 | S5 |
|---|---|---|---|---|---|
| LA1509-A front (Zemax STO) | 2.130079e-3 | 9.58367e-4 | 4.311892e-4 | 6.540272e-4 | 4.882614e-4 |
| LA1509-A back (Zemax 2) | 7.22388e-4 | -6.289055e-4 | 5.475203e-4 | 0 | -4.76667e-4 |
| Paraxial f = 150 mm (Zemax 3) | 0 | 0 | 0 | 0 | 0 |
| Sum | 2.852467e-3 | 3.294616e-4 | 9.787095e-4 | 6.540272e-4 | 1.159441e-5 |

CL and CT are 0 (one wavelength). The signs are Welford's: S1 > 0 for a simple positive lens.

## Pass

Each term of each real surface, and of the sums, within 1 % or 1e-6 mm, whichever is larger
(`tolerances.SEIDEL_IDEAL`). **A term that agrees only with RayCrafter's sign turned over is a sign slip, named,
not a pass.** The Paraxial surface's row is reported, not scored: OpticStudio's help lists "paraxial" among the
surfaces its Seidel analysis does not describe adequately, and earlier runs print "Surface N is an unsupported type"
and zeros for it. A nonzero row would not be a failure of RayCrafter's trace, but it is named on the page and
changes the sums as printed; the sums are compared with the Paraxial rows left out as well as in.
