"""The Zemax reader fails on a file in which a flat surface's conic constant is picked up
(issue 57 in ``optiland_issues_found.md``). Needs only Optiland::

    uv run python upstream/repro_flat_surface_conic_pickup.py

The reader makes a flat ``STANDARD`` surface a ``Plane``, which has no conic constant, and then
adds the file's ``PKUP`` (conic pickup) on it, which reads ``geometry.k`` of the source. The load
raises ``AttributeError``. It should load: a pickup from a flat surface of conic 0 changes nothing.

Below: a plane parallel plate whose back face picks up the conic of its flat front face, and the
same file without the pickup.
"""

import tempfile
from importlib.metadata import version
from pathlib import Path

from optiland.fileio import load_zemax_file

PICKUP = "  PKUP 1 1.0 0\n"

ZMX = """VERS 140730 64 26155
MODE SEQ
UNIT MM X W X CM MR CPMM
ENPD 10
GCAT SCHOTT
WAVM 1 0.5875618 1
PWAV 1
FTYP 0 0 1 1 0 0 0
YFLN 0 0
SURF 0
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ INFINITY
SURF 1
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ 4
  GLAS N-BK7 0 0 1.5168 64.17 0 0 0 0 0 0
  STOP
SURF 2
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
{pickup}  DISZ 100
SURF 3
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ 0
"""


def load(label: str, pickup: str, folder: Path) -> None:
    """Write the file, load it and print what happens."""
    path = folder / "pickup.zmx"
    path.write_text(ZMX.format(pickup=pickup))
    try:
        optic = load_zemax_file(str(path))
    except AttributeError as error:
        print(f"{label}: AttributeError: {error}")
    else:
        print(f"{label}: loads, {len(optic.surfaces)} surfaces")


print("optiland", version("optiland"))
with tempfile.TemporaryDirectory() as folder:
    load("conic picked up from a flat surface (should load)", PICKUP, Path(folder))
    load("control, no pickup                  (should load)", "", Path(folder))
