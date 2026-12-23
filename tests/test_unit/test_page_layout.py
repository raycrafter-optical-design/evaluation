"""Unit tests for the layout of the pages (#76): the drill-downs, the layout section at the top
and the landing page's traffic lights, using small synthetic data."""

from evaluation_tools.designs import FROM_RAYCRAFTER, FROM_ZEMAX
from evaluation_tools.pages.comparison import drilldown_html, template_verdicts_drilldown
from evaluation_tools.pages.design_layout import move_layout_first, move_section_before
from evaluation_tools.pages.section_pages import raycrafter_body, zemax_body


def _labels(rows: list[dict]) -> str:
    """A stand-in table: the labels of the rows it is given."""
    return " ".join(row["label"] for row in rows)


def test_drilldown_shows_a_failure_of_either_tool_outside_it():
    rows = [
        {"label": "both-match", "result": "match", "raycrafter_result": "match"},
        {"label": "optiland-fails", "result": "fail"},
        {"label": "raycrafter-partial", "result": "match", "raycrafter_result": "partial"},
    ]
    visible, drill_down = drilldown_html(_labels, rows).split("<details", 1)
    assert "optiland-fails" in visible and "raycrafter-partial" in visible
    assert "both-match" not in visible
    # Each row once: the drill-down holds only the rows that match (#225, WP7)
    assert "both-match" in drill_down and "fails" not in drill_down and "partial" not in drill_down
    assert "1 more row, all matching" in drill_down


def test_drilldown_says_when_every_row_matches():
    page = drilldown_html(_labels, [{"label": "a", "result": "match"}])
    assert "Every row matches Zemax." in page.split("<details", 1)[0]


def test_template_verdict_table_is_split():
    template = (
        '<div class="scroll"><table>\n<thead><tr><th>Q</th></tr></thead>\n'
        "<tbody>\n@@VERDICT_ROWS@@\n</tbody></table></div>"
    )
    rows = [
        {
            "label": label,
            "result": result,
            "zemax_text": "1",
            "optiland_text": "2",
            "difference_text": "1",
        }
        for label, result in (("good", "match"), ("bad", "fail"))
    ]
    page = template_verdicts_drilldown(template, rows)
    visible = page.split("<details", 1)[0]
    assert "bad" in visible and "good" not in visible
    assert page.count("<thead>") == 2


def test_layout_section_moves_after_the_header():
    body = (
        '<header>h</header>\n<section id="verdict">v</section>\n'
        '<section id="layout">l</section>\n<section id="zemax-run">z</section>\n'
        '<section id="lens-data">d</section>\n<section id="reproduce">r</section>\n'
    )
    moved = move_layout_first(body)
    assert moved.index('id="layout"') < moved.index('id="verdict"')
    assert moved.index("</header>") < moved.index('id="layout"')
    reordered = move_section_before(moved, "zemax-run", "reproduce")
    assert reordered.index('id="lens-data"') < reordered.index('id="zemax-run"')
    assert reordered.index('id="zemax-run"') < reordered.index('id="reproduce"')


def test_glance_has_coloured_counts_and_no_lights():
    zemax_design = {
        "kind": FROM_ZEMAX,
        "dir_name": "a",
        "design": {"title": "Made in Zemax", "summary": "S."},
        "rows": [{"label": "x", "result": "match"}, {"label": "y", "result": "fail"}],
        "counts": {"match": 1, "partial": 0, "fail": 1},
    }
    raycrafter_design = {
        "kind": FROM_RAYCRAFTER,
        "dir_name": "b",
        "design": {"title": "Not run", "summary": "T.", "group": "folds"},
        "counts": {"match": 0, "partial": 0, "fail": 0},
    }
    entries = [zemax_design, raycrafter_design]
    page = zemax_body(entries) + raycrafter_body(entries)
    assert "light" not in page
    assert '<span class="count ok">1 match</span>' in page
    assert '<span class="count none">0 partial</span>' in page
    assert '<span class="count bad">1 fail</span>' in page
    assert "Folds" in page and "Zemax not run yet." in page
