"""Tests for finding designs, and for the landing page and redirects built from them."""

import pytest

from evaluation_tools.designs import (
    FROM_RAYCRAFTER,
    FROM_ZEMAX,
    design_folders,
    single_file,
)
from evaluation_tools.pages.home_page import build_landing
from evaluation_tools.pages.redirects import MOVED_FROM_ZEMAX, write_redirects


def make_design(root, kind, name):
    folder = root / "designs" / kind / name
    folder.mkdir(parents=True)
    (folder / "design.json").write_text("{}", encoding="utf-8")
    return folder


def test_designs_are_found_by_kind_and_in_name_order(tmp_path):
    make_design(tmp_path, FROM_ZEMAX, "b_design")
    make_design(tmp_path, FROM_ZEMAX, "a_design")
    make_design(tmp_path, FROM_RAYCRAFTER, "c_design")
    (tmp_path / "designs" / FROM_ZEMAX / "not_a_design").mkdir()  # no design.json

    assert [p.name for p in design_folders(FROM_ZEMAX, tmp_path)] == ["a_design", "b_design"]
    assert [p.name for p in design_folders(FROM_RAYCRAFTER, tmp_path)] == ["c_design"]


def test_a_kind_with_no_folder_has_no_designs(tmp_path):
    assert design_folders(FROM_RAYCRAFTER, tmp_path) == []


def test_an_unknown_kind_is_refused(tmp_path):
    with pytest.raises(ValueError):
        design_folders("from_elsewhere", tmp_path)


def test_single_file_ignores_case_and_insists_on_one(tmp_path):
    (tmp_path / "design.ZMX").write_text("", encoding="utf-8")
    assert single_file(tmp_path, ".zmx").name == "design.ZMX"

    (tmp_path / "other.zmx").write_text("", encoding="utf-8")
    with pytest.raises(SystemExit):
        single_file(tmp_path, ".zmx")
    with pytest.raises(SystemExit):
        single_file(tmp_path, ".raycrafter")


def test_the_landing_page_has_a_tile_for_each_kind_linking_to_its_section(tmp_path):
    entry = {
        "design": {"title": "A design", "summary": "A summary"},
        "kind": FROM_ZEMAX,
        "dir_name": "a_design",
        "counts": {"match": 1, "partial": 0, "fail": 0},
    }
    build_landing([entry], tmp_path)
    page = (tmp_path / "index.html").read_text(encoding="utf-8")

    for kind in ("from_zemax", "from_raycrafter", "blackbox"):
        assert f'class="tile" href="designs/{kind}/index.html"' in page
    assert "1 <small>design</small>" in page
    assert "None yet." in page
    assert "A design" not in page  # the designs are on the section pages
    assert "progress/progress_totals.png" in page and "progress/progress_by_design.png" in page
    assert "/pull/" not in page


def test_each_old_page_address_sends_the_reader_to_the_page_that_now_exists(tmp_path):
    for name in MOVED_FROM_ZEMAX:
        new_page = tmp_path / "designs" / FROM_ZEMAX / name / "HTML_summary" / "index.html"
        new_page.parent.mkdir(parents=True)
        new_page.write_text("new", encoding="utf-8")

    old_pages = write_redirects(tmp_path)

    assert len(old_pages) == len(MOVED_FROM_ZEMAX)
    for old_page in old_pages:
        target = old_page.read_text(encoding="utf-8").split("url=")[1].split('"')[0]
        assert (old_page.parent / target).resolve().read_text(encoding="utf-8") == "new"
