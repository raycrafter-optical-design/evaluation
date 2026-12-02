"""Writing a generated page to disk, the same way for every page."""

from __future__ import annotations

from pathlib import Path


def write_page(path: Path, page: str) -> None:
    """Write ``page`` with no trailing spaces and one final newline.

    A placeholder that fills with nothing leaves its indentation behind; stripping it here keeps
    the generated pages exactly as the pre-commit hooks want them, so that rebuilding a page
    from unchanged data changes nothing.
    """
    lines = [line.rstrip() for line in page.splitlines()]
    path.write_text("\n".join(lines).rstrip("\n") + "\n", encoding="utf-8")
