"""Unit tests for the closed table of the "Lens data" section."""

from evaluation_tools.pages.lens_data import collapse_lens_data
from evaluation_tools.pages.output import write_page

OTHER = '<section id="rays"><div class="scroll"><table><tbody></tbody></table></div></section>\n'
LENS_DATA = (
    '<section id="lens-data">\n  <h2>Lens data</h2>\n  <p>What it is.</p>\n'
    '  <div class="scroll">\n  <table><thead><tr><th>#</th></tr></thead>\n'
    "  <tbody><tr><td>1</td></tr>\n<tr><td>2</td></tr></tbody>\n  </table>\n  </div>\n"
    "  <p>After.</p>\n</section>"
)


def test_the_table_is_closed_and_the_text_stays_visible(tmp_path):
    path = tmp_path / "index.html"
    write_page(path, OTHER + LENS_DATA)
    page = path.read_text(encoding="utf-8")
    before, rest = page.split('<details class="drilldown">')
    inside, after = rest.split("</details>")

    assert OTHER in before and "What it is." in before
    assert inside.startswith("<summary>Table of 2 surfaces</summary>")
    assert inside.count("<table") == inside.count("</table>") == 1
    assert "After." in after


def test_a_page_without_lens_data_is_unchanged():
    assert collapse_lens_data(OTHER) == OTHER
