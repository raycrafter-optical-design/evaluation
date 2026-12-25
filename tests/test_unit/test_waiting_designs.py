"""A design made in Zemax that Zemax has not been run on is listed as waiting, with no verdict."""

import json

from evaluation_tools.designs import FROM_ZEMAX
from evaluation_tools.pages import generic_page, landing

COUNTS = {"match": 0, "partial": 0, "fail": 0}


def design_folder(tmp_path, rows):
    """A generic design whose file Optiland does not read, with these stored rows."""
    folder = tmp_path / "designs" / "from_zemax" / "relay"
    (folder / "optiland_analysis").mkdir(parents=True)
    design = {"name": "relay", "title": "A relay", "summary": "Two lenses."}
    results = {"import_refused": "crashed", "semi_diameter_check": [], "lens_table": [], "sd": 1.0}
    (folder / "design.json").write_text(json.dumps(design))
    (folder / "optiland_analysis" / "results.json").write_text(json.dumps(results))
    (folder / "comparison.json").write_text(json.dumps({"rows": rows}))
    return folder


def test_nothing_compared_is_waiting_and_links_to_its_page(tmp_path):
    entry = generic_page.build_design(design_folder(tmp_path, []), write=False)
    entry["kind"] = FROM_ZEMAX

    assert landing.is_waiting(entry)
    row = landing.glance_row_html(entry)
    assert "Zemax not run yet." in row
    assert "relay/HTML_summary/index.html" in row
    assert "match" not in row


def test_a_design_with_verdicts_is_not_waiting():
    assert not landing.is_waiting({"kind": FROM_ZEMAX, "counts": COUNTS | {"match": 3}})
