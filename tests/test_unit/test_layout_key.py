"""The words under the layout's title say only what is true for the design (#225)."""

import numpy as np

from evaluation_tools.from_zemax.draw_layout import entry_side, layout_key


def surface(glass: str = "", kind: str = "STANDARD") -> dict:
    return {"glass": glass, "type": kind}


def test_a_lens_with_light_from_the_left_names_glass_and_no_mirror_or_ideal_lens() -> None:
    key = layout_key([surface(), surface("N-BK7"), surface(), surface()], np.array([1.0, 0.0]))
    assert key == "light from the left; blue: glass; dashed: image plane"


def test_an_off_axis_parabola_names_its_mirror_and_where_light_comes_in() -> None:
    key = layout_key([surface(), surface("MIRROR"), surface()], np.array([-1.0, -1.0]))
    assert key == "light from the upper right; thick black: mirrors; dashed: image plane"


def test_an_ideal_lens_is_named() -> None:
    assert "brown: ideal lens" in layout_key(
        [surface(), surface(kind="PARAXIAL"), surface()], np.array([1.0, 0.0])
    )


def test_every_side() -> None:
    assert entry_side(np.array([0.0, -1.0])) == "the top"
    assert entry_side(np.array([0.0, 1.0])) == "the bottom"
    assert entry_side(np.array([-1.0, 0.0])) == "the right"
