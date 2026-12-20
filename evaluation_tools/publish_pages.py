"""Publish the site: build every page, gather the files the pages link to, and push them to the
``gh-pages`` branch, which GitHub Pages serves.

Usage (from the repository root)::

    uv run python -m evaluation_tools.publish_pages             # build, check, publish
    uv run python -m evaluation_tools.publish_pages --dry-run   # build and check only

The figures and pages are generated (the comparisons draw the figures, ``build_summary.py``
writes the pages) and are not committed on ``main``: each figure redrawn stayed in its history,
140 MiB of old figures by 2026-12. ``gh-pages`` is one commit with no parent, replaced at each
publish, so the published files leave no history.

What is published: every page ``build_summary.py`` writes, and every file a page links to,
followed from page to page (figures, stylesheets, scripts, the designs' ``.zmx`` and
``.raycrafter`` downloads). A page that links to a missing file stops the publish, with the file
named: run the comparison that draws it first. Publish only from a machine where the analyses
were run at the pin committed, and only a commit that is on ``origin/main``, with no changes to
tracked files: the site is then that commit's.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote

from evaluation_tools.designs import REPO_ROOT

BRANCH = "gh-pages"
# Pages' links: src="..." and href="...".
LINK = re.compile(r'(?:src|href)="([^"]*)"')
# Folders whose HTML is not a page of the site: the tools' own, tests, venvs.
NOT_SITE = ("evaluation_tools", "tests", ".venv", ".git", "vendor", "node_modules")
# Folders anywhere whose pages are kept, not shown: an old run's (published only if linked to).
ARCHIVED = ("superseded", "Zemax_reference_output")
TEMPLATE_NAME = "template.html"


def site_pages(root: Path = REPO_ROOT) -> list[Path]:
    """Every page of the site in the working tree: each ``.html`` file but the templates and
    those in ``NOT_SITE`` folders."""
    pages = []
    for path in root.rglob("*.html"):
        relative = path.relative_to(root)
        if relative.parts[0] in NOT_SITE or path.name == TEMPLATE_NAME:
            continue
        if any(part in ARCHIVED for part in relative.parts):
            continue
        pages.append(path)
    return sorted(pages)


def local_target(page: Path, link: str) -> Path | None:
    """The file a link on ``page`` points to in the working tree, or None for a link that leaves
    the site (a scheme such as ``https:``, ``mailto:``, ``//``) or stays on the page (``#``).
    A link to a folder points to its ``index.html``."""
    if not link or link.startswith(("#", "//")) or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", link):
        return None
    path_part = unquote(link.split("#", 1)[0].split("?", 1)[0])
    if not path_part:
        return None
    target = (page.parent / path_part).resolve()
    if path_part.endswith("/") or target.is_dir():
        target = target / "index.html"
    return target


def gather(root: Path = REPO_ROOT) -> tuple[list[Path], list[tuple[Path, str]]]:
    """The files to publish (paths in the working tree), and the links that point to no file,
    each with the page it is on. Pages are followed to the pages they link to. (A link to a page
    that is missing is among them: ``main`` tells the two apart.)"""
    root = root.resolve()
    queue = [page.resolve() for page in site_pages(root)]
    seen: set[Path] = set(queue)
    missing: list[tuple[Path, str]] = []
    while queue:
        page = queue.pop()
        text = page.read_text(encoding="utf-8", errors="replace")
        for link in LINK.findall(text):
            target = local_target(page, link)
            if target is None or target in seen:
                continue
            if not target.is_relative_to(root):
                missing.append((page, link))  # outside the repository: never published
                continue
            if not target.is_file():
                missing.append((page, link))
                continue
            seen.add(target)
            if target.suffix == ".html":
                queue.append(target)
    return sorted(seen), missing


def is_page_link(link: str) -> bool:
    """Whether a link is to a page (an ``.html`` file or a folder's), not to a file it shows."""
    path_part = link.split("#", 1)[0].split("?", 1)[0]
    return path_part.endswith(("/", ".html"))


def git(*arguments: str, root: Path = REPO_ROOT, env: dict | None = None, text_in: str = "") -> str:
    """Run git in ``root`` and return its output, stripped."""
    result = subprocess.run(
        ["git", *arguments],
        cwd=root,
        env=env,
        input=text_in,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def refuse_if_not_published_commit(root: Path = REPO_ROOT) -> str:
    """The commit the site is built from: HEAD. Raises ``SystemExit`` if tracked files have
    changes, or if HEAD is not on ``origin/main`` (the site would show work not on main)."""
    if git("status", "--porcelain", "--untracked-files=no", root=root):
        raise SystemExit("Tracked files have changes: commit them to main first.")
    git("fetch", "--quiet", "origin", "main", root=root)
    head = git("rev-parse", "HEAD", root=root)
    on_main = subprocess.run(
        ["git", "merge-base", "--is-ancestor", head, "FETCH_HEAD"], cwd=root, check=False
    )
    if on_main.returncode != 0:
        raise SystemExit("HEAD is not on origin/main: push it first.")
    return head


def publish(files: list[Path], commit: str, root: Path = REPO_ROOT) -> str:
    """Push ``files`` as the only commit of ``gh-pages`` and return that commit. The tree is
    built in a temporary index, so the working tree and main's index are not touched."""
    root = root.resolve()
    with tempfile.TemporaryDirectory() as folder:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(folder) / "index")}
        relative = "\n".join(str(path.relative_to(root)) for path in files)
        # -f: the generated files are git-ignored on main.
        git("add", "-f", "--pathspec-from-file=-", root=root, env=env, text_in=relative)
        # No Jekyll: GitHub Pages would leave out files and folders starting with "_".
        empty = git("hash-object", "-w", "--stdin", root=root, text_in="")
        git("update-index", "--add", "--cacheinfo", f"100644,{empty},.nojekyll", root=root, env=env)
        tree = git("write-tree", root=root, env=env)
    message = f"The site built from main {commit[:10]}"
    site_commit = git("commit-tree", tree, "-m", message, root=root)
    git("push", "--force", "--quiet", "origin", f"{site_commit}:refs/heads/{BRANCH}", root=root)
    return site_commit


def main(arguments: list[str] | None = None) -> int:
    """Build, gather and check, then publish unless ``--dry-run``."""
    arguments = sys.argv[1:] if arguments is None else arguments
    dry_run = "--dry-run" in arguments
    commit = "" if dry_run else refuse_if_not_published_commit()
    from evaluation_tools import build_summary

    build_summary.main()
    files, missing = gather()
    size_mb = sum(path.stat().st_size for path in files) / 1e6
    print(f"{len(files)} files, {size_mb:.0f} MB")
    # A page not built yet (a design Zemax has not been run on, linked from another's prose)
    # is a warning: it is there once the design is run. Any other file missing stops it.
    pages_missing = [(page, link) for page, link in missing if is_page_link(link)]
    files_missing = [(page, link) for page, link in missing if not is_page_link(link)]
    for page, link in pages_missing:
        print(f"  page not built yet: {link} (on {page.relative_to(REPO_ROOT.resolve())})")
    if files_missing:
        for page, link in files_missing:
            print(f"  missing: {link} (on {page.relative_to(REPO_ROOT.resolve())})")
        print(f"{len(files_missing)} links point to no file: nothing published.")
        return 1
    if dry_run:
        return 0
    site_commit = publish(files, commit)
    print(f"published {BRANCH} {site_commit[:10]} from main {commit[:10]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
