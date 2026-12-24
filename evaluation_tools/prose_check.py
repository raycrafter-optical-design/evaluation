"""Checks of a design's hand-written text against its own numbers.

The text of a page (``lede``, ``not_working`` and ``findings`` in ``design.json``, and
``HTML_summary/template.html``) is written by hand and goes stale when an analysis is re-run.
Two checks find the commonest kinds of staleness (``tests/test_unit/test_design_prose.py`` runs
them on every design):

- **A number that no table or analysis file holds.** Each number in the prose must be within
  rounding of a number in the design's analysis JSON files or in a table cell of its generated
  page (which come from the verdict rows), in the same unit or a multiple of 10 away (mm and
  um, a fraction and a percentage). Numbers that rightly come from elsewhere (Zemax's own
  output files, an earlier run quoted as history, a part number) are listed with a reason in
  ``tests/test_unit/prose_number_exceptions.json``.
- **A closed issue quoted as open.** A sentence that cites a closed issue must not also say the
  cause is "not located", or that something is "still open".

Both are heuristics: they find a stale number only if no other number in the data happens to
match it, and an integer that ends a sentence and is followed by a capital letter is taken for
a list number and skipped.
"""

from __future__ import annotations

import html
import json
import math
import re
from pathlib import Path

import numpy as np

NUMBER = re.compile(r"(?<![\w.#/-])[-−]?\d+(?:\.\d+)?(?:e[-−]?\d+)?")
# Where a number is a name or an index, not a result.
ISSUE_WORDS = re.compile(
    r"(?:issues?|#|PR|round|run)\s*\d+(?:\s*(?:to|and|,)\s*\d+)*", flags=re.IGNORECASE
)
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
# Not the exponent of a number that ends a sentence ("by 7.09e-4. Optiland"), which is a result.
LIST_NUMBER = re.compile(r"(?<![\d.e\-−])\d{1,2}\.(?=\s+[A-Z])")
# A quantity may be quoted in another unit: mm and um, a fraction and a percentage, nm.
UNIT_SCALES = (1, 1e3, 1e-3, 100, 1e-2, 1e6, 1e-6, 1e9)
NOT_LOCATED = re.compile(
    r"not located|not yet established|still open|is open|\bopen\b(?! the)", flags=re.IGNORECASE
)
ISSUE_LINK = re.compile(r"\b(raycrafter|evaluation) #(\d+)")
MACHINE_KEYS = ("issue", "ref", "kind", "rows")


def prose_of(design_dir: Path) -> dict[str, str]:
    """The hand-written texts of a design, by name, as they are in the files (with their HTML)."""
    design = json.loads((design_dir / "design.json").read_text(encoding="utf-8"))
    texts: dict[str, str] = {}
    if "lede" in design:
        texts["lede"] = design["lede"]
    for index, item in enumerate(design.get("not_working", [])):
        # "issue" is the number of an issue in upstream/, a name and not a result; "ref",
        # "kind" and "rows" are the cause's record (failure_causes.recorded_causes), not prose
        texts[f"not_working[{index}]"] = " ".join(
            str(value) for key, value in item.items() if key not in MACHINE_KEYS
        )
    for index, finding in enumerate(design.get("findings", [])):
        texts[f"findings[{index}]"] = finding
    template = design_dir / "HTML_summary" / "template.html"
    if template.exists():
        texts["template.html"] = template.read_text(encoding="utf-8")
    return texts


def plain_text(raw: str) -> str:
    """The text of some HTML: no scripts, styles, tags or entities, links kept as their text."""
    raw = re.sub(r"<(script|style)\b.*?</\1>", " ", raw, flags=re.DOTALL | re.IGNORECASE)
    raw = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()


def numbers_in(raw: str) -> list[str]:
    """The numbers of a text as written (``"0.0023"``, ``"1e-6"``), leaving out dates, issue
    and pull request numbers and list numbers, which are names and not results."""
    text = plain_text(raw)
    for pattern in (DATE, ISSUE_WORDS, LIST_NUMBER):
        text = pattern.sub(" ", text)
    return [match.group().replace("−", "-").lstrip("-") for match in NUMBER.finditer(text)]


def _numbers_of_json(value: object, found: list[float]) -> None:
    """Every finite number in some parsed JSON, appended to ``found``."""
    if isinstance(value, bool):
        return
    if isinstance(value, int | float):
        if math.isfinite(value):
            found.append(abs(float(value)))
    elif isinstance(value, dict):
        for item in value.values():
            _numbers_of_json(item, found)
    elif isinstance(value, list):
        for item in value:
            _numbers_of_json(item, found)


def design_numbers(design_dir: Path) -> np.ndarray:
    """Sorted absolute values of every number the design's analysis holds: its analysis JSON
    files, ``comparison.json`` and the cells of the tables of its generated page."""
    found: list[float] = []
    paths = [*design_dir.glob("*_analysis/*.json"), design_dir / "comparison.json"]
    for path in paths:
        if path.exists():
            _numbers_of_json(json.loads(path.read_text(encoding="utf-8")), found)
    page = design_dir / "HTML_summary" / "index.html"
    if page.exists():
        for cell in re.finditer(
            r"<t[dh][^>]*>(.*?)</t[dh]>", page.read_text(encoding="utf-8"), re.S
        ):
            found.extend(float(text) for text in numbers_in(cell.group(1)))
    return np.sort(np.array(found))


def within_rounding(written: str, pool: np.ndarray) -> bool:
    """Whether a number as written is within its own rounding of a number in ``pool`` (sorted),
    in the same unit or one of ``UNIT_SCALES`` away."""
    value = float(written)
    if value == 0:
        return True
    mantissa, _, exponent = written.lower().partition("e")
    decimals = len(mantissa.partition(".")[2])
    half_step = 0.5 * 10 ** (-decimals) * 10 ** (int(exponent) if exponent else 0)
    for scale in UNIT_SCALES:
        low = (value - half_step) / scale
        high = (value + half_step) / scale
        first = np.searchsorted(pool, low * (1 - 1e-9) - 1e-300)
        after = np.searchsorted(pool, high * (1 + 1e-9) + 1e-300)
        if after > first:
            return True
    return False


def unmatched_numbers(texts: dict[str, str], pool: np.ndarray) -> list[tuple[str, str]]:
    """``(text name, number)`` of every number of the texts that no number of ``pool`` matches."""
    return [
        (name, written)
        for name, raw in texts.items()
        for written in numbers_in(raw)
        if not within_rounding(written, pool)
    ]


def closed_as_open(texts: dict[str, str], closed: dict[str, set[int]]) -> list[tuple[str, str]]:
    """``(text name, clause)`` of every clause (a sentence, cut at ";" and ":") that cites a
    closed issue and says a cause is "not located" or that something is open.

    ``closed`` maps a repository ("raycrafter" or "evaluation") to its closed issue numbers.
    """
    flagged = []
    for name, raw in texts.items():
        sentences = re.split(r"(?<=[a-z0-9)])\.\s+(?=[A-Z])", plain_text(raw))
        for sentence in (clause for text in sentences for clause in re.split(r"[;:]", text)):
            cited = [(repo, int(n)) for repo, n in ISSUE_LINK.findall(sentence)]
            is_closed = any(number in closed.get(repo, set()) for repo, number in cited)
            if is_closed and NOT_LOCATED.search(sentence):
                flagged.append((name, sentence))
    return flagged
