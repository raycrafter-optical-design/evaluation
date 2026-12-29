"""The layout of every design with a scanner: the scan is drawn, and no tag covers another."""

import itertools
from pathlib import Path

import pytest

pytest.importorskip("raycrafter.core.scan_view")  # from the RayCrafter that draws a scan

from raycrafter import Bench  # noqa: E402
from raycrafter.core.scan_view import scan_views  # noqa: E402
from raycrafter.report.tag_placement import FigureCanvasAgg, tag_box  # noqa: E402

from evaluation_tools.designs import load_json  # noqa: E402
from evaluation_tools.ray_diagram import ray_diagram  # noqa: E402

DESIGNS = Path(__file__).resolve().parents[2] / "designs" / "from_raycrafter"
PROJECTS = [
    path
    for path in sorted(DESIGNS.glob("*/*.raycrafter"))
    if any(element.get("scan") for element in load_json(path)["elements"])
]


@pytest.mark.parametrize("project", PROJECTS, ids=lambda path: path.stem)
def test_the_layout_draws_the_scan_with_clear_tags(project: Path) -> None:
    bench = Bench.from_project(project)
    figure = ray_diagram(bench)
    views = scan_views(bench.state())
    assert len(figure.axes) == len(views) > 0
    renderer = FigureCanvasAgg(figure).get_renderer()
    covering = []
    for axes, view in zip(figure.axes, views, strict=True):
        texts = [text.get_text() for text in axes.texts]
        assert view.title in texts
        assert not any("fold" in text for text in texts)
        assert len(set(view.angles_deg)) == len(set(view.colours)) == 3
        tags = [text for text in axes.texts if text.get_bbox_patch()]
        covering += [
            {one.get_text(), other.get_text()}
            for one, other in itertools.combinations(tags, 2)
            if tag_box(one, renderer).overlaps(tag_box(other, renderer))
        ]
    assert covering == []
