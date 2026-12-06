"""The rows and limits of a black-box lens's page, on small synthetic results."""

from __future__ import annotations

import json
import re

import numpy as np
import pytest
from PIL import Image

from evaluation_tools.blackbox import compare_zemax
from evaluation_tools.designs import BLACKBOX
from evaluation_tools.from_zemax import zemax_reference
from evaluation_tools.pages import (
    blackbox_page,
    landing,
    psf_caption,
    tolerances,
    zemax_run_cases,
)
from evaluation_tools.pages.bespoke_page import known_causes_items


def test_the_vendor_file_optiland_refuses_is_a_failing_row():
    results = {
        "vendor_files": [
            {"file": "Lens_BB.ZMX", "in_archive": True, "refused": "ValueError: blackbox"},
            {"file": "loose.zmx", "in_archive": False, "loaded": True},
        ]
    }
    refused, loaded = zemax_run_cases.vendor_file_rows(results)
    assert refused["result"] == "fail" and refused["difference"] == "refused"
    assert "ValueError: blackbox" in refused["note"]
    assert "loose.zmx, the vendor's loose download" in loaded["label"]
    assert loaded["result"] == "fail"
    assert zemax_run_cases.vendor_file_rows({}) == []


def test_the_vendor_file_stays_a_failing_row_without_the_archive(tmp_path):
    (tmp_path / "zemax_analyses.json").write_text(
        json.dumps({"zar": "vendor/lens.zar", "zmx": "Lens_BB.ZMX"}), encoding="utf-8"
    )
    refused = {"file": "Lens_BB.ZMX", "in_archive": True, "refused": "ValueError: blackbox"}

    # The archive at hand: this run's records
    assert compare_zemax.vendor_records(tmp_path, [refused], []) == [refused]

    # A fresh clone: the earlier run's records are kept, and marked
    kept = compare_zemax.vendor_records(tmp_path, [], [refused])
    assert kept == [refused | {"kept_from_earlier_run": True}]
    assert zemax_run_cases.vendor_file_rows({"vendor_files": kept})[0]["result"] == "fail"

    # No earlier run either: a failing row that says the file was not checked
    (record,) = compare_zemax.vendor_records(tmp_path, [], [])
    assert record["file"] == "Lens_BB.ZMX" and "not_checked" in record
    (row,) = zemax_run_cases.vendor_file_rows({"vendor_files": [record]})
    assert row["result"] == "fail" and row["difference"] == "not checked"
    assert "vendor/" in row["note"]


def test_issue_24_is_named_only_where_the_light_meets_a_mirror():
    assert "issue 24" in zemax_run_cases.grid_distortion_note([{"folded": True}])
    assert "issue 24" in zemax_run_cases.grid_distortion_note([{}])  # recorded before "folded"
    assert "not issue 24" in zemax_run_cases.grid_distortion_note([{"folded": False}])


def test_surrogate_limits_apply_only_inside_the_block():
    shared = tolerances.RAY_POSITION
    with tolerances.overridden(tolerances.SURROGATE):
        assert tolerances.RAY_POSITION is tolerances.SURROGATE["RAY_POSITION"]
        assert tolerances.RAY_POSITION.match == pytest.approx(1e-4)  # evaluation #33
    assert tolerances.RAY_POSITION is shared

    with pytest.raises(RuntimeError), tolerances.overridden(tolerances.SURROGATE):
        raise RuntimeError("a row builder fails")
    assert tolerances.RAY_POSITION is shared


def test_zemax_gaussian_apodization_weights_by_intensity():
    px, py = np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 0.5])
    gaussian = {"apodization": "Gaussian", "apodization_factor": 1.0}
    np.testing.assert_allclose(
        zemax_reference.apodization_intensity(gaussian, px, py),
        [1.0, np.exp(-2.0), np.exp(-0.5)],
    )
    for uniform in (
        {"apodization": "Uniform", "apodization_factor": 1.0},
        {"apodization": "Uniform"},
        {"apodization": "Gaussian", "apodization_factor": 0.0},
    ):
        np.testing.assert_array_equal(zemax_reference.apodization_intensity(uniform, px, py), 1.0)


def test_a_gaussian_apodization_without_its_factor_is_taken_from_the_file(tmp_path):
    unrecorded = {"apodization": "Gaussian"}
    with pytest.raises(ValueError, match="factor"):
        zemax_reference.apodization_intensity(unrecorded, np.zeros(1), np.zeros(1))

    zmx = tmp_path / "lens.zmx"
    zmx.write_text("VERS 240103\nGFAC 0.5 1\nSURF 0\n", encoding="utf-16")  # as Zemax writes it
    filled = zemax_reference.with_apodization_factor(unrecorded, zmx)
    assert filled["apodization_factor"] == 0.5
    recorded = {"apodization": "Gaussian", "apodization_factor": 1.0}
    assert zemax_reference.with_apodization_factor(recorded, zmx) is recorded


def test_a_design_without_its_zemax_file_is_read_from_the_zemax_run(tmp_path):
    folder = tmp_path / "Zemax_reference_output" / "own_fields"
    folder.mkdir(parents=True)
    surfaces = [{"type": "Standard"}, {"type": "Black Box Lens"}, {"type": "Standard"}]
    (folder / "system.json").write_text(json.dumps({"surfaces": surfaces}), encoding="utf-8")
    assert not psf_caption.has_ideal_lens(tmp_path)

    surfaces[1]["type"] = "Paraxial"
    (folder / "system.json").write_text(json.dumps({"surfaces": surfaces}), encoding="utf-8")
    assert psf_caption.has_ideal_lens(tmp_path)


def test_a_black_box_page_shows_the_layouts_then_raycrafter_then_optiland(tmp_path):
    from evaluation_tools.pages import blackbox_page

    shared_note = (
        '<section id="verdict-raycrafter">\n  <h2>RayCrafter against Zemax</h2>\n'
        "  <p>Not compared: RayCrafter's development branch refuses this file.</p>\n</section>\n"
    )
    body = (
        '<section id="surrogate"><h2>What is compared</h2></section>\n'
        '<section id="verdict-optiland"><h2>Optiland</h2></section>\n' + shared_note
    )
    page = blackbox_page.ordered_body(tmp_path, body)
    order = re.findall(r'<section id="([\w-]+)"', page)
    assert order == ["layouts", "raycrafter", "surrogate", "verdict-optiland"]
    assert "refuses this file" not in page and "Not compared yet" in page
    assert "save_zemax_layouts.py" in page  # no Zemax picture yet: how to make it
    assert "raycrafter_comparison" in page  # nor RayCrafter's: how to make it

    (tmp_path / "Zemax_layouts").mkdir()
    Image.new("RGB", (100, 140), "white").save(tmp_path / "Zemax_layouts" / "cross_section.png")
    # the page shows the cropped copy beside it; Zemax's own picture is left alone
    assert '<img src="cross_section_cropped.png"' in blackbox_page.layouts_html(tmp_path)
    assert (tmp_path / "HTML_summary" / "cross_section_cropped.png").exists()

    # RayCrafter's layout goes under Zemax's, once it exists
    (tmp_path / "raycrafter_analysis" / "figs").mkdir(parents=True)
    (tmp_path / "raycrafter_analysis" / "figs" / "layout.png").write_bytes(b"png")
    layouts = blackbox_page.layouts_html(tmp_path)
    assert layouts.index("cross_section_cropped.png") < layouts.index(
        "raycrafter_analysis/figs/layout.png"
    )

    # Once RayCrafter is compared, its own section moves up, above Optiland's, even with a row
    # listed under "Not compared" in it (review of #139)
    (tmp_path / "raycrafter_analysis" / "zemax_comparison.json").write_text("{}")
    compared = body.replace(
        shared_note,
        '<section id="verdict-raycrafter"><h2>R</h2><strong>Not compared</strong></section>\n',
    )
    order = re.findall(r'<section id="([\w-]+)"', blackbox_page.ordered_body(tmp_path, compared))
    assert order == ["layouts", "verdict-raycrafter", "surrogate", "verdict-optiland"]


def test_the_rms_spot_rows_name_the_ignored_gaussian_beam():
    # A Zemax file with a Gaussian beam read by Optiland, which drops it (evaluation #117)
    dropped = [{"zemax_apodized": True, "optiland_apodized": False}]
    assert "issue 117" in zemax_run_cases.apodization_ignored_note(dropped)
    # The surrogate's system is given the beam by hand; an evenly lit file has nothing to say
    for system in ({"zemax_apodized": True, "optiland_apodized": True}, {"zemax_apodized": False}):
        assert zemax_run_cases.apodization_ignored_note([system]) == ""
    assert zemax_run_cases.apodization_ignored_note([{}]) == ""  # an analysis from before


def test_the_as_it_comes_spot_row_names_the_unweighted_rays_where_both_have_the_beam():
    # A surrogate given the Gaussian beam: Optiland's own RMS spot still counts rays alike, which
    # is most of the difference there (LSM54-850: 86 %, 6 % once weighted), not ring weights
    both = [{"zemax_apodized": True, "optiland_apodized": True}]
    assert "evaluation #133" in zemax_run_cases.apodization_unweighted_note(both)
    for system in ({"zemax_apodized": True, "optiland_apodized": False}, {}):
        assert zemax_run_cases.apodization_unweighted_note([system]) == ""


def test_a_known_cause_needs_no_detail_or_issue():
    # "RayCrafter: not compared." on the black-box pages has neither, and stopped the build
    items = known_causes_items(
        {"not_working": [{"what": "RayCrafter: not compared.", "cause": "it cannot load it."}]}
    )
    assert items == ("<li><b>RayCrafter: not compared.</b>  <i>Cause: it cannot load it.</i> </li>")


def test_a_black_box_not_yet_compared_is_listed_without_a_page(tmp_path):
    design = {"name": "box-in-system", "title": "A box in a system", "summary": "Waiting."}
    (tmp_path / "design.json").write_text(json.dumps(design), encoding="utf-8")
    entry = blackbox_page.build_design(tmp_path) | {"kind": BLACKBOX}
    assert "counts" not in entry
    row = landing.glance_row_html(entry)
    assert "Zemax not run yet." in row and "href" not in row


def test_a_known_cause_without_a_cause_names_the_design():
    design = {"name": "box", "not_working": [{"what": "Spot."}]}
    with pytest.raises(ValueError, match="box: not_working item 1 in design.json has no cause"):
        known_causes_items(design)


def test_a_black_box_run_in_zemax_but_not_compared_says_so(tmp_path):
    design = {"name": "box-in-system", "title": "A box in a system", "summary": "Waiting."}
    (tmp_path / "design.json").write_text(json.dumps(design), encoding="utf-8")
    (tmp_path / "Zemax_reference_output").mkdir()
    (tmp_path / "Zemax_reference_output" / "run.json").write_text("{}", encoding="utf-8")
    entry = blackbox_page.build_design(tmp_path) | {"kind": BLACKBOX}
    assert "Not compared with Zemax yet." in landing.glance_row_html(entry)
