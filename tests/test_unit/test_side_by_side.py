"""The side-by-side table of a design's page (#225, WP7): the explicit mapping of row titles to
quantities, and every row of both tools exactly once in the table, on synthetic rows and on every
built page."""

import re
from collections import Counter

import pytest

from evaluation_tools.designs import REPO_ROOT, design_folders
from evaluation_tools.pages import zemax_run_page
from evaluation_tools.pages.raycrafter_curved import PREFIX as CURVED_PREFIX
from evaluation_tools.pages.side_by_side import (
    CURVED_VARIANT,
    FLAT_VARIANT,
    QUANTITIES,
    lookup,
    merge,
    one_tool_only,
    section_html,
    unlisted,
)

KINDS = ("from_zemax", "blackbox")
DESIGNS = [
    design_dir
    for kind in KINDS
    for design_dir in design_folders(kind, REPO_ROOT)
    if (design_dir / "design.json").exists()
]
PAGES = [
    design_dir / "HTML_summary" / "index.html"
    for design_dir in DESIGNS
    if (design_dir / "HTML_summary" / "index.html").exists()
]


def row(label: str, result: str = "match") -> dict:
    return {"label": label, "result": result, "difference": "1", "tolerance": "S = 1", "note": ""}


# ------------------------------------------------------------------------------- mapping ---
@pytest.mark.parametrize(
    ("tool", "label", "quantity"),
    [
        ("optiland", "Focal length, f-number, exit pupil", "Focal length and f-number"),
        ("raycrafter", "Focal length and f-number", "Focal length and f-number"),
        ("optiland", "Ray directions at the image", "Rays at the image, direction"),
        ("raycrafter", "Rays at the image, ray by ray: slope", "Rays at the image, direction"),
        ("optiland", "MTF, tangential and sagittal, every field", "MTF, one wavelength"),
        ("raycrafter", "MTF plot (one wavelength)", "MTF, one wavelength"),
        ("raycrafter", "MTF plot (all wavelengths)", "MTF, all wavelengths"),
        ("optiland", "Strehl ratio, FFTPSF as it comes", "Strehl ratio"),
        ("raycrafter", "Strehl ratio, every field", "Strehl ratio"),
        ("optiland", "Wavefront with the galvo tilted", "Galvo scan: wavefront"),
        ("raycrafter", "As authored: galvo scan: RMS wavefront", "Galvo scan: wavefront"),
        (
            "optiland",
            "Import of the vendor's file as authored (x.zmx, the vendor's loose download)",
            "Import of the file as authored",
        ),
    ],
)
def test_a_title_maps_to_its_quantity(tool, label, quantity):
    assert lookup(label, tool)[0] == quantity


def test_the_mapping_is_exact_not_fuzzy():
    # A title is matched exactly: a near miss, or the other tool's title, is not listed.
    assert lookup("Focal length and f-number ", "raycrafter") is None
    assert lookup("Focal length and f-number", "optiland") is None
    assert lookup("Chief ray at the image, every field", "optiland") is None


def test_a_curved_image_row_is_its_quantity_as_in_the_file():
    quantity, variant = lookup(CURVED_PREFIX + "RMS spot against field", "raycrafter")
    assert quantity == "RMS spot against field" and variant == CURVED_VARIANT


def test_no_title_is_listed_under_two_quantities():
    for tool in ("optiland", "raycrafter"):
        titles = [title for quantity in QUANTITIES for title in getattr(quantity, tool)]
        assert len(titles) == len(set(titles)), tool
    names = [quantity.title for quantity in QUANTITIES]
    assert len(names) == len(set(names))


# --------------------------------------------------------------------------------- merge ---
def test_every_row_of_both_tools_is_in_exactly_one_quantity_row():
    rows = {
        "optiland": [
            row("Focal length, f-number, exit pupil"),
            row("RMS spot against field, from Optiland's rays"),
            row("RMS spot against field, RmsSpotSizeVsField as it comes", "definition"),
            row("Something new"),
        ],
        "raycrafter": [
            row(CURVED_PREFIX + "RMS spot against field", "fail"),
            row("RMS spot against field"),
            row("Chief ray at the image, every field"),
        ],
    }
    merged = merge(rows)
    placed = Counter(
        (tool, entry.row["label"])
        for merged_row in merged
        for tool in ("optiland", "raycrafter")
        for entry in merged_row.entries[tool]
    )
    assert placed == Counter((tool, r["label"]) for tool, found in rows.items() for r in found)
    assert unlisted(merged) == ["Something new"]
    spot = next(m for m in merged if m.title == "RMS spot against field")
    assert [e.variant for e in spot.entries["raycrafter"]] == [CURVED_VARIANT, FLAT_VARIANT]
    assert one_tool_only(merged) == {
        "optiland": ["Focal length and f-number", "Something new"],
        "raycrafter": ["Chief ray at the image"],
    }


def test_two_rows_of_one_title_are_refused():
    with pytest.raises(ValueError, match="more than one row"):
        merge({"optiland": [row("Seidel coefficients, sizes")] * 2})


def test_rows_that_do_not_match_come_first_and_matches_are_collapsed():
    page = section_html(
        {
            "optiland": [row("Position of every surface"), row("OPD of every ray", "fail")],
            "raycrafter": [row("Chief ray at the image, every field")],
        },
        "",
        {},
    )
    visible, collapsed = page.split("<details", 1)
    assert "Wavefront, point by point" in visible and "Position of every surface" in collapsed
    assert "Chief ray at the image" in collapsed
    assert "2 more quantities" in collapsed


def test_a_missing_quantity_is_a_dash_with_a_reason():
    page = section_html({"optiland": [row("OPD of every ray")], "raycrafter": []}, "", {})
    assert re.search(r'<span class="missing" title="RayCrafter[^"]+">—</span>', page)


def test_a_black_box_page_puts_raycrafter_first():
    page = section_html(
        {"optiland": [], "raycrafter": [row("Focal length and f-number")]},
        "",
        {},
        raycrafter_first=True,
    )
    assert page.index("<th>RayCrafter</th>") < page.index("<th>Optiland</th>")


# ---------------------------------------------------------------------- built pages ---
@pytest.mark.parametrize("design_dir", DESIGNS, ids=lambda d: f"{d.parent.name}/{d.name}")
def test_every_row_title_of_a_design_is_listed(design_dir):
    """A new row title must be placed in ``side_by_side.QUANTITIES`` by a person, not guessed."""
    run = zemax_run_page.build(design_dir)
    if not run:
        pytest.skip("no Zemax run")
    titles = [("optiland", r["label"]) for r in run["rows"]]
    titles += [("raycrafter", r["label"]) for r in run.get("raycrafter_rows", [])]
    assert [t for t in titles if lookup(t[1], t[0]) is None] == []


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.parent.parent.name)
def test_the_side_by_side_table_links_each_row_of_both_tools_exactly_once(page):
    text = page.read_text(encoding="utf-8")
    match = re.search(r'<section id="side-by-side">.*?</section>', text, re.S)
    if match is None:
        pytest.skip("no side-by-side table (no Zemax run)")
    links = Counter(re.findall(r'<div class="entry"><a href="#(row-[^"]+)"', match[0]))
    rest = text[: match.start()] + text[match.end() :]
    rows = re.findall(r'<(?:tr|p) id="(row-(?:optiland|raycrafter)-[^"]+)"', rest)
    assert len(rows) == len(set(rows)), "a row id repeats"
    assert links == Counter(rows)
