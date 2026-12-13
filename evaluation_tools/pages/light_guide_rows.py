"""The verdict rows, loss table and method text of a light-guide design
(``from_raycrafter/light_guide_throughput.py``)."""

from __future__ import annotations

import html

from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import row, with_detail

IMAGE_SURFACE = "image surface"


def percent(share: float) -> str:
    """A share of the light as a percentage, to two decimals."""
    return f"{100 * share:.2f} %"


def light_guide_rows(guide: dict) -> list[dict]:
    """The two verdict rows: the throughput, and the rays whose fate differs.

    Parameters
    ----------
    guide : dict
        The ``light_guide`` entry of ``zemax_comparison.json``.
    """
    zemax, ours, same = guide["zemax"], guide["raycrafter"], guide["same_rays"]
    count = guide["rays"]
    throughput = row(
        "Throughput: share of the fibre's light on the detector",
        100 * abs(ours["throughput"] - zemax["throughput"]),
        tolerances.LIGHT_GUIDE_THROUGHPUT,
        with_detail(
            f"Zemax {percent(zemax['throughput'])} of {count} rays, RayCrafter's Light delivered "
            f"{percent(ours['throughput'])}.",
            f"Zemax's error is binomial, {percent(zemax['standard_error'])} (the Sobol rays do "
            f"better); RayCrafter's own is {percent(ours['standard_error'])}. RayCrafter's is "
            f"collected ({percent(ours['collected_of_all'])} of the light the guide emits) times "
            f"delivered ({percent(ours['geometric'])} of that). Its own optic on Zemax's rays "
            f"gives {percent(ours['on_the_zemax_rays'])}.",
        ),
    )
    differing = row(
        "The same rays: share whose fate differs",
        100 * same["share_differing"],
        tolerances.LIGHT_GUIDE_SAME_RAYS,
        with_detail(
            f"{same['differ']} of {count} rays are on the detector in one program and not in the "
            f"other ({same['only_zemax_delivers']} only in Zemax, "
            f"{same['only_raycrafter_delivers']} only in RayCrafter's optic).",
            "; ".join(
                f"{pair['rays']} rays: RayCrafter {pair['raycrafter']}, Zemax {pair['zemax']}"
                for pair in same["pairs"]
            ),
        ),
    )
    return [throughput, differing]


def losses_html(guide: dict) -> str:
    """The loss table: for each place, the share of all the light the guide emits lost there, in
    each program, and in Zemax what stopped it. No verdict."""
    lines = []
    for place in guide["losses"]:
        causes = ""
        if "vignetted" in place:
            parts = (
                (place["vignetted"], "vignetted"),
                (place["missed"], "missed a surface"),
                (place["tir"], "total internal reflection"),
                (place["other"], "other error"),
            )
            causes = ", ".join(f"{percent(share)} {text}" for share, text in parts if share)
        lines.append(
            f"    <tr><td>{html.escape(place['place'])}</td>"
            f'<td class="num">{percent(place["zemax"])}</td>'
            f'<td class="num">{percent(place["raycrafter"])}</td>'
            f'<td><span class="src">{html.escape(causes)}</span></td></tr>'
        )
    delivered = (
        f"    <tr><th>On the detector</th>"
        f'<th class="num">{percent(guide["zemax"]["throughput"])}</th>'
        f'<th class="num">{percent(guide["raycrafter"]["throughput"])}</th><th></th></tr>'
    )
    return (
        '  <div class="scroll"><table id="light-guide-losses">\n'
        "  <thead><tr><th>Where the light is lost</th>"
        '<th class="num">Zemax</th><th class="num">RayCrafter</th>'
        "<th>What stopped it in Zemax</th></tr></thead>\n  <tbody>\n"
        + "\n".join(lines)
        + f"\n{delivered}\n  </tbody></table></div>"
    )


def method_html(guide: dict) -> str:
    """What was counted, and why not with Zemax's own pupil sampling."""
    return f"""  <p>A fibre's light is even over its core and, within its NA, even in the direction sine. The
  {guide["rays"]} rays are drawn from that definition (a scrambled Sobol sequence, committed as
  <code>light_guide_rays.npz</code>), not from Zemax's pupil sampling, which spreads rays evenly
  in tan &theta;: that weighs the cone's edge by cos<sup>4</sup>&theta; (15 % at NA 0.39).</p>
  <p>Zemax traces every ray from the fibre face to the image surface (a direct batch ray trace) and
  counts those with no error, no vignetting and inside the detector's radius. RayCrafter's own
  optic traces the same rays, so the two can be compared ray by ray.</p>"""
