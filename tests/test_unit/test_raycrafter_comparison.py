"""RayCrafter's column: the verdicts, the versions recorded and the set-up of a design."""

import json

from raycrafter import Bench

from evaluation_tools.from_zemax.analyze_raycrafter import set_fields, widen_paraxial_lenses
from evaluation_tools.pages import comparison, raycrafter_curved
from evaluation_tools.versions import raycrafter_commit, versions

ROW = {
    "label": "Image radius (mm)",
    "zemax": [0.4736],
    "optiland": ["results.json:radius"],
    "mode": "abs",
    "tol": 0.0005,
    "partial_tol": 0.01,
    "decimals": 4,
}


def evaluated(raycrafter_value: float | None) -> list[dict]:
    row = dict(ROW)
    documents = {"results.json": {"radius": 0.4736}}
    if raycrafter_value is not None:
        row["raycrafter"] = ["raycrafter_results.json:radius"]
        documents["raycrafter_results.json"] = {"radius": raycrafter_value}
    return comparison.evaluate_rows({"rows": [row]}, documents)


def test_each_tool_is_scored_on_its_own():
    rows = evaluated(0.48)

    assert rows[0]["result"] == "match"
    assert rows[0]["raycrafter_result"] == "partial"
    assert comparison.tally_counts(rows, "raycrafter_result") == {
        "match": 0,
        "partial": 1,
        "fail": 0,
        "unsure": 0,
        "definition": 0,
        "another view": 0,
        "improvable": 1,  # a Partial is beyond the match limit and not a Zemax shortcut
    }
    table = comparison.verdict_head_html(rows) + comparison.verdict_rows_html(rows)
    assert '<th class="num">RayCrafter</th>' in table and "0.4800" in table


def test_a_design_without_raycrafter_keeps_the_optiland_table():
    rows = evaluated(None)

    table = comparison.verdict_head_html(rows) + comparison.verdict_rows_html(rows)

    assert "RayCrafter" not in table and "<th>Result</th>" in table


class Installed:
    """A stand-in for an installed package's metadata."""

    def __init__(self, direct_url: dict | None) -> None:
        self.direct_url = direct_url

    def read_text(self, _name: str) -> str | None:
        return None if self.direct_url is None else json.dumps(self.direct_url)


def test_the_commit_is_read_from_how_raycrafter_was_installed():
    pinned = Installed({"url": "https://example.org", "vcs_info": {"commit_id": "abc123"}})

    assert raycrafter_commit(pinned) == "abc123"
    assert raycrafter_commit(Installed(None)) == "unknown"


def test_the_versions_in_use_are_recorded():
    used = versions()

    assert set(used) == {"optiland", "raycrafter", "raycrafter_commit"}
    assert all(used.values())


def test_ideal_lenses_are_widened_where_they_stand():
    bench = Bench(empty=True)
    bench.add_paraxial_lens(100.0, 50.0, diameter_mm=20.0)
    bench.add_paraxial_lens(12.5, 400.0, diameter_mm=20.0)
    bench.set_image_z(412.5)

    changes = widen_paraxial_lenses(bench, 50.0)

    assert [lens.front_z_mm for lens in bench.elements] == [50.0, 400.0]
    assert [lens.clear_diameter_mm for lens in bench.elements] == [50.0, 50.0]
    assert bench.image_z_mm == 412.5 and len(changes) == 2


def test_the_fields_are_every_angle_at_every_wavelength():
    bench = Bench()
    bench.add_field(angle_deg=1.0)

    set_fields(bench, [0.0, 5.0], [850.0, 940.0])

    found = [(field.angle_deg, field.wavelength_nm) for field in bench.fields]
    assert found == [(0.0, 850.0), (5.0, 850.0), (0.0, 940.0), (5.0, 940.0)]
    assert bench.selected_field_index == 0


def test_a_curved_image_raycrafter_cannot_trace_is_shown_as_a_failure():
    scan = {"field_deg": [0.0, 11.0], "raycrafter": [0.015, 0.022], "zemax": [0.015, 0.0075]}
    results = {"field_sweep": {"rms_spot_mm": scan}, "figs": {}}
    rows = raycrafter_curved.labelled([{"label": "RMS spot", "result": "fail"}])

    page = raycrafter_curved.section_html(results, rows, "<table></table>", lambda *_: "")

    assert rows[0]["label"] == "Curved image, as in the file: RMS spot"
    assert "failures" in page and "Failing: RMS spot." in page
    assert "At 11° the RMS spot is 22 µm in RayCrafter and 7.5 µm in Zemax" in page


def test_analyze_raycrafter_skips_a_design_without_raycrafter_json(tmp_path, capsys):
    from evaluation_tools.from_zemax import analyze_raycrafter

    analyze_raycrafter.main(tmp_path)

    assert "skipped" in capsys.readouterr().out
    assert not (tmp_path / analyze_raycrafter.RESULTS_FOLDER).exists()
