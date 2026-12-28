"""The "Lens data" section's table, closed by default: it is long, and most readers want the
comparison. Done where every page is written, as several templates have this section."""

from __future__ import annotations

import re

SECTION = re.compile(r'<section id="lens-data".*?</section>', re.S)
TABLE = re.compile(r'<div class="scroll">\s*<table.*?</table>\s*</div>', re.S)
TABLE_BODY = re.compile(r"<tbody>(.*?)</tbody>", re.S)

# A link to the section (the contents list, a row's evidence) opens the table, which the browser
# would leave closed.
OPEN_SCRIPT = """
  <script>
  (function () {
    function openLensData() {
      if (location.hash === "#lens-data") {
        document.querySelector("#lens-data > details").open = true;
      }
    }
    window.addEventListener("hashchange", openLensData);
    openLensData();
  })();
  </script>"""


def collapse_lens_data(page: str) -> str:
    """``page`` with the table of its "Lens data" section inside a closed drill-down that says
    how many surfaces it lists. A page with no such section or table is returned unchanged."""
    section = SECTION.search(page)
    table = TABLE.search(section.group()) if section else None
    if table is None:
        return page

    body = TABLE_BODY.search(table.group())
    count = len(re.findall(r"<tr\b", body.group(1))) if body else 0
    drilldown = (
        f'<details class="drilldown"><summary>Table of {count} '
        f"surface{'' if count == 1 else 's'}</summary>\n"
        f"  {table.group()}\n  </details>{OPEN_SCRIPT}"
    )
    start = section.start()
    return page[: start + table.start()] + drilldown + page[start + table.end() :]
