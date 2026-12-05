"""The marks of a spot diagram: the reference is a ring underneath, the tool a dot on top."""

from evaluation_tools.plot_style import (
    OPTILAND_SPOT_MARKS,
    RAYCRAFTER_SPOT_MARKS,
    ZEMAX_SPOT_MARKS,
)


def test_zemax_spots_are_hollow_rings_larger_than_and_under_the_tool_dots() -> None:
    assert ZEMAX_SPOT_MARKS["mfc"] == "none"
    assert ZEMAX_SPOT_MARKS["mew"] > 0
    for tool in (RAYCRAFTER_SPOT_MARKS, OPTILAND_SPOT_MARKS):
        assert "mfc" not in tool
        assert ZEMAX_SPOT_MARKS["ms"] > tool["ms"]
        assert ZEMAX_SPOT_MARKS["zorder"] < tool["zorder"]


def test_a_dot_in_each_ring_shows_both_colours() -> None:
    # The ring's inner radius must be wider than the dot, or the dot would cover the hole.
    inner_diameter = ZEMAX_SPOT_MARKS["ms"] - ZEMAX_SPOT_MARKS["mew"]
    assert inner_diameter > RAYCRAFTER_SPOT_MARKS["ms"]
