# Zemax analyses: an ideal lens into water, F, d and C light

What Zemax is asked for and why. The settings are in `zemax_analyses.json`. A person runs
`evaluation_tools/from_zemax/make_zemax_reference.py` (`RUN_ZEMAX.md` beside it); this design is picked up
by `--pending`. Nothing is set by hand in OpticStudio, and the script needed no new step: every run already
saves the Seidel Coefficients window's text (`as_exported/seidel.txt`, the `seidel` scan), and
`from_zemax/zemax_seidel.py` reads it (S1 to S5 from its waves table, CL and CT from its mm table; the new
reading of CL and CT is written against the text of the earlier runs, not yet against one with a Paraxial surface).

## The design

An ideal (paraxial) lens of f = 100 mm with water behind it, under a 10 mm collimated beam in the F, d and C lines
(486.13, 587.56 and 656.27 nm; d is the primary), fields 0 and 3 degrees; the image plane at the paraxial focus of the
d line in water (z = 143.34 mm). The source is at the lens, so RayCrafter's optic has the object space in water too
(its optic puts the medium behind the first element in front of it when the source gap is zero); the export writes
the same, a model glass fitted to the water's index at the three lines on the object and the `PARAXIAL` surface.
Rebuilt by `uv run python -m evaluation_tools.from_raycrafter.seidel_ideal_designs`.

## What is tested ([raycrafter #232](https://github.com/raycrafter-optical-design/raycrafter/issues/232), part 3)

The axial colour of an ideal lens in a medium, which RayCrafter gives (CL = h (dn' u' - dn u)) and Zemax may not describe.

Compared by `from_raycrafter/seidel_ideal_comparison.py` (`"compare_seidel_ideal"` in `design.json`; rows in
`pages/seidel_ideal_section.py`): per surface and summed S1 to S5, CL and CT, Zemax's rows paired in order with
RayCrafter's (one Zemax surface for each RayCrafter row, then the image).

## Expected (RayCrafter, branch `seidel-ideal-232` of raycrafter, not yet on dev; mm)

| Surface | S1 to S5 | CL | CT |
|---|---|---|---|
| Paraxial f = 100 mm (Zemax STO), and the sum | 0 | +1.121066e-3 mm | 0 |

RayCrafter's CL = h (dn u - dn' u'), with dn the index at the shortest wavelength (F) less that at the longest (C):
in water the focus moves by f (n'_F - n'_C) = CL / (n' u'^2), as raycrafter's `test_seidel_ideal_lens` checks.
RayCrafter's CL and CT are in Zemax's sign since raycrafter 9f839931 (#232): the earlier runs of this repository
(refractor_achromat_12in_f4, the triplets, the SCT designs, virtual_stop_US08964096-2) had them negated, and match
Zemax's rows once turned. Until the pin moves past 9f839931 the pinned RayCrafter gives the old sign. Zemax may
print 0 for the Paraxial surface (as it does in `immersion_ideal_lens_into_water`, one wavelength); then the sums
as printed differ from RayCrafter's by that row, which the page names. It is not known which wavelengths Zemax
takes for CL and CT (RayCrafter: the shortest and longest, F and C here).

## Pass

Each term of each real surface, and of the sums, within 1 % or 1e-6 mm, whichever is larger
(`tolerances.SEIDEL_IDEAL`). **A term that agrees only with RayCrafter's sign turned over is a sign slip, named,
not a pass.** The Paraxial surface's row is reported, not scored: OpticStudio's help lists "paraxial" among the
surfaces its Seidel analysis does not describe adequately, and earlier runs print "Surface N is an unsupported type"
and zeros for it. A nonzero row would not be a failure of RayCrafter's trace, but it is named on the page and
changes the sums as printed; the sums are compared with the Paraxial rows left out as well as in.
