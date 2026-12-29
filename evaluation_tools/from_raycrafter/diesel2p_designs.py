"""The Diesel2p two-photon mesoscope (RayCrafter's instrument at its defaults), so it can be rebuilt.

- ``diesel2p``: one scan path of the microscope, from the X galvo to 0.5 mm deep in sea water: a
  relay, the Y galvo, a scan lens, a polarising cube, a tube lens, an objective and a coverslip.
  A Gaussian beam at 910 nm, 5.33 mm wide at 1/e² and cut at 8 mm; the scan is
  2.5 mm each way at the sample, 3 x 3 scan points.

The lenses are the published ones: Yu, C.-H., Stirman, J. N., Yu, Y., Hira, R. & Smith, S. L.,
"Diesel2p mesoscope with dual independent scan engines for flexible capture of dynamics in
distributed neural circuitry", Nature Communications 12, 6639 (2021),
doi 10.1038/s41467-021-26736-4, Supplementary Figures 2 to 4 (CC BY 4.0). The galvos are
Thorlabs parts that stand for the microscope's own.

Run from the repository root to write the ``.raycrafter`` (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.diesel2p_designs
"""

from __future__ import annotations

from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
NAME = "diesel2p"
INSTRUMENT = "diesel2p"


def diesel2p() -> Bench:
    """RayCrafter's Diesel2p on an empty bench, with the light it brings (module docstring)."""
    bench = Bench(empty=True)
    bench.add_instrument(INSTRUMENT)
    return bench


def main() -> None:
    """Write the design's project."""
    folder = FROM_RAYCRAFTER / NAME
    folder.mkdir(exist_ok=True)
    diesel2p().save_project(folder / f"{NAME}.raycrafter")


if __name__ == "__main__":
    main()
