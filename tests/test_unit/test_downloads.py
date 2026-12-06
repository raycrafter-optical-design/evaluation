"""Download buttons on design pages (evaluation #154)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from evaluation_tools.pages import downloads

REPO = Path(__file__).resolve().parents[2]
DESIGNS = sorted(path.parent for path in (REPO / "designs").glob("*/*/design.json"))
LINK = re.compile(r'<a class="download" href="([^"]+)" download="([^"]+)"')


def page_of(design_dir: Path) -> str | None:
    """The committed page of a design, or None if it has none."""
    path = design_dir / "HTML_summary" / "index.html"
    return path.read_text(encoding="utf-8") if path.is_file() else None


def test_size_text() -> None:
    assert downloads.size_text(812) == "812 B"
    assert downloads.size_text(5443) == "5.4 kB"
    assert downloads.size_text(68646) == "69 kB"
    assert downloads.size_text(2_400_000) == "2.4 MB"


def test_each_kind_of_design_gets_its_buttons(tmp_path: Path) -> None:
    root = tmp_path
    made = root / "designs" / "from_raycrafter" / "a"
    zemax = root / "designs" / "from_zemax" / "b"
    black = root / "designs" / "blackbox" / "c"
    for folder in (made, zemax, black):
        (folder / "HTML_summary").mkdir(parents=True)
        (folder / "design.json").write_text('{"zmx": "B file.ZMX"}')
    (made / "a.raycrafter").write_text("{}")
    (made / "a.zmx").write_text("x")
    (zemax / "B file.ZMX").write_text("x")
    (black / "c.raycrafter").write_text("{}")
    (black / "vendor").mkdir()
    (black / "vendor" / "secret.zmx").write_text("x")
    page = "<header><h1>t</h1>\n</header>"
    assert [f.name for _, f in downloads.download_files(made)] == ["a.raycrafter", "a.zmx"]
    assert [f.name for _, f in downloads.download_files(zemax)] == ["B file.ZMX"]
    assert [f.name for _, f in downloads.download_files(black)] == ["c.raycrafter"]
    assert 'href="../B%20file.ZMX"' in downloads.insert_downloads(page, zemax)
    assert "secret" not in downloads.insert_downloads(page, black)
    assert downloads.insert_downloads(page, black).count('class="open-in-raycrafter" hidden') == 1
    assert 'data-repo-path="designs/blackbox/c/c.raycrafter"' in downloads.insert_downloads(
        page, black
    )
    assert "open-in-raycrafter" not in downloads.insert_downloads(page, zemax)


@pytest.mark.parametrize("design_dir", DESIGNS, ids=lambda path: path.name)
def test_committed_pages_link_existing_files(design_dir: Path) -> None:
    page = page_of(design_dir)
    if page is None:
        pytest.skip("no page")
    links = LINK.findall(page)
    expected = downloads.download_files(design_dir)
    assert len(links) == len(expected)
    for (href, name), (_, path) in zip(links, expected):
        assert (design_dir / "HTML_summary" / href.replace("%20", " ")).resolve() == path.resolve()
        assert path.is_file() and name == path.name
        assert "vendor" not in path.parts


def test_blackbox_pages_offer_only_the_bench() -> None:
    for design_dir in (REPO / "designs" / "blackbox").glob("*/design.json"):
        names = [path.suffix for _, path in downloads.download_files(design_dir.parent)]
        assert names in ([".raycrafter"], [])


def test_a_bench_with_a_vendors_black_box_says_its_zmx_has_a_placeholder(tmp_path: Path) -> None:
    from evaluation_tools.from_zemax import black_box_splice

    folder = tmp_path / "designs" / "from_raycrafter" / "bench"
    folder.mkdir(parents=True)
    (folder / "bench.raycrafter").write_text("{}")
    blocks = black_box_splice.placeholder_blocks("Maker Box", 1, (-1.0, 65.0, 20.0))
    text = black_box_splice.joined(["VERS 240000"], [["SURF 0", "  DISZ 1.0"], *blocks], [])
    (folder / "bench.zmx").write_text(text)
    labels = [label for label, _ in downloads.download_files(folder)]
    assert labels[1].endswith("(the vendor's black box is a placeholder in it)")
    (folder / "bench.zmx").write_text("VERS 240000\nSURF 0\n  DISZ 1.0\n")
    assert [label for label, _ in downloads.download_files(folder)][1] == (
        ".zmx exported by RayCrafter"
    )
