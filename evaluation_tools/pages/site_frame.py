"""The frame of the site's own pages: the landing page, the three section pages and the upstream
issues page. (A design's page has its own frame, ``page_wrapper.html``.)

Each page sits at a different depth, so every link is written from ``depth``, the number of
folders between the page and the repository root.

The colours, lettering and the top bar above every page come from the theme shared by the RayCrafter
sites, served from raycrafter.org (raycrafter-docs, ``theme/``).
"""

from __future__ import annotations

import html

# (key, label, path from the repository root): the site's pages, in the order the bar shows them.
SITE_PAGES = (
    ("home", "All designs", "index.html"),
    ("from_zemax", "From Zemax", "designs/from_zemax/index.html"),
    ("from_raycrafter", "From RayCrafter", "designs/from_raycrafter/index.html"),
    ("blackbox", "Black boxes", "designs/blackbox/index.html"),
    ("failures", "Failures by cause", "failures/index.html"),
    ("upstream", "Upstream issues", "upstream/index.html"),
)

FRAME = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>@@TITLE@@</title>
<link rel="stylesheet" href="https://raycrafter.org/theme/theme.css">
<link rel="stylesheet" href="@@ROOT@@style.css">
</head>
<body>
<script src="https://raycrafter.org/theme/topbar.js" data-section="validation"></script>
<div class="wrap" style="grid-template-columns:minmax(0,1fr)">
<main>
@@BAR@@
<header class="top">
  <p class="eyebrow">@@EYEBROW@@</p>
  <h1>@@HEADING@@</h1>
  <p class="lede">@@LEDE@@</p>
@@META@@</header>

@@BODY@@

<footer>Generated @@DATE@@ by <code>evaluation_tools/build_summary.py</code>.
<a href="https://github.com/raycrafter-optical-design/evaluation">Source on GitHub</a>.</footer>
</main>
</div>
</body>
</html>
"""


def root_prefix(depth: int) -> str:
    """The relative path from a page ``depth`` folders down to the repository root."""
    return "../" * depth


def site_bar_html(current: str, depth: int) -> str:
    """The bar of links to every site page, with ``current`` (a key of ``SITE_PAGES``) marked."""
    links = []
    for key, label, path in SITE_PAGES:
        if key == current:
            links.append(f'<b aria-current="page">{html.escape(label)}</b>')
        else:
            links.append(f'<a href="{root_prefix(depth)}{path}">{html.escape(label)}</a>')
    return '<nav class="sitebar" aria-label="Site">' + " ".join(links) + "</nav>"


def render_page(
    *,
    key: str,
    depth: int,
    title: str,
    eyebrow: str,
    heading: str,
    lede: str,
    body: str,
    date: str,
    meta: str = "",
) -> str:
    """A site page: the bar, a header with a short lede and, where given, a ``meta`` line (HTML
    spans, as on a design's page), then ``body`` (HTML)."""
    return (
        FRAME.replace("@@TITLE@@", html.escape(title))
        .replace("@@ROOT@@", root_prefix(depth))
        .replace("@@BAR@@", site_bar_html(key, depth))
        .replace("@@EYEBROW@@", html.escape(eyebrow))
        .replace("@@HEADING@@", html.escape(heading))
        .replace("@@LEDE@@", lede)
        .replace("@@META@@", f'  <div class="meta">{meta}</div>\n' if meta else "")
        .replace("@@BODY@@", body)
        .replace("@@DATE@@", date)
    )
