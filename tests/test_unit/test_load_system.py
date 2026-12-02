"""Tests for preparing Zemax files for Optiland: unfolding a fold, and the thin-lens patch."""

from optiland.interactions.thin_lens_interaction_model import ThinLensInteractionModel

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


def test_the_thin_lens_patch_can_be_switched_off_again():
    load_system.use_thin_lens_patch(True)
    patched = ThinLensInteractionModel.interact_real_rays
    load_system.use_thin_lens_patch(False)
    released = ThinLensInteractionModel.interact_real_rays
    load_system.use_thin_lens_patch(True)

    assert patched is load_system._interact_real_rays_fixed
    assert released is load_system._ORIGINAL_INTERACT_REAL_RAYS
    assert patched is not released
