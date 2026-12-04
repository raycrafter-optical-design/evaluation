"""Optiland's Zemax reader ignores thickness solves, so the stored thickness stays where a
solve (here a marginal ray height solve, ``MAZH``) would have moved it (issue 37 in
``optiland_issues_found.md``). Needs only Optiland (tested with 0.6.3)::

    uv run python upstream/repro_zemax_thickness_solve.py

OpticStudio solves a thickness on loading the file; the number stored after ``DISZ`` is only the
last result. A file whose glass data has changed since (or one edited by hand) gives a different
thickness in OpticStudio. On the Zemax design US08964096-2 the image distance stored is
37.184511 mm and OpticStudio 2024 R1.03 used 37.184420 mm (global z of the image surface, in
``surfaces.csv``), 9.1e-5 mm less. ``MAZH 0 0.7`` there is a marginal ray height solve for a
height of 0 at pupil zone 0.7: traced with OpticStudio's glass data, the real ray at zone 0.7
crosses the axis 9.09e-5 mm in front of the stored image position, as OpticStudio used (9.10e-5).

Below: a singlet with the image distance stored as 100 mm and ``MAZH 0 0.7`` on it. The
zone 0.7 ray crosses the axis about 4.1 mm in front of that, and OpticStudio (as on
US08964096-2) would move the image there when it loads the file. Optiland keeps 100 mm, so
the ray meets the image at a height of -0.148 mm. (Optiland has thickness solves of its own,
``optiland.solves``, and ``Optic.image_solve()``; the reader does not create them.)
"""

import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import load_zemax_file

STORED_IMAGE_DISTANCE_MM = 100.0

ZMX = f"""VERS 140730 64 26155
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
  CURV 1.0E-2 0 0 0 0 ""
  DISZ 4
  GLAS N-BK7 0 0 1.5168 64.17 0 0 0 0 0 0
  DIAM 6 1 0 0 1 ""
  STOP
SURF 2
  TYPE STANDARD
  CURV -1.0E-2 0 0 0 0 ""
  DISZ {STORED_IMAGE_DISTANCE_MM}
  MAZH 0 7.0E-1
  DIAM 6 1 0 0 1 ""
SURF 3
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ 0
  DIAM 1 0 0 0 1 ""
"""

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "solve.zmx"
    path.write_text(ZMX)
    optic = load_zemax_file(str(path))

print("image distance stored in the file:", STORED_IMAGE_DISTANCE_MM, "mm")
print(
    "image distance in Optiland:      ", float(np.ravel(optic.surfaces.get_thickness(2))[0]), "mm"
)
optic.trace_generic(Hx=0.0, Hy=0.0, Px=0.0, Py=0.7, wavelength=0.5875618)
image = optic.surfaces[-1]
print(
    "height of the zone 0.7 ray at the image:",
    float(np.ravel(image.y)[0]),
    "mm (a solve would make it 0)",
)
