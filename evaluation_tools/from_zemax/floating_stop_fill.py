"""Which size Zemax fills for a floating stop whose clear aperture is not its semi-diameter
(raycrafter #557).

With "Float By Stop Size", Zemax's entrance pupil is set by the stop surface's semi-diameter (its
manual; the editor's DIAM column, here fixed). A surface can also have a circular clear aperture
(CLAP) of another radius. Optiland 0.7.1 aims its real rays at the clear aperture when the two
differ, and RayCrafter's ZMX import, which leaves such a stop unfilled since #550, then traces the
file as Optiland does. Which one Zemax fills decides whether both are right.

Two files, each the front of a Thorlabs LB1676-A as the stop (a curved surface), with object points
0 and 5 mm high 150 mm in front of it, "Float By Stop Size" and real ray aiming, as RayCrafter's
Save ZMX writes a filled front stop (``zemax_analyses.md`` says how they were made):

- ``floating_stop_diam5_clap12p7``: DIAM 5 under a CLAP of 12.7 mm;
- ``floating_stop_diam12p7_clap5``: DIAM 12.7 over a CLAP of 5 mm.

Real ray aiming puts the pupil's rim on the stop's filled radius, so ``make_zemax_reference.py``'s
own output answers the question, with nothing set or read by hand: the largest radius the rays
reach on the stop surface (``own_fields/surfaces.csv``, surface 1, ``max_radius_mm``, which counts
the rays an aperture stops as well), the entrance pupil diameter (``own_fields/fields.csv``,
Zemax's EPDI operand) and how many rays are stopped there (``vignetted``): none unless the clear
aperture is the smaller.

:func:`predictions` is what each answer gives; :func:`decide` says which one a Zemax run shows.
No Zemax is needed here; ``tests/test_unit/test_floating_stop_fill.py`` checks both.

Run on the Zemax output of both designs::

    uv run python -m evaluation_tools.from_zemax.floating_stop_fill
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax.zemax_settings import hexapolar_pupil

FROM_ZEMAX = REPO_ROOT / "designs" / "from_zemax"
# Each design: the stop's semi-diameter (DIAM) and clear aperture radius (CLAP), in mm.
DESIGNS = {
    "floating_stop_diam5_clap12p7": {"diam_mm": 5.0, "clap_mm": 12.7},
    "floating_stop_diam12p7_clap5": {"diam_mm": 12.7, "clap_mm": 5.0},
}
STOP_SURFACE = 1
RAY_RINGS = 12  # as the designs' zemax_analyses.json: 469 rays a field
OUTPUT = Path("Zemax_reference_output") / "own_fields"
# A radius or pupil diameter within this of a prediction is a match (mm). The two answers are
# 7.7 mm apart in radius and 15.4 mm in diameter; real aiming lands to well under a micrometre.
MATCH_TOLERANCE_MM = 0.01
HYPOTHESES = {
    "DIAM": "Zemax fills the semi-diameter. Optiland and RayCrafter, which fill the clear "
    "aperture, differ from Zemax on such a file (an Upstream draft for Optiland, an import fix "
    "for RayCrafter)",
    "CLAP": "Zemax fills the clear aperture, as Optiland and RayCrafter do: nothing to fix, and "
    "RayCrafter's import may fill such a stop",
}


def stopped_rays(filled_mm: float, clap_mm: float, rings: int = RAY_RINGS) -> int:
    """How many rays of a hexapolar pupil (``rings`` rings) a clear aperture of radius
    ``clap_mm`` stops, on a stop whose rim the aiming puts at ``filled_mm``."""
    px, py = hexapolar_pupil(rings)
    return sum(math.hypot(x, y) * filled_mm > clap_mm + MATCH_TOLERANCE_MM for x, y in zip(px, py))


def predictions(design: str) -> dict[str, dict[str, float]]:
    """For each answer (``DIAM``, ``CLAP``): the radius the rays reach on the stop
    (``stop_radius_mm``), the entrance pupil diameter (``epd_mm``: the stop is in front of the
    lens, so it is its own entrance pupil) and the rays of each field stopped there
    (``stopped``)."""
    stop = DESIGNS[design]
    found = {}
    for name, filled_mm in (("DIAM", stop["diam_mm"]), ("CLAP", stop["clap_mm"])):
        found[name] = {
            "stop_radius_mm": filled_mm,
            "epd_mm": 2.0 * filled_mm,
            "stopped": stopped_rays(filled_mm, stop["clap_mm"]),
        }
    return found


def read_rows(path: Path) -> list[dict[str, str]]:
    """The rows of a CSV file of a Zemax run."""
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def measured(output: Path) -> list[dict[str, float]]:
    """Each field's numbers from a run's ``own_fields/`` folder: the radius the rays reach on the
    stop, how many rays are stopped there, and Zemax's entrance pupil diameter (EPDI)."""
    pupils = {
        row["field"]: float(row["entrance_pupil_diameter_mm"])
        for row in read_rows(output / "fields.csv")
    }
    found = []
    for row in read_rows(output / "surfaces.csv"):
        if int(float(row["surface"])) != STOP_SURFACE:
            continue
        found.append(
            {
                "field": int(row["field"]),
                "stop_radius_mm": float(row["max_radius_mm"]),
                "stopped": int(float(row["vignetted"])),
                "epd_mm": pupils[row["field"]],
            }
        )
    return found


def decide(design: str, found: list[dict[str, float]]) -> str:
    """``DIAM`` or ``CLAP`` if, at every field, the stop radius and the pupil diameter are within
    ``MATCH_TOLERANCE_MM`` of that answer's; else ``none``.

    The count of rays stopped is not part of the decision: where the filled radius is the clear
    aperture's, the outer ring (72 rays) lies on its rim, and rounding may stop it (Optiland
    stops it). It is checked apart, by :func:`stopped_as_predicted`.
    """
    for name, expected in predictions(design).items():
        if found and all(
            abs(field["stop_radius_mm"] - expected["stop_radius_mm"]) <= MATCH_TOLERANCE_MM
            and abs(field["epd_mm"] - expected["epd_mm"]) <= MATCH_TOLERANCE_MM
            for field in found
        ):
            return name
    return "none"


def stopped_as_predicted(design: str, verdict: str, found: list[dict[str, float]]) -> bool:
    """Whether every field has as many rays stopped on the stop as the verdict predicts, or (on
    the rim, see :func:`decide`) one ring more: the outer ring's ``6 * RAY_RINGS`` rays."""
    expected = predictions(design)[verdict]["stopped"]
    return all(field["stopped"] in (expected, expected + 6 * RAY_RINGS) for field in found)


def report(design: str, output: Path) -> str:
    """The predictions, what Zemax gave and the verdict for one design, as text."""
    stop = DESIGNS[design]
    lines = [f"{design}: DIAM {stop['diam_mm']:g} mm, CLAP {stop['clap_mm']:g} mm"]
    for name, expected in predictions(design).items():
        lines.append(
            f"  if Zemax fills {name}: rays reach {expected['stop_radius_mm']:.3f} mm on the "
            f"stop, EPD {expected['epd_mm']:.3f} mm, {expected['stopped']} of 469 stopped there"
        )
    found = measured(output)
    for field in found:
        lines.append(
            f"  Zemax, field {field['field']}: {field['stop_radius_mm']:.6f} mm, EPD "
            f"{field['epd_mm']:.6f} mm, {field['stopped']} stopped"
        )
    verdict = decide(design, found)
    meaning = HYPOTHESES.get(verdict, "neither answer: read the numbers above")
    lines.append(f"  VERDICT: {verdict}: {meaning}")
    if verdict in HYPOTHESES:
        agrees = stopped_as_predicted(design, verdict, found)
        lines.append("  rays stopped as predicted: " + ("yes" if agrees else "NO, read them"))
    return "\n".join(lines)


def main() -> int:
    """Print the decision for each design that has a Zemax run."""
    missing = 0
    for design in DESIGNS:
        output = FROM_ZEMAX / design / OUTPUT
        if not (output / "surfaces.csv").exists():
            print(f"{design}: no Zemax run yet ({output} is missing).")
            missing += 1
            continue
        print(report(design, output))
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
