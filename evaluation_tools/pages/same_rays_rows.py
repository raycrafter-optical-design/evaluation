"""RayCrafter's rows on the very same rays as Zemax, for a lens with its stop inside (the Avocado).

Zemax and RayCrafter fill such a lens with light differently, so their own numbers differ though the
lens model is the same (``blackbox/same_rays.py`` says how, and traces RayCrafter's light along
Zemax's rays). The rows here score that trace. A row of each program's own numbers is then set aside
as a different definition, but only where these checks show that the filling is the whole difference:

* its like-for-like row is a match;
* every like-for-like row of the rays themselves is a match: position, slope and optical path;
* RayCrafter's own spots are those of the filling the page says it has: what is left is scored in a
  row of its own (``OWN``), which may not fail;
* for the light at the edge, no ray inside the stop's edge gets through in one program only.

A row that fails any of them stays scored, and says so.
"""

from __future__ import annotations

import html
import math

from evaluation_tools.blackbox.same_rays import SAME_RAYS
from evaluation_tools.differences import worst_relative_percent
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.definitions import set_aside
from evaluation_tools.pages.rows import (
    DETAIL_MARK,
    largest_of,
    number,
    row,
    spot_row,
    through_focus_row,
    with_detail,
)

SUFFIX = ", same rays in both"
POSITION = "Rays at the image, ray by ray: position"
SLOPE = "Rays at the image, ray by ray: slope"
PATH = "Optical path of each ray"
FAN = "Ray fan (tangential), every field"
FAN_EDGE = "Ray fan: pupil points with a ray in one program only, every field"
SPOT = "RMS spot against field"
FOCUS = "RMS spot against focus, every field"
DISTORTION = "Distortion, f-tan and f-theta"
GRID = "Grid distortion, largest"
RAYS_THEMSELVES = (POSITION, SLOPE, PATH)
# The rows of the page's short table, and what it calls them
SUMMARY = (
    (SPOT, "Spot size (RMS) against angle"),
    (FOCUS, "Spot size against focus"),
    (FAN, "Ray fan"),
    (SLOPE, "Direction of each ray at the image"),
    (DISTORTION, "Distortion"),
)
OWN = "RMS spot against field, RayCrafter's own against its beam traced finely"

FILLING = (
    "Not an error of the lens model: the two programs send in different rays. Zemax spaces them evenly "
    "across the stop inside the lens, RayCrafter across a round beam where it enters. On the same "
    "rays the difference is {}"
)
PIVOT = (
    "Not an error of the lens model: RayCrafter turns every beam of this curve about one fixed point, "
    "while Zemax re-centres each on the stop, so that its point shifts a little with angle. On "
    "Zemax's own centre rays the difference is {}"
)
NOT_ALL = "Only part of this is how each program fills the lens: {}. "


def same_rays_rows(found: dict) -> dict[str, dict]:
    """The like-for-like rows, by the label of the row each one scores again."""
    fields = found["fields"]
    primary = [entry for entry in fields if "through_focus" in entry]
    wavelengths = sorted({entry["wavelength_um"] for entry in fields})
    rays = sum(entry["rays"] for entry in fields)
    spots = [entry["rms_spot_mm"] for entry in fields if "rms_spot_mm" in entry]
    edges = [entry["edge"] for entry in fields]
    on_edge = sum(edge["rays"] for edge in edges)
    # As a percentage, whatever the row's floor of 1 nm makes of it
    spot_percent = worst_relative_percent(
        [spot["raycrafter"] for spot in spots], [spot["zemax"] for spot in spots]
    )
    distortion = row(
        DISTORTION + SUFFIX,
        largest_of(primary, "distortion_points"),
        tolerances.DISTORTION,
        "From where the centre ray of each field lands",
    )
    return {
        POSITION: row(
            POSITION + SUFFIX,
            largest_of(fields, "position_worst_mm"),
            tolerances.RAY_POSITION,
            f"{rays} rays: {len(primary)} fields at {len(wavelengths)} wavelengths. Each enters "
            "where its direction at the image is Zemax's, so where it lands is an independent test",
        ),
        SLOPE: row(
            SLOPE + SUFFIX,
            largest_of(primary, "slope_worst"),
            tolerances.RAY_SLOPE,
            "The rays that enter furthest up, down and across, sent in where Zemax says they enter",
        ),
        PATH: row(
            PATH + SUFFIX,
            largest_of(fields, "path_worst_waves"),
            tolerances.OPD_PER_RAY,
            "The same rays, from the centre ray's path",
        ),
        FAN: row(FAN + SUFFIX, largest_of(primary, "ray_fan_worst_mm"), tolerances.RAY_POSITION),
        FAN_EDGE: row(
            "Edge of the light: share of the beam between the two programs' edges" + SUFFIX,
            largest_of(edges, "light_percent"),
            tolerances.BLOCKED_RAYS,
            f"RayCrafter's edge is within {number(1000 * largest_of(edges, 'worst_mm'))} µm of "
            f"Zemax's in a 20 mm beam. Of {on_edge} rays sent along the very edge, RayCrafter stops "
            f"{sum(edge['stopped'] for edge in edges)}",
        ),
        SPOT: spot_row(
            SPOT + SUFFIX,
            [spot["raycrafter"] for spot in spots],
            [spot["zemax"] for spot in spots],
            f"RayCrafter's spot with the stop filled as Zemax fills it, against the {len(spots)} spots "
            "Zemax reports at these fields and wavelengths",
        )
        | {"difference": f"{number(spot_percent)} %"},
        OWN: row(
            OWN,
            found["own_filling"]["worst_percent"],
            tolerances.RMS_SPOT,
            f"{found['own_filling']['spots']} spots, RayCrafter against itself: a round beam turning "
            "about one point, as the page says it has. What is left is its spot's 127 rays, few "
            "where the lens's edge cuts the beam",
        ),
        FOCUS: through_focus_row(FOCUS + SUFFIX, [entry["through_focus"] for entry in primary]),
        DISTORTION: distortion,
    }


def summary_html(rows: list[dict]) -> str:
    """The body of the page's short table: each row set aside because the programs fill the lens
    differently, its difference with each program's own rays and with the same rays."""
    by_label = {entry["label"]: entry for entry in rows}
    lines = []
    for label, name in SUMMARY:
        own, same = by_label.get(label), by_label.get(label + SUFFIX)
        if own is None or same is None:
            continue
        lines.append(
            f"<tr><td>{html.escape(name)}</td><td>{html.escape(own['difference'])}</td>"
            f"<td>{html.escape(same['difference'])}</td></tr>"
        )
    return "\n".join(lines)


def why_not_explained(label: str, partners: dict[str, dict], found: dict) -> str:
    """Why the row ``label`` may not be set aside; "" if the filling is its whole difference."""
    partner = partners[DISTORTION if label == GRID else label]
    if label == FAN_EDGE:
        differ = sum(entry.get("fan_points_differ", 0) for entry in found["fields"])
        if differ:
            return f"on the same rays {differ} still get through in one program only"
        if partner["result"] not in ("match", "partial"):
            return f"on the same rays the edges are still {partner['difference']} apart"
    elif partner["result"] != "match":
        return f"on the same rays it is still {partner['difference']}"
    for name in RAYS_THEMSELVES:
        if partners[name]["result"] != "match":
            return f"{name[0].lower()}{name[1:]} is not a match on the same rays"
    own = partners[OWN]
    if own["result"] not in ("match", "partial"):
        return f"RayCrafter's own spots are {own['difference']} from those of the filling described"
    return ""


def with_same_rays(rows: list[dict], sweep: dict) -> list[dict]:
    """The rows, each like-for-like row after the one it scores again, and the rows that it explains
    set aside. Rows of any other design are returned as they are."""
    found = sweep.get(SAME_RAYS)
    if not found:
        return rows
    partners = same_rays_rows(found)
    result = []
    for entry in rows:
        label = entry["label"]
        if (
            label in {*partners, GRID}
            and entry["result"] in ("partial", "fail")
            and math.isfinite(entry.get("delta", math.nan))
        ):
            why = why_not_explained(label, partners, found)
            if why:
                entry = entry | {"note": NOT_ALL.format(why) + entry["note"]}
            else:
                partner = partners[DISTORTION if label == GRID else label]
                text = PIVOT if label in (DISTORTION, GRID) else FILLING
                detail = entry["note"].replace(DETAIL_MARK, ". ")
                note = with_detail(text.format(partner["difference"]), detail)
                entry = set_aside(entry) | {"note": note}
        result.append(entry)
        if label in partners:
            result.append(partners[label])
        if label == SPOT:
            result.append(partners[OWN])
        if label == SLOPE:
            result.append(partners[PATH])
    return result
