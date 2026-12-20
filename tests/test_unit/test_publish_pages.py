"""What ``publish_pages`` publishes: the site's pages and every file they link to, followed from
page to page; links that point to no file are reported (pages apart from other files)."""

from evaluation_tools import publish_pages


def write(path, text=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_the_pages_and_what_they_link_to_are_gathered_and_followed(tmp_path):
    write(tmp_path / "index.html", '<a href="designs/a/HTML_summary/">A</a><link href="style.css">')
    write(tmp_path / "style.css")
    write(
        tmp_path / "designs/a/HTML_summary/index.html",
        '<img src="../figs/spots.png"><a href="../a.zmx#top">zmx</a>'
        '<a href="https://example.org/x.png">out</a><a href="#here">here</a>',
    )
    write(tmp_path / "designs/a/figs/spots.png", "png")
    write(tmp_path / "designs/a/a.zmx")
    write(tmp_path / "designs/a/not_linked.png", "png")

    files, missing = publish_pages.gather(tmp_path)

    names = {path.relative_to(tmp_path.resolve()).as_posix() for path in files}
    assert names == {
        "index.html",
        "style.css",
        "designs/a/HTML_summary/index.html",
        "designs/a/figs/spots.png",
        "designs/a/a.zmx",
    }
    assert missing == []


def test_templates_tools_and_archived_pages_are_not_pages_of_the_site(tmp_path):
    write(tmp_path / "index.html")
    write(tmp_path / "designs/a/HTML_summary/template.html", '<img src="gone.png">')
    write(tmp_path / "evaluation_tools/pages/page_wrapper.html", '<img src="gone.png">')
    write(tmp_path / "designs/a/superseded/old/HTML_summary/index.html", '<img src="gone.png">')

    files, missing = publish_pages.gather(tmp_path)

    assert [path.name for path in files] == ["index.html"] and missing == []


def test_a_missing_figure_is_reported_and_told_apart_from_a_page_not_built(tmp_path):
    page = write(
        tmp_path / "index.html",
        '<img src="figs/gone.png"><a href="designs/b/HTML_summary/">B</a><a href="c.html">C</a>',
    )

    _files, missing = publish_pages.gather(tmp_path)

    links = {link for _page, link in missing}
    assert links == {"figs/gone.png", "designs/b/HTML_summary/", "c.html"}
    assert all(found == page.resolve() for found, _link in missing)
    assert [publish_pages.is_page_link(link) for link in sorted(links)] == [True, True, False]


def test_a_link_out_of_the_repository_is_never_published(tmp_path):
    write(tmp_path / "outside.png", "png")
    write(tmp_path / "site/index.html", '<img src="../outside.png">')

    files, missing = publish_pages.gather(tmp_path / "site")

    assert [path.name for path in files] == ["index.html"]
    assert [link for _page, link in missing] == ["../outside.png"]
