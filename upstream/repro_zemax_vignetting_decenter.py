"""Optiland's Zemax reader ignores the vignetting decenter (VDX, VDY) and the vignetting angle
(VAN) of a field: the pupil window it traces is not Zemax's (issue 36 in ``optiland_issues_found.md``).
Needs only Optiland (tested with 0.6.3)::

    uv run python upstream/repro_zemax_vignetting_decenter.py

OpticStudio maps a normalised pupil coordinate (px, py) of a field to the entrance pupil as

    px' = VDX + (1 - VCX) * px          py' = VDY + (1 - VCY) * py

(after turning by VAN). Optiland's reader keeps VCX and VCY as the field's ``vx`` and ``vy`` and
prints "Warning: Vignette decentering is not supported." for VDX and VDY, so a ray traced at
py = -1, 0, 1 meets the stop at 0.8 * py instead of -0.2 + 0.8 * py. The pinned 0.6.3 has a second
fault: it applies the compression twice (the pupil is scaled by 0.8 squared), which main fixed
(PR #937, unreleased). On US08964096-2, 23 degrees, only 143 of 331 rays pass in Optiland, all 331
in Zemax.

A planar stop 5 mm in radius at the first surface (so the pupil coordinates map straight onto
it), a 10 degree field with VDY = -0.2 and VCY = 0.2: Zemax's rays at py = -1, 0, 1 meet the stop
at y = -5, -1, +3 mm; Optiland 0.6.3 gives -3.2, 0, +3.2 mm and main -4, 0, +4 mm (and
with the patch in upstream/patches/zemax_vignetting_decenter.master.patch, Zemax's).
"""

import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import load_zemax_file

ZMX = """VERS 140730 64 26155
MODE SEQ
UNIT MM X W X CM MR CPMM
ENPD 10
WAVM 1 0.5875618 1
PWAV 1
FTYP 0 0 2 1 0 0 0
XFLN 0 0
YFLN 0 10
VDXN 0 0
VDYN 0 -0.2
VCXN 0 0
VCYN 0 0.2
VANN 0 0
SURF 0
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ INFINITY
SURF 1
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ 50
  DIAM 5 1 0 0 1 ""
  STOP
SURF 2
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ 0
  DIAM 20 1 0 0 1 ""
"""

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "window.zmx"
    path.write_text(ZMX)
    optic = load_zemax_file(str(path))

stop = optic.surfaces[1]
print("field vx, vy (VCX, VCY):", [(field.vx, field.vy) for field in optic.fields])
for pupil_y in (-1.0, 0.0, 1.0):
    optic.trace_generic(Hx=0.0, Hy=1.0, Px=0.0, Py=pupil_y, wavelength=0.5875618)
    y_at_stop = float(np.ravel(stop.y)[0])
    zemax_y = 5.0 * (-0.2 + (1 - 0.2) * pupil_y)
    print(
        f"py = {pupil_y:+.0f}: Optiland y at the stop {y_at_stop:+.3f} mm, Zemax's window {zemax_y:+.3f} mm"
    )
