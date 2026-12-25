"""The ray diagram ``compare_raycrafter`` draws for a file Optiland refuses."""

from types import SimpleNamespace

from matplotlib.figure import Figure

from evaluation_tools.from_zemax import compare_raycrafter


def test_an_element_without_a_diameter_is_drawn_by_its_rays(monkeypatch, tmp_path):
    """An ideal lens of no given size has no clear diameter (None): it stopped the drawing of
    double_pass_relay_1300nm (evaluation #5)."""
    figure = Figure()
    axes = figure.subplots()
    axes.plot([-10.0, 100.0], [4.0, 4.0])
    monkeypatch.setattr(compare_raycrafter, "ray_diagram", lambda bench: figure)
    elements = [
        SimpleNamespace(front_z_mm=0.0, clear_diameter_mm=None),
        SimpleNamespace(front_z_mm=50.0, clear_diameter_mm=6.0),
    ]
    bench = SimpleNamespace(elements=elements, image_z_mm=100.0)

    compare_raycrafter.layout_figure(bench, tmp_path)

    assert axes.get_ylim() == (-5.0, 5.0)  # 1.25 times the ray at 4 mm, above the 3 mm lens
