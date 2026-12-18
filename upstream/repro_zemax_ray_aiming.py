"""Optiland's Zemax reader ignores the file's ray aiming (``RAIM``): a file saved with real ray
aiming is traced with paraxial aiming (issue 38 in ``optiland_issues_found.md``; filed as
optiland#1393, fix in PR #1394). Needs only Optiland (0.6.3 and master 144468dc behave the same)::

    uv run python upstream/repro_zemax_ray_aiming.py

``RAIM 0 <mode> ...``: mode 0 is off, 1 paraxial and 2 real (OpticStudio 2024 R1.03 writes
``RAIM 0 2 ...`` for real aiming, checked in ``own_fields_ray_aiming_real/system.zmx`` of the
Zemax design US08964096-2). With real aiming OpticStudio sends every ray through the stop at the
pupil coordinates asked for, so the chief ray (px = py = 0) of every field crosses the centre of
the stop. Optiland aims by the paraxial entrance pupil, so with pupil aberration the chief ray
misses the stop centre.

A 100 mm singlet with its stop 10 mm behind it, fields 0 and 15 degrees, ``RAIM 0 2``: the
chief ray of the 15 degree field crosses the stop 0.055 mm off its centre in Optiland, 0 in
OpticStudio. On the Zemax design US02158507-1 (stop in front, RAIM 0 2) Optiland's rays at the
image are 0.3 to 0.7 um from OpticStudio's, and 2e-8 mm when ``optic.ray_tracer.set_aiming("robust")``
is set by hand.
"""

import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import load_zemax_file

ZMX = """VERS 140730 64 26155
MODE SEQ
UNIT MM X W X CM MR CPMM
ENPD 10
RAIM 0 2 1 1 0 0 0 0 0
GCAT SCHOTT
WAVM 1 0.5875618 1
PWAV 1
FTYP 0 0 2 1 0 0 0
XFLN 0 0
YFLN 0 15
SURF 0
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ INFINITY
SURF 1
  TYPE STANDARD
  CURV 1.0E-2 0 0 0 0 ""
  DISZ 4
  GLAS N-BK7 0 0 1.5168 64.17 0 0 0 0 0 0
  DIAM 8 1 0 0 1 ""
SURF 2
  TYPE STANDARD
  CURV -1.0E-2 0 0 0 0 ""
  DISZ 10
  DIAM 8 1 0 0 1 ""
SURF 3
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ 90
  DIAM 4.5 1 0 0 1 ""
  STOP
SURF 4
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ 0
  DIAM 20 1 0 0 1 ""
"""

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "aiming.zmx"
    path.write_text(ZMX)
    optic = load_zemax_file(str(path))

print("aiming in Optiland after loading RAIM 0 2:", optic.ray_tracer.ray_aiming_config["mode"])
stop = optic.surfaces[3]
for label, mode in (("as loaded", None), ("set_aiming('robust') by hand", "robust")):
    if mode:
        optic.ray_tracer.set_aiming(mode)
    optic.trace_generic(Hx=0.0, Hy=1.0, Px=0.0, Py=0.0, wavelength=0.5875618)
    height = float(np.ravel(stop.y)[0])
    print(
        f"{label}: chief ray of the 15 degree field crosses the stop at y = {height:+.4f} mm (OpticStudio: 0)"
    )
