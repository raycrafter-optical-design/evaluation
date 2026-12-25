"""The section pages, the landing tiles and the upstream issues page (site reorganisation)."""

import html
import json
import re

import pytest

from evaluation_tools import build_summary
from evaluation_tools.designs import DESIGN_KINDS, FROM_RAYCRAFTER, FROM_ZEMAX, REPO_ROOT
from evaluation_tools.pages import landing, section_pages, site_frame, upstream_page
from evaluation_tools.pages.output import write_page
from evaluation_tools.pages.section_pages import BLACKBOX_KIND

ENTRIES = [
    {
        "design": {"title": "Zemax one", "summary": "S."},
        "kind": FROM_ZEMAX,
        "dir_name": "zemax_one",
        "counts": {"match": 3, "partial": 1, "fail": 2},
        "raycrafter_counts": {"match": 4, "partial": 0, "fail": 1},
    },
    {
        "design": {"title": "Ray one", "summary": "S.", "group": "folds"},
        "kind": FROM_RAYCRAFTER,
        "dir_name": "ray_one",
        "raycrafter_counts": {"match": 5, "partial": 1, "fail": 0},
    },
    {
        "design": {"title": "Not run", "summary": "S."},
        "kind": FROM_RAYCRAFTER,
        "dir_name": "ray_two",
    },
]


def box(name, dir_name, black_box=None):
    design = {"title": name, "summary": "S."}
    if black_box:
        design["black_box"] = black_box
    return {
        "design": design,
        "kind": BLACKBOX_KIND,
        "dir_name": dir_name,
        "raycrafter_counts": {"match": 14, "partial": 1, "fail": 0},
    }


def test_tiles_count_designs_and_sum_the_verdict_rows():
    zemax = section_pages.tile_html(FROM_ZEMAX, ENTRIES)
    assert "1 <small>design</small>" in zemax
    assert "3 match" in zemax and "2 fail" in zemax and "4 match" in zemax
    raycrafter = section_pages.tile_html(FROM_RAYCRAFTER, ENTRIES)
    assert "2 <small>designs</small>" in raycrafter and "1 awaiting a Zemax run" in raycrafter
    assert "5 match" in raycrafter


def test_with_no_black_boxes_the_tile_and_page_say_none_yet():
    assert "None yet." in section_pages.tile_html(BLACKBOX_KIND, ENTRIES)
    assert "No black box has been tested yet" in section_pages.blackbox_body(ENTRIES)


def test_black_boxes_are_sub_sectioned_with_their_designs_under_each():
    entries = [
        box("Lens A", "LSM04-BB"),
        box("Lens B design 1", "b1", black_box="Lens B"),
        box("Lens B design 2", "b2", black_box="Lens B"),
    ]
    page = section_pages.blackbox_body(entries)

    assert page.count("<h2>") == 2
    assert "<h2>LSM04-BB</h2>" in page and "<h2>Lens B</h2>" in page
    lens_b = page.split("<h2>Lens B</h2>")[1]
    assert "Lens B design 1" in lens_b and "Lens B design 2" in lens_b
    assert 'href="LSM04-BB/HTML_summary/index.html"' in page  # relative to designs/blackbox/
    assert "3 <small>designs</small>" in section_pages.tile_html(BLACKBOX_KIND, entries)
    assert "2 black boxes" in section_pages.tile_html(BLACKBOX_KIND, entries)
    # Optiland is not compared on a black box (evaluation #225, WP3f): RayCrafter's line alone
    assert "Optiland" not in section_pages.summaries_html(BLACKBOX_KIND, entries, [])


def ray_design(dir_name, group, fail=0, rows=()):
    return {
        "design": {"title": dir_name.title(), "summary": "S.", "group": group},
        "kind": FROM_RAYCRAFTER,
        "dir_name": dir_name,
        "raycrafter_counts": {"match": 5, "partial": 1, "fail": fail},
        "raycrafter_rows": list(rows),
    }


def test_each_raycrafter_group_is_a_drilldown_open_only_where_it_has_a_fail():
    failing_row = {"label": "Strehl", "raycrafter_result": "fail", "result": "fail"}
    entries = [
        ray_design("fold_a", "folds"),
        ray_design("fold_b", "folds", fail=1, rows=[failing_row]),
        ray_design("asphere_a", "aspheres"),
        ray_design("loose", "no_such_group"),
        {
            "design": {"title": "Waiting", "summary": "S.", "group": "aspheres"},
            "kind": FROM_RAYCRAFTER,
            "dir_name": "waiting",
        },
    ]
    page = section_pages.raycrafter_body(entries)
    groups = re.findall(r'<details class="drilldown design-group" id="([^"]+)"( open)?>', page)
    # in the order of RAYCRAFTER_GROUPS, "Other" last; open only where the group has a Fail
    assert groups == [("group-aspheres", ""), ("group-folds", " open"), ("group-other", "")]

    folds = page.split('id="group-folds"')[1].split("</details>")[0]
    summary = folds.split("</summary>")[0]
    assert "<b>Folds</b>" in summary and "2 designs" in summary
    assert "10 match" in summary and "1 fail" in summary
    assert "Fold_A" in folds and "Fold_B" in folds and "Asphere_A" not in folds
    assert 'id="design-fold_b"' in folds  # a link to a design's row opens its group (script)
    aspheres = page.split('id="group-aspheres"')[1].split("</summary>")[0]
    assert "2 designs, 1 awaiting a Zemax run" in aspheres

    # the jump list names every group, before the groups, with its Fails; and the buttons
    jump = page.split('<nav class="group-jump"')[1].split("</nav>")[0]
    assert page.index("group-jump") < page.index("design-group")
    assert [link for link in re.findall(r'href="#(group-[^"]+)"', jump)] == [
        name for name, _ in groups
    ]
    assert '<span class="count bad">1 fail</span>' in jump
    assert 'data-groups="open"' in jump and 'data-groups="close"' in jump
    assert section_pages.GROUPS_SCRIPT in page
    # every design is still listed, once
    for entry in entries:
        assert page.count(f'id="design-{entry["dir_name"]}"') == 1


def test_the_group_counts_are_the_sum_of_the_designs_counts():
    entries = [ray_design("a", "folds", fail=2), ray_design("b", "folds", fail=1)]
    summed = section_pages.sum_counts(entries, "raycrafter_counts")
    assert (summed["match"], summed["partial"], summed["fail"]) == (10, 2, 3)
    assert landing.count_parts(summed) in section_pages.group_counts_html(entries)


def test_section_pages_link_to_designs_relatively_and_to_the_other_pages(tmp_path):
    section_pages.build_section_pages(ENTRIES, tmp_path)
    zemax = (tmp_path / "designs" / "from_zemax" / "index.html").read_text(encoding="utf-8")

    assert 'href="zemax_one/HTML_summary/index.html"' in zemax
    assert 'href="../../style.css"' in zemax
    assert 'href="../../index.html"' in zemax and 'href="../../upstream/index.html"' in zemax
    assert '<b aria-current="page">From Zemax</b>' in zemax
    assert (tmp_path / "designs" / "blackbox" / "index.html").exists()


def test_the_site_bar_reaches_every_site_page_from_any_depth():
    for depth in (0, 1, 2):
        bar = site_frame.site_bar_html("home", depth)
        for _, _, path in site_frame.SITE_PAGES[1:]:
            assert f'href="{"../" * depth}{path}"' in bar


# ---------------------------------------------------------------- the committed site ---


@pytest.fixture(scope="module")
def committed_entries():
    return build_summary.build_entries(REPO_ROOT, write=False)


def test_every_design_is_listed_exactly_once_across_the_section_pages(committed_entries):
    pages = {
        kind: (REPO_ROOT / "designs" / kind / "index.html").read_text(encoding="utf-8")
        for kind in section_pages.SECTION_TITLES
    }
    for entry in committed_entries:
        # a link is relative to the section page: from the entry's own kind, or "../<kind>/" from
        # another section that lists it (the benches with a black box are listed under black boxes)
        link = re.compile(
            rf'href="(\.\./{entry["kind"]}/)?{re.escape(entry["dir_name"])}/HTML_summary/index.html"'
        )
        listed_on = [kind for kind, page in pages.items() if link.search(page)]
        if landing.is_waiting(entry):
            continue  # no page yet, so no link; its title is listed
        section = landing.section_kind(entry)
        assert listed_on == [section], entry["dir_name"]
        assert len(link.findall(pages[section])) == 1, entry["dir_name"]
    for entry in committed_entries:
        assert pages[landing.section_kind(entry)].count(html.escape(entry["design"]["title"])) >= 1


def test_every_design_folder_with_a_page_is_in_a_section(committed_entries):
    folders = {
        folder.name
        for kind in DESIGN_KINDS
        for folder in (REPO_ROOT / "designs" / kind).iterdir()
        if (folder / "design.json").exists()
    }
    assert folders == {entry["dir_name"] for entry in committed_entries if "kind" in entry}


def test_the_landing_page_has_no_pull_request_links_and_links_the_graphs():
    page = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
    assert "/pull/" not in page and "github.com/optiland" not in page.split("</header>")[1]
    assert "progress_by_design" not in page  # each design's graph is on its own page
    assert 'class="progress-charts"' in page and 'src="progress_charts.js"' in page
    assert ".png" not in page.split('id="progress"')[1]


# ------------------------------------------------------------------ upstream issues ---

UPSTREAM = REPO_ROOT / "upstream"


def test_markdown_entries_are_parsed_with_their_evaluation_issue():
    entries = upstream_page.parse_entries(
        "## 2. Second `thing` — CONFIRMED\n\n**Tracked in:** [#7](https://x/issues/7)\n\n"
        "## 1. First — CONFIRMED\n\ntext\n"
    )
    assert entries == [
        {"number": "1", "title": "First", "issue": ""},
        {"number": "2", "title": "Second thing", "issue": "7"},
    ]


def test_every_problem_has_a_known_status_and_every_status_names_a_problem():
    problems = upstream_page.collect(UPSTREAM)
    markdown = upstream_page.parse_entries(
        (UPSTREAM / "optiland_issues_found.md").read_text("utf-8")
    )
    statuses = json.loads((UPSTREAM / "upstream_status.json").read_text("utf-8"))["statuses"]

    assert {p["status"] for p in problems} <= set(upstream_page.STATUSES)
    assert set(statuses) <= {entry["number"] for entry in markdown}
    # every problem is listed, bar the overview entries
    overview = {n for n, record in statuses.items() if record["status"] == "overview"}
    assert {p["number"] for p in problems} == {e["number"] for e in markdown} - overview


def test_a_problem_without_a_status_is_unfiled_and_an_unknown_status_is_refused(tmp_path):
    (tmp_path / "optiland_issues_found.md").write_text("## 1. A — X\n\n## 2. B — X\n")
    (tmp_path / "upstream_issues.json").write_text('{"links": {}}')
    (tmp_path / "upstream_status.json").write_text('{"statuses": {"1": {"status": "merged"}}}')
    problems = {p["number"]: p["status"] for p in upstream_page.collect(tmp_path)}
    assert problems == {"1": "merged", "2": "unfiled"}

    (tmp_path / "upstream_status.json").write_text('{"statuses": {"1": {"status": "bogus"}}}')
    with pytest.raises(ValueError):
        upstream_page.collect(tmp_path)


def test_the_upstream_page_shows_each_status_with_its_links_and_counts():
    page = (UPSTREAM / "index.html").read_text(encoding="utf-8")
    counts = upstream_page.tally(upstream_page.collect(UPSTREAM))

    for status in upstream_page.STATUSES:
        assert f'<span class="chip {status}">' in page
        assert re.search(rf"<b>{counts[status]}</b><span><span class=\"chip {status}\"", page)
    assert "https://github.com/optiland/optiland/pull/1262" in page  # a merged one's PR
    assert "https://github.com/optiland/optiland/issues/1258" in page  # a filed one's issue
    assert page.count('id="problem-') == sum(counts.values())


def test_a_problem_we_will_not_file_says_why():
    for problem in upstream_page.collect(UPSTREAM):
        if problem["status"] == "declined":
            assert problem["note"], problem


def test_fixes_under_way_come_first_and_declined_ones_last():
    base = {"title": "T", "issue": "", "note": "", "links": []} | dict.fromkeys(
        ("found", "complexity", "importance"), ""
    )
    statuses = {"1": "declined", "2": "unfiled", "3": "merged", "4": "planned"}
    body = upstream_page.body_html([base | {"number": n, "status": s} for n, s in statuses.items()])
    assert re.findall(r'id="problem-(\d+)"', body) == ["4", "2", "3", "1"]


def test_every_unfiled_problem_is_rated_so_that_it_can_be_sorted():
    for problem in upstream_page.collect(UPSTREAM):
        if problem["status"] == "unfiled":
            assert problem["found"] and problem["complexity"] and problem["importance"], problem


def test_only_unfiled_rows_are_sortable_and_carry_their_ranks():
    unfiled = {
        "number": "3", "title": "T", "issue": "", "status": "unfiled", "note": "", "links": [],
        "found": "2026-12-01", "complexity": "low", "importance": "high",
    }  # fmt: skip
    row = upstream_page.row_html(unfiled)
    assert 'data-found="2026-12-01" data-complexity="1" data-importance="3"' in row
    assert "Found 2026-12-01 · complexity low · importance high" in row
    assert "data-sortable" not in upstream_page.row_html(unfiled | {"status": "filed"})

    page = (UPSTREAM / "index.html").read_text(encoding="utf-8")
    assert '<script src="sort.js"></script>' in page and (UPSTREAM / "sort.js").is_file()
    for _, label in upstream_page.SORT_OPTIONS:
        assert label in page


def test_an_unknown_rating_is_refused(tmp_path):
    (tmp_path / "optiland_issues_found.md").write_text("## 1. A — X\n")
    (tmp_path / "upstream_issues.json").write_text('{"links": {}}')
    (tmp_path / "upstream_status.json").write_text(
        '{"statuses": {"1": {"status": "unfiled", "importance": "urgent"}}}'
    )
    with pytest.raises(ValueError):
        upstream_page.collect(tmp_path)


# ------------------------------------------------------------ lightbox and design graph ---

PAGE_DEPTHS = {
    "index.html": 0,
    "designs/from_zemax/index.html": 2,
    "designs/from_raycrafter/index.html": 2,
    "designs/blackbox/index.html": 2,
    "upstream/index.html": 1,
}


def test_the_lightbox_is_on_every_page_type_and_its_files_exist():
    assert (REPO_ROOT / "lightbox.js").is_file() and ".lightbox" in (
        REPO_ROOT / "style.css"
    ).read_text(encoding="utf-8")
    pages = {name: depth for name, depth in PAGE_DEPTHS.items()}
    for kind in DESIGN_KINDS:
        for design_page in (REPO_ROOT / "designs" / kind).glob("*/HTML_summary/index.html"):
            pages[design_page.relative_to(REPO_ROOT).as_posix()] = 4
    assert len(pages) > 5
    for name, depth in pages.items():
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        assert f'<script src="{"../" * depth}lightbox.js"></script>' in text, name


def test_write_page_adds_the_lightbox_beside_the_stylesheet(tmp_path):
    page = '<link rel="stylesheet" href="../../style.css"><body>x</body>'
    write_page(tmp_path / "p.html", page)
    assert '<script src="../../lightbox.js"></script>' in (tmp_path / "p.html").read_text()


def test_open_in_raycrafter_is_on_every_page_and_finds_the_download_links():
    """#292: the script is loaded on every page the lightbox is, and what it looks for exists."""
    script = (REPO_ROOT / "open_in_raycrafter.js").read_text(encoding="utf-8")
    assert ".open-in-raycrafter[data-repo-path]" in script
    assert "Help > Comparison with Zemax (web)" in script
    pages = [REPO_ROOT / name for name in PAGE_DEPTHS]
    for kind in DESIGN_KINDS:
        pages += (REPO_ROOT / "designs" / kind).glob("*/HTML_summary/index.html")
    with_buttons = 0
    for page in pages:
        text = page.read_text(encoding="utf-8")
        depth = len(page.relative_to(REPO_ROOT).parts) - 1
        assert f'<script src="{"../" * depth}open_in_raycrafter.js"></script>' in text, page
        for holder in re.findall(
            r'<div class="open-in-raycrafter" hidden data-repo-path="([^"]+)">', text
        ):
            with_buttons += 1
            assert holder.endswith(".raycrafter") and (REPO_ROOT / holder).is_file(), page
            assert 'class="download" href=' in text and f'data-repo-path="{holder}">' in text, page
    assert with_buttons > 10


def test_write_page_adds_open_in_raycrafter_once_after_the_lightbox(tmp_path):
    page = '<link rel="stylesheet" href="../../style.css"><body>x</body>'
    write_page(tmp_path / "p.html", page)
    once = (tmp_path / "p.html").read_text()
    assert once.index("lightbox.js") < once.index("open_in_raycrafter.js") < once.index("</body>")
    write_page(tmp_path / "q.html", once)  # rewriting a page changes nothing
    assert (tmp_path / "q.html").read_text() == once
