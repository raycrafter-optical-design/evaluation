"""The three figures of the "Failures by cause" page, drawn with matplotlib on a white plate.

* ``cause_bars``: how many partial and fail rows each kind of cause has (stacked bars);
* ``heat_map``: quantity (rows) against kind of cause (columns), a grid for fails and one for
  partials;
* ``design_matrix``: which designs fail or are partial in which quantity (a dot each).

The colours are the site's: fail is ``style.css``'s ``--bad`` red and partial its ``--warn`` amber
(a lighter amber, which reads on white where the brown text colour does not). Every cell and dot
also carries its count or a shape, so nothing rests on colour alone. All take the records built by
``pages/failures_page.collect`` (``quantity``, ``group``, ``result``, ``design`` and ``kind``).
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from evaluation_tools import plot_style  # noqa: E402, F401 - the site's lettering
from evaluation_tools.failure_causes import GROUPS, NONE, QUANTITIES  # noqa: E402

FAIL_COLOUR = "#a32a2a"
PARTIAL_COLOUR = "#e3a21a"
# The site's ink and muted ink (style.css --ink, --muted).
INK = "#3b2f22"
MUTED = "#66553f"
FAIL_MAP = LinearSegmentedColormap.from_list("fail", ["#ffffff", "#e8a3a3", FAIL_COLOUR])
PARTIAL_MAP = LinearSegmentedColormap.from_list("partial", ["#ffffff", "#f5d98e", "#d18f0a"])
DPI = 160


def _save(figure: plt.Figure, path: Path) -> None:
    """Write the figure on a white plate and close it."""
    figure.savefig(path, dpi=DPI, facecolor="white", bbox_inches="tight")
    plt.close(figure)


def used_causes(records: list[dict]) -> list[str]:
    """The kinds of cause that some record has (``failure_causes.GROUPS``), in the page's
    order."""
    present = {record["group"] for record in records}
    return [group for group in GROUPS if group in present]


def used_quantities(records: list[dict]) -> list[str]:
    """The quantities that some record has, the most failing first."""
    counts = Counter(record["quantity"] for record in records)
    return sorted(
        (q for q in QUANTITIES if counts[q]), key=lambda q: (-counts[q], QUANTITIES.index(q))
    )


def cause_bars(records: list[dict], path: Path, title: str) -> None:
    """Stacked horizontal bars: fail and partial rows for each cause, with their counts."""
    causes = used_causes(records)
    fails = [sum(r["group"] == c and r["result"] == "fail" for r in records) for c in causes]
    partials = [sum(r["group"] == c and r["result"] == "partial" for r in records) for c in causes]
    figure, axes = plt.subplots(figsize=(7.2, 0.55 * len(causes) + 1.1))
    positions = np.arange(len(causes))
    axes.barh(positions, fails, color=FAIL_COLOUR, label="fail", height=0.62)
    axes.barh(positions, partials, left=fails, color=PARTIAL_COLOUR, label="partial", height=0.62)
    for position, fail, partial in zip(positions, fails, partials, strict=True):
        if fail:
            axes.text(
                fail / 2,
                position,
                str(fail),
                ha="center",
                va="center",
                color="white",
                fontsize=10,
                fontweight="bold",
            )
        if partial:
            axes.text(
                fail + partial / 2,
                position,
                str(partial),
                ha="center",
                va="center",
                color=INK,
                fontsize=10,
                fontweight="bold",
            )
        axes.text(
            fail + partial + 0.3,
            position,
            f"{fail + partial}",
            va="center",
            color=MUTED,
            fontsize=9,
        )
    axes.set_yticks(positions, [GROUPS[c] for c in causes], fontsize=10)
    for label, cause in zip(axes.get_yticklabels(), causes, strict=True):
        if cause == NONE:
            # A row without a recorded cause is a gap in our records, not a worse failure:
            # muted ink, as on the landing page's tile (#225).
            label.set_fontstyle("italic")
            label.set_color(MUTED)
    axes.invert_yaxis()
    axes.set_xlabel("rows that do not match Zemax", color=MUTED)
    axes.set_title(title, loc="left", fontsize=11, color=INK)
    axes.legend(frameon=False, loc="upper right", bbox_to_anchor=(1.0, 1.12), ncol=2)
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    _save(figure, path)


def heat_map(records: list[dict], path: Path, title: str) -> None:
    """Quantity against cause, a grid of fails and a grid of partials, the count in each cell."""
    causes, quantities = used_causes(records), used_quantities(records)
    figure, grids = plt.subplots(
        1, 2, figsize=(2.0 + 2.0 * len(causes) * 0.9, 0.42 * len(quantities) + 2.2), sharey=True
    )
    for axes, status, colours in zip(
        grids, ("fail", "partial"), (FAIL_MAP, PARTIAL_MAP), strict=True
    ):
        counts = np.array(
            [
                [
                    sum(
                        r["quantity"] == q and r["group"] == c and r["result"] == status
                        for r in records
                    )
                    for c in causes
                ]
                for q in quantities
            ]
        )
        # a cell with any row is at least a third of the way up the scale, so a 1 shows
        shade = np.where(counts > 0, 0.35 + 0.65 * counts / max(counts.max(), 1), 0.0)
        axes.imshow(shade, cmap=colours, vmin=0, vmax=1, aspect="auto")
        axes.set_xticks(
            range(len(causes)), [GROUPS[c] for c in causes], rotation=40, ha="right", fontsize=9
        )
        axes.set_yticks(range(len(quantities)), quantities, fontsize=10)
        axes.set_xticks(np.arange(-0.5, len(causes)), minor=True)
        axes.set_yticks(np.arange(-0.5, len(quantities)), minor=True)
        axes.grid(which="minor", color="white", linewidth=2)
        axes.tick_params(which="both", length=0)
        for row_index, column_index in zip(*np.nonzero(counts), strict=True):
            value = counts[row_index, column_index]
            dark = shade[row_index, column_index] > 0.7 and status == "fail"
            axes.text(
                column_index,
                row_index,
                str(value),
                ha="center",
                va="center",
                fontsize=11,
                fontweight="bold",
                color="white" if dark else INK,
            )
        axes.set_title(
            f"{status} ({counts.sum()})",
            loc="left",
            fontsize=11,
            color=FAIL_COLOUR if status == "fail" else "#8a5a00",
            fontweight="bold",
        )
        for side in axes.spines.values():
            side.set_visible(False)
    figure.suptitle(title, x=0.01, ha="left", fontsize=11, color=INK)
    figure.tight_layout()
    _save(figure, path)


def design_matrix(records: list[dict], path: Path, title: str) -> None:
    """One row for each design with a failure, one column for each quantity: a red circle where
    the design fails in it, an amber diamond where it is partial (the worse of the two, with the
    number of rows where there is more than one). Designs with the same pattern sit together."""
    quantities = used_quantities(records)
    worst: dict[tuple[str, str], str] = {}
    rows_in: Counter = Counter()
    for record in records:
        key = (record["design"], record["quantity"])
        rows_in[key] += 1
        if worst.get(key) != "fail":
            worst[key] = record["result"]
    designs = list(dict.fromkeys(record["design"] for record in records))
    kinds = {record["design"]: record["kind"] for record in records}
    kind_order = {"from_zemax": 0, "from_raycrafter": 1, "blackbox": 2}

    severity = {"fail": 2, "partial": 1}

    def pattern(design: str) -> tuple:
        """Kind, then worst-first by quantity, so that designs with one pattern are together."""
        scores = (severity.get(worst.get((design, q)), 0) for q in quantities)
        return (kind_order[kinds[design]], *(-score for score in scores), design)

    designs.sort(key=pattern)
    figure, axes = plt.subplots(figsize=(1.6 + 0.72 * len(quantities), 0.27 * len(designs) + 1.8))
    for row_index, design in enumerate(designs):
        for column_index, quantity in enumerate(quantities):
            status = worst.get((design, quantity))
            if not status:
                continue
            fail = status == "fail"
            axes.scatter(
                column_index,
                row_index,
                s=120,
                marker="o" if fail else "D",
                color=FAIL_COLOUR if fail else PARTIAL_COLOUR,
                zorder=3,
            )
            if rows_in[(design, quantity)] > 1:
                axes.text(
                    column_index,
                    row_index,
                    str(rows_in[(design, quantity)]),
                    ha="center",
                    va="center",
                    fontsize=7,
                    color="white" if fail else INK,
                    zorder=4,
                    fontweight="bold",
                )
    axes.set_yticks(range(len(designs)), designs, fontsize=10)
    axes.set_xticks(range(len(quantities)), quantities, rotation=40, ha="left", fontsize=10)
    axes.xaxis.tick_top()
    axes.set_xlim(-0.6, len(quantities) - 0.4)
    axes.set_ylim(len(designs) - 0.5, -0.5)
    axes.grid(color="#ece4d4", linewidth=0.8, zorder=0)
    axes.tick_params(length=0)
    for side in axes.spines.values():
        side.set_visible(False)
    axes.scatter([], [], s=70, marker="o", color=FAIL_COLOUR, label="fail")
    axes.scatter([], [], s=70, marker="D", color=PARTIAL_COLOUR, label="partial")
    axes.legend(
        frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.04 - 1.0 / len(designs)), ncol=2
    )
    height = figure.get_size_inches()[1]
    figure.subplots_adjust(top=1 - 1.75 / height)
    figure.suptitle(title, x=0.02, y=0.995, ha="left", fontsize=11, color=INK)
    _save(figure, path)
