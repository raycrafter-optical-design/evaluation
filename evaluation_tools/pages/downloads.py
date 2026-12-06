"""Download buttons on a design's page: its RayCrafter bench and the ``.zmx`` Zemax was run on
(evaluation #154).

GitHub Pages serves the repository root, so the committed files are already published; a button
only links to them (``download`` attribute, file name and size shown). Nothing else is
published for the purpose, and a vendor's file never is: a black box has only the RayCrafter
bench, which ``blackbox/raycrafter_comparison.py`` saves beside ``design.json``.

* ``designs/from_raycrafter/<name>/``: ``<name>.raycrafter`` and the exported ``<name>.zmx`` (for a
  bench with a vendor's black box, the file with a placeholder for the box: Zemax was run on it
  with the vendor's surfaces put in, which are never published).
* ``designs/from_zemax/<name>/``: the source ``.zmx`` (``design.json``'s ``zmx``).
* ``designs/blackbox/<name>/``: ``<name>.raycrafter`` only.

The block also holds a hidden container for a later "Open in RayCrafter" button (raycrafter
#292): it carries the ``.raycrafter`` file's path in the repository as ``data-repo-path``.
"""

from __future__ import annotations

import html
import urllib.parse
from pathlib import Path

from evaluation_tools.designs import load_json
from evaluation_tools.from_zemax import black_box_splice

PAGE_TO_DESIGN = "../"  # the page is in <design>/HTML_summary/


def zmx_label(zmx: Path) -> str:
    """What an exported ``.zmx`` is called on its button. A bench with a vendor's black box has
    only a placeholder for the box in it (the vendor's file is never published), and says so."""
    if black_box_splice.has_placeholder(black_box_splice.read_zmx_text(zmx)):
        return ".zmx exported by RayCrafter (the vendor's black box is a placeholder in it)"
    return ".zmx exported by RayCrafter"


def download_files(design_dir: Path) -> list[tuple[str, Path]]:
    """The ``(button label, file)`` pairs of a design that exist, the RayCrafter bench first."""
    files: list[tuple[str, Path]] = []
    bench = design_dir / f"{design_dir.name}.raycrafter"
    if bench.is_file():
        files.append(("RayCrafter bench", bench))
    if design_dir.parent.name == "from_raycrafter":
        zmx = design_dir / f"{design_dir.name}.zmx"
        if zmx.is_file():
            files.append((zmx_label(zmx), zmx))
    elif design_dir.parent.name == "from_zemax":
        name = load_json(design_dir / "design.json").get("zmx")
        if name and (design_dir / name).is_file():
            files.append((".zmx the design was made in", design_dir / name))
    return files


def size_text(size_bytes: int) -> str:
    """A file size for a button: ``812 B``, ``44 kB`` or ``1.2 MB``."""
    if size_bytes < 1000:
        return f"{size_bytes} B"
    if size_bytes < 10_000:
        return f"{size_bytes / 1000:.1f} kB"
    if size_bytes < 1_000_000:
        return f"{size_bytes / 1000:.0f} kB"
    return f"{size_bytes / 1_000_000:.1f} MB"


def button_html(label: str, path: Path, repo_root: Path) -> str:
    """One download button: the file's name and size, ``download`` set, its repo path in
    ``data-repo-path``."""
    link = PAGE_TO_DESIGN + urllib.parse.quote(path.name)
    repo_path = path.relative_to(repo_root).as_posix()
    return (
        f'<a class="download" href="{link}" download="{html.escape(path.name)}" '
        f'data-repo-path="{html.escape(repo_path)}">'
        f'<span class="download-kind">{html.escape(label)}</span>'
        f'<span class="download-name">{html.escape(path.name)}</span>'
        f'<span class="download-size">{size_text(path.stat().st_size)}</span></a>'
    )


def downloads_html(design_dir: Path) -> str:
    """The block of download buttons, or "" for a design with no file to give."""
    files = download_files(design_dir)
    if not files:
        return ""
    repo_root = design_dir.parents[2]
    lines = ['  <div class="downloads">']
    lines += [f"    {button_html(label, path, repo_root)}" for label, path in files]
    bench = [path for label, path in files if path.suffix == ".raycrafter"]
    if bench:
        # Placeholder for the "Open in RayCrafter" button (raycrafter #292): fill and unhide.
        repo_path = bench[0].relative_to(repo_root).as_posix()
        lines.append(
            '    <div class="open-in-raycrafter" hidden '
            f'data-repo-path="{html.escape(repo_path)}"></div>'
        )
    lines.append("  </div>")
    return "\n".join(lines) + "\n"


def insert_downloads(page: str, design_dir: Path) -> str:
    """``page`` with the download buttons under its title (nothing without files).

    They go straight after the ``<h1>``, as the lede and any callout in the header differ in
    length from page to page and would push them out of sight.
    """
    block = downloads_html(design_dir)
    if not block or "</h1>\n" not in page:
        return page
    return page.replace("</h1>\n", "</h1>\n" + block, 1)
