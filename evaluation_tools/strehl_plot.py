"""Strehl ratio against field with every number Zemax gives, the band between them, and RayCrafter.

Zemax's Huygens PSF prints one Strehl ratio, its Wavefront Map gives the Strehl ratio of that
wavefront, and where it ran an FFT PSF its peak is a third. Where they differ by more than the
fail limit ("matching Zemax" is then not well defined) the plot shows each as its own mark, shades
the band between the highest and the lowest, and puts RayCrafter's value beside it
(``zemax_spread.strehl_numbers``). In the colours and markers of ``plot_style``.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from evaluation_tools.pages.tolerances import STREHL  # noqa: E402
from evaluation_tools.plot_style import RAYCRAFTER_MARKS, ZEMAX_COLOUR  # noqa: E402
from evaluation_tools.zemax_spread import strehl_numbers  # noqa: E402

# One marker per Zemax number, all in Zemax's red; open shapes, as everywhere for Zemax.
ZEMAX_NUMBER_MARKS = {
    "Zemax Huygens PSF": {"marker": "o", "ms": 8},
    "Zemax Wavefront Map": {"marker": "s", "ms": 7},
    "Zemax FFT PSF peak": {"marker": "^", "ms": 7},
}


def draw_strehl_spread(fields: list[tuple[float, dict]], unit: str, title: str, path: Path) -> Path:
    """Write the plot of Zemax's Strehl numbers and RayCrafter's against field.

    Parameters
    ----------
    fields : list of (float, dict)
        For each field its value and its ``strehl_evidence`` entry (``zemax`` and the other
        Zemax numbers, ``raycrafter``). A field with no RayCrafter number is drawn without it.
    unit : str
        The field's unit for the axis ("deg" or "mm").
    title : str
        The plot's title.
    path : pathlib.Path
        The PNG to write.

    Returns
    -------
    pathlib.Path
        ``path``.
    """
    figure, axes = plt.subplots(figsize=(6.4, 4.2))
    rows = sorted(
        ((value, strehl_numbers(entry), entry.get("raycrafter")) for value, entry in fields),
        key=lambda row: row[0],
    )
    rows = [row for row in rows if row[1]]
    positions = [row[0] for row in rows]
    lowest = [min(row[1].values()) for row in rows]
    highest = [max(row[1].values()) for row in rows]
    if len(rows) > 2:  # a band between two fields would suggest a curve that was not computed
        axes.fill_between(
            positions,
            lowest,
            highest,
            color=ZEMAX_COLOUR,
            alpha=0.3,
            lw=0,
            label="Band between Zemax's numbers",
        )
    axes.vlines(positions, lowest, highest, color=ZEMAX_COLOUR, lw=9, alpha=0.3, zorder=2)
    for label, marks in ZEMAX_NUMBER_MARKS.items():
        points = [(row[0], row[1][label]) for row in rows if label in row[1]]
        if points:
            axes.plot(
                *zip(*points),
                color=ZEMAX_COLOUR,
                ls="none",
                mfc="none",
                mew=1.4,
                zorder=10,
                label=label,
                **marks,
            )
    ours = [(row[0], row[2]) for row in rows if row[2] is not None]
    if ours:
        axes.plot(*zip(*ours), **RAYCRAFTER_MARKS | {"ms": 6}, label="RayCrafter")
    spread = max((high - low for low, high in zip(lowest, highest)), default=0.0)
    verdict = (
        f"more than the fail limit ({STREHL.partial:g})"
        if spread > STREHL.partial
        else f"within the fail limit ({STREHL.partial:g})"
    )
    axes.text(
        0.98,
        0.97,
        f"Zemax's own Strehl numbers differ by up to {spread:.3f}:\n{verdict}",
        transform=axes.transAxes,
        ha="right",
        va="top",
        fontsize=7,
        bbox={"boxstyle": "round", "fc": "white", "ec": ZEMAX_COLOUR, "alpha": 0.9},
    )
    axes.set_xlabel(f"Field ({unit})")
    axes.set_ylabel("Strehl ratio")
    axes.set_ylim(0, 1.05)
    axes.set_title(title, fontsize=9)
    axes.grid(alpha=0.3)
    axes.legend(fontsize=8, loc="lower left")
    figure.tight_layout()
    figure.savefig(path, dpi=130)
    plt.close(figure)
    return path


STREHL_SPREAD_FIGURE = "strehl_zemax_spread"


def strehl_spread_figure(
    fields: list[tuple[float, dict]], unit: str, title: str, output: Path
) -> dict[str, str]:
    """Draw ``figs/strehl_zemax_spread.png`` if Zemax's own Strehl numbers differ at some field by
    more than the fail limit (``tolerances.STREHL.partial``); else draw nothing.

    Parameters
    ----------
    fields, unit, title
        As for ``draw_strehl_spread``.
    output : pathlib.Path
        The design's ``raycrafter_analysis`` folder.

    Returns
    -------
    dict
        ``{"strehl_zemax_spread": "figs/strehl_zemax_spread.png"}`` for the results' ``figs``, or
        empty where there is no such spread.
    """
    from evaluation_tools.zemax_spread import strehl_spread

    if not any(strehl_spread(entry) > STREHL.partial for _, entry in fields):
        return {}
    (output / "figs").mkdir(parents=True, exist_ok=True)
    draw_strehl_spread(fields, unit, title, output / "figs" / f"{STREHL_SPREAD_FIGURE}.png")
    return {STREHL_SPREAD_FIGURE: f"figs/{STREHL_SPREAD_FIGURE}.png"}
