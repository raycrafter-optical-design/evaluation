"""Tests for preparing Zemax files for Optiland: unfolding a fold, and the patches Optiland no
longer needs."""

import numpy as np
from optiland.optic import Optic
from optiland.rays import RealRays

from evaluation_tools.from_zemax import load_system

FOLDED = """VERS 240103
SURF 0
  TYPE STANDARD
  DISZ 10
SURF 1
  TYPE COORDBRK
  DISZ 0
SURF 2
  COMM M1
  TYPE STANDARD
  GLAS MIRROR 0 0 1.5 40 0 0 0 0 0 0
  DISZ 0
SURF 3
  TYPE COORDBRK
  DISZ -5
SURF 4
  TYPE STANDARD
  DISZ -10
DMFS
"""


def test_unfolding_drops_the_coordinate_breaks_and_turns_thicknesses_positive():
    text = load_system.unfold_text(FOLDED)

    assert "COORDBRK" not in text and "MIRROR" not in text
    assert "COMM fold mirror (unfolded)" in text
    surfaces = text.split("SURF ")[1:]
    assert [surface.split()[0] for surface in surfaces] == ["0", "1", "2"]
    # The mirror's dummy carries the second break's thickness; the next surface turns positive.
    assert "DISZ 5.0" in surfaces[1] and "DISZ 10.0" in surfaces[2]
    assert text.rstrip().endswith("DMFS")


def test_optilands_thin_lens_keeps_a_ray_travelling_towards_minus_z():
    # Why load_system has no thin-lens patch any more (evaluation#21, released in Optiland 0.7.0):
    # 0.6.3 sent such a ray back the way it came (N > 0), as after a fold mirror.
    optic = Optic()
    optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
    optic.surfaces.add(index=1, surface_type="paraxial", f=12.5, thickness=12.5, is_stop=True)
    optic.surfaces.add(index=2)
    rays = RealRays(
        x=[1.0], y=[0.0], z=[0.0], L=[0.0], M=[0.0], N=[-1.0], intensity=[1.0], wavelength=[0.55]
    )
    out = optic.surfaces[1].interaction_model.interact_real_rays(rays)

    assert float(np.asarray(out.N)[0]) < 0
    assert float(np.asarray(out.L)[0]) < 0  # bent towards the axis: a converging lens


def test_the_prepared_file_keeps_ignored_surfaces_and_surface_tilts(tmp_path):
    # Optiland 0.7.0 reads both itself (evaluation#48, #23), so the file is passed on as it is.
    source = tmp_path / "lens.zmx"
    text = FOLDED.replace(
        "SURF 4\n", "SURF 4\n  HIDE 0 0 0 0 0 1 0 0 0 0\n  SCBD 1 0 0 0 0 5 0 0\n"
    )
    source.write_text(text, encoding="utf-8")

    prepared = load_system.prepare_zmx(source, tmp_path / "work").read_text(encoding="utf-8")

    assert prepared == text
