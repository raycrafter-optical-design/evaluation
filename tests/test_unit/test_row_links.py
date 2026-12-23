"""Every verdict row on every built page links to a plot or table that exists on that page, and a
figure's id is stable (#160)."""

import re

import pytest

from evaluation_tools.designs import DESIGN_KINDS, REPO_ROOT, design_folders
from evaluation_tools.pages.row_links import (
    link_label,
    number_duplicate_ids,
    page_ids,
    resolve_row_links,
)

# A verdict row: a table row whose label cell is first and which ends in a result chip.
ROW = re.compile(r"<tr(?: id=\"row-[^\"]+\")?><td>(.*?)</td>.*?</tr>", re.S)
PAGES = [
    design_dir / "HTML_summary" / "index.html"
    for kind in DESIGN_KINDS
    for design_dir in design_folders(kind, REPO_ROOT)
    if (design_dir / "HTML_summary" / "index.html").exists()
]


def test_a_row_links_to_the_plot_its_label_names_when_the_page_has_it():
    page = (
        '<section id="verdict">'
        + link_label("MTF (all wavelengths), every field", "MTF (all wavelengths), every field")
        + '</section><figure id="fig-mtf_field_1"></figure><figure id="fig-colour_mtf_field_1"></figure>'
    )
    assert 'href="#fig-colour_mtf_field_1"' in resolve_row_links(page)


def test_a_row_with_no_plot_links_to_the_numbers_then_the_verdict():
    row = link_label("Focal length", "Focal length")
    with_numbers = resolve_row_links(f'<section id="verdict">{row}</section><section id="numbers">')
    assert 'href="#numbers"' in with_numbers
    assert 'href="#verdict"' in resolve_row_links(f'<section id="verdict">{row}</section>')


def test_a_row_of_optiland_prefers_optiland_s_plot():
    row = link_label("RMS spot against field", "RMS spot against field", "optiland")
    page = (
        '<p id="a">'
        + row
        + '</p><i id="fig-rms_vs_field"></i><i id="fig-zemax_own_fields_fields"></i>'
    )
    assert 'href="#fig-zemax_own_fields_fields"' in resolve_row_links(page)


def test_repeated_ids_are_made_unique():
    assert page_ids(number_duplicate_ids('<i id="a"></i><i id="a"></i>')) == ["a", "a-2"]


@pytest.mark.skipif(not PAGES, reason="no built pages")
@pytest.mark.parametrize("path", PAGES, ids=lambda path: path.parent.parent.name)
def test_every_verdict_row_of_a_built_page_links_to_an_anchor_on_it(path):
    page = path.read_text(encoding="utf-8")
    ids = page_ids(page)
    assert len(ids) == len(set(ids)), "ids repeat"
    for match in ROW.finditer(page):
        if 'class="chip' not in match[0]:
            continue
        link = re.match(r'<a (?:class="row-link" )?href="#([^"]+)">', match[1])
        assert link, f"verdict row without a link: {match[1][:80]}"
        assert link[1] in ids, f"{match[1][:60]} links to #{link[1]}, which the page lacks"
    for target in re.findall(r'<a class="row-link" href="#([^"]+)"', page):
        assert target in ids


def test_a_raycrafter_row_with_no_plot_links_to_raycrafters_table_not_optilands():
    from evaluation_tools.pages.row_links import candidates

    for label in ("Seidel coefficients", "Focal length and f-number"):
        raycrafter = candidates(label, "raycrafter")
        optiland = candidates(label, "optiland")
        assert raycrafter.index("verdict-raycrafter") < raycrafter.index("verdict-optiland")
        assert optiland.index("verdict-optiland") < optiland.index("verdict-raycrafter")
