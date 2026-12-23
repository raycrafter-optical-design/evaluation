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


def test_curves_that_agree_within_the_scale_are_drawn_on_an_axis_of_that_scale() -> None:
    # paraxial_excitation_chamber: field curvature 2e-5 mm apart, S 0.026 mm. Fitted to the
    # curves, the axis made a match look like a gap between two flat lines.
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from evaluation_tools.from_zemax.compare_optiland import at_least_scale

    figure, axes = plt.subplots()
    axes.plot([0, 5], [-0.08434, -0.08434])
    axes.plot([0, 5], [-0.08436, -0.08436])
    at_least_scale(axes, 0.026)
    low, high = axes.get_ylim()
    assert high - low >= 2 * 0.026 - 1e-12
    assert low < -0.08436 and high > -0.08434

    # curves further apart than S keep matplotlib's own axis
    apart_figure, apart = plt.subplots()
    apart.plot([0, 5], [0.0, 0.0])
    apart.plot([0, 5], [1.0, 1.0])
    before = apart.get_ylim()
    at_least_scale(apart, 0.026)
    assert apart.get_ylim() == before
    plt.close(figure)
    plt.close(apart_figure)


def test_figures_are_lettered_in_the_sites_serif_with_a_font_for_every_character() -> None:
    import matplotlib

    from evaluation_tools import plot_style

    plot_style.use_site_lettering()
    families = matplotlib.rcParams["font.family"]
    assert families[0] in plot_style.SITE_FONTS[:-2] or families[0].startswith("DejaVu")
    assert families[-1] == "DejaVu Sans"  # the last fallback, which has every character used
    assert "sans-serif" not in families
