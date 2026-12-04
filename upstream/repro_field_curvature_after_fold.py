"""FieldCurvature reports 0 for a system with a fold (issue 24 in ``optiland_issues_found.md``).
Needs only Optiland (0.6.3; unchanged on master cd0a7569)::

    uv run python upstream/repro_field_curvature_after_fold.py

A singlet then a 45 degree mirror and an image surface rotated to face the mirror's output is
the same system as the unfolded one (mirror and rotation only change the global frame). The
field curvature must therefore be the same: -0.651 (tangential) and -0.396 (sagittal) at the
5 degree field. ``analysis.FieldCurvature`` intersects the parabasal rays with the image plane in
global coordinates, so after the fold it finds nothing and reports 0 and 0.
(``GridDistortion`` has the same fault on 0.6.3 and is fixed on master by PR #1217.)
"""

import numpy as np
from optiland import analysis
from optiland.optic import Optic


def build(fold):
    o = Optic()
    o.surfaces.add(index=0, thickness=np.inf)
    o.surfaces.add(index=1, x=0, y=0, z=0, is_stop=True)
    o.surfaces.add(index=2, z=10, radius=60, material="N-BK7")
    o.surfaces.add(index=3, z=14, radius=-60)
    if fold:
        o.surfaces.add(index=4, z=30, ry=np.pi / 4, material="mirror")
        o.surfaces.add(index=5, z=30, x=-41.5, ry=-np.pi / 2)
    else:
        o.surfaces.add(index=4, z=71.5)
    o.set_aperture("EPD", 5)
    o.fields.set_type("angle")
    o.fields.add(y=0)
    o.fields.add(y=5)
    o.wavelengths.add(0.587, is_primary=True)
    return o


for fold in (False, True):
    o = build(fold)
    print(
        "GridDistortion max distortion %:", float(analysis.GridDistortion(o).data["max_distortion"])
    )  # 0.217, then 99.4
    print(
        "fold" if fold else "no fold",
        [float(np.ravel(a)[-1]) for a in analysis.FieldCurvature(o).data[0]],
    )  # -0.651, -0.396, then 0, 0
