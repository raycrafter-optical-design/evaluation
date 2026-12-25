"""Which size Zemax fills for a floating stop whose clear aperture is not its semi-diameter
(raycrafter #557, #563, #564).

With "Float By Stop Size", Zemax's entrance pupil is set by the stop surface's semi-diameter (its
manual; the editor's DIAM column, here fixed). A surface can also have a circular clear aperture
(CLAP) of another radius. Optiland 0.7.1 aims its real rays at the clear aperture when the two
differ. Zemax's run of 2026-12-23 showed that it fills the semi-diameter of a floating stop on a
lens's front (evaluation #244); RayCrafter's ZMX import fills the semi-diameter since #557, and its
Save ZMX writes a stop the fields fill only in part as a semi-diameter under the rim's clear
aperture (#564). Each design says which one Zemax fills where it has not yet been seen:

- ``floating_stop_diam5_clap12p7``, ``floating_stop_diam12p7_clap5`` (#557, run 2026-12-23): the
  front of a Thorlabs LB1676-A as the stop, DIAM 5 under a CLAP of 12.7 mm and the reverse;
- ``floating_stop_back_face_diam5_clap12p7`` (#563): the same lens with its back face as the
  stop, DIAM 5 under a CLAP of 12.7 mm, a stop inside the system;
- ``partly_filled_stop_*`` (#564, ``designs/from_raycrafter/``): RayCrafter's Save ZMX of a stop
  the fields fill to 0.6 of its radius: an AC254-100-A's back face, an aperture in air in front
  of the lens and one behind it, and an off-axis parabola's stop disc. The disc has no clear
  aperture of its own (the mirror's rim trims the light): its second answer is the whole disc,
  as if the part the fields fill were lost.

Each file is floated by its stop size with real ray aiming (``zemax_analyses.md`` of each design
says how it was made). Real ray aiming puts the pupil's rim on the stop's filled radius, so
``make_zemax_reference.py``'s own output answers the question, with nothing set or read by hand:
the largest radius the rays reach on the stop surface (``surfaces.csv``, the design's stop
surface, ``max_radius_mm``, which counts the rays an aperture stops as well), the entrance pupil
diameter (``fields.csv``, Zemax's EPDI operand: the stop's paraxial image, so the filled diameter
times the design's paraxial pupil magnification, 1 where nothing is in front of the stop) and
how many rays are stopped by then (``vignetted``).

:func:`predictions` is what each answer gives; :func:`decide` says which one a Zemax run shows.
No Zemax is needed here; ``tests/test_unit/test_floating_stop_fill.py`` checks both.

Run on the Zemax output of every design::

    uv run python -m evaluation_tools.from_zemax.floating_stop_fill
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax.zemax_settings import hexapolar_pupil

FROM_ZEMAX = REPO_ROOT / "designs" / "from_zemax"
FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
# Each design: the stop's semi-diameter (DIAM) and clear aperture radius (CLAP, or for the
# parabola's disc the whole disc), in mm; the Zemax surface that is the stop; the paraxial pupil
# magnification (EPD over the filled diameter: Optiland's paraxial EPD of the file, which does not
# depend on the CLAP, over 2 x DIAM; the stop's image through what is in front of it); the folder
# of the designs and of the run; and the issue.
FRONT_STOP = {"stop_surface": 1, "pupil_magnification": 1.0, "kind": FROM_ZEMAX, "issue": 557}
DESIGNS = {
    "floating_stop_diam5_clap12p7": {"diam_mm": 5.0, "clap_mm": 12.7, **FRONT_STOP},
    "floating_stop_diam12p7_clap5": {"diam_mm": 12.7, "clap_mm": 5.0, **FRONT_STOP},
    "floating_stop_back_face_diam5_clap12p7": {
        "diam_mm": 5.0,
        "clap_mm": 12.7,
        "stop_surface": 2,
        "pupil_magnification": 1.0120821760487282,
        "kind": FROM_ZEMAX,
        "issue": 563,
    },
    "partly_filled_stop_lens_back_face": {
        "diam_mm": 0.6 * 12.7,
        "clap_mm": 12.7,
        "stop_surface": 4,
        "pupil_magnification": 1.0298926582066095,
        "kind": FROM_RAYCRAFTER,
        "issue": 564,
    },
    "partly_filled_stop_aperture_in_front": {
        "diam_mm": 0.6 * 5.0,
        "clap_mm": 5.0,
        "stop_surface": 2,
        "pupil_magnification": 1.0,
        "kind": FROM_RAYCRAFTER,
        "issue": 564,
    },
    "partly_filled_stop_aperture_behind": {
        "diam_mm": 0.6 * 5.0,
        "clap_mm": 5.0,
        "stop_surface": 5,
        "pupil_magnification": 1.1961395611651753,
        "kind": FROM_RAYCRAFTER,
        "issue": 564,
    },
    "partly_filled_stop_oap_disc": {
        "diam_mm": 0.6 * 14.816666666666666,
        "clap_mm": 14.816666666666666,
        "stop_surface": 1,
        "pupil_magnification": 1.0,
        "kind": FROM_RAYCRAFTER,
        "issue": 564,
    },
}
RAY_RINGS = 12  # as the designs' zemax_analyses.json: 469 rays a field
# The folder of a run with the design's own fields (made in Zemax) or as exported (in RayCrafter).
SYSTEM = {FROM_ZEMAX: "own_fields", FROM_RAYCRAFTER: "as_exported"}
# A radius or pupil diameter within this of a prediction is a match (mm). The two answers are
# at least 2 mm apart in radius and 4 mm in diameter; real aiming lands to well under a micrometre.
MATCH_TOLERANCE_MM = 0.01
# What each answer means, by issue.
HYPOTHESES = {
    557: {
        "DIAM": "Zemax fills the semi-diameter. Optiland and RayCrafter, which fill the clear "
        "aperture, differ from Zemax on such a file (an Upstream draft for Optiland, an import fix "
        "for RayCrafter)",
        "CLAP": "Zemax fills the clear aperture, as Optiland and RayCrafter do: nothing to fix, and "
        "RayCrafter's import may fill such a stop",
    },
    563: {
        "DIAM": "Zemax fills the semi-diameter of a floating stop inside the system too, as "
        "RayCrafter's import does since #557: raycrafter #563 is settled",
        "CLAP": "Zemax fills the clear aperture of a floating stop inside the system: RayCrafter's "
        "import, which fills the semi-diameter there, is wrong (a bug for raycrafter #563)",
    },
    564: {
        "DIAM": "Zemax fills the part of the stop Save ZMX writes as its semi-diameter: its pupil "
        "is the bench's (raycrafter #564 settled for this case)",
        "CLAP": "Zemax fills the stop's whole rim: Save ZMX's partly filled stop gives Zemax "
        "another pupil than the bench's here (a bug for raycrafter #564)",
    },
}


def output_folder(design: str) -> Path:
    """Where a design's Zemax run puts the files read here."""
    stop = DESIGNS[design]
    return stop["kind"] / design / "Zemax_reference_output" / SYSTEM[stop["kind"]]


def stopped_rays(filled_mm: float, clap_mm: float, rings: int = RAY_RINGS) -> int:
    """How many rays of a hexapolar pupil (``rings`` rings) a clear aperture of radius
    ``clap_mm`` stops, on a stop whose rim the aiming puts at ``filled_mm``."""
    px, py = hexapolar_pupil(rings)
    return sum(math.hypot(x, y) * filled_mm > clap_mm + MATCH_TOLERANCE_MM for x, y in zip(px, py))


def predictions(design: str) -> dict[str, dict[str, float]]:
    """For each answer (``DIAM``, ``CLAP``): the radius the rays reach on the stop
    (``stop_radius_mm``), the entrance pupil diameter (``epd_mm``: the filled diameter times the
    design's paraxial pupil magnification, 1 for a stop with nothing in front of it) and the rays
    of each field the stop's clear aperture stops (``stopped``)."""
    stop = DESIGNS[design]
    found = {}
    for name, filled_mm in (("DIAM", stop["diam_mm"]), ("CLAP", stop["clap_mm"])):
        found[name] = {
            "stop_radius_mm": filled_mm,
            "epd_mm": 2.0 * filled_mm * stop["pupil_magnification"],
            "stopped": stopped_rays(filled_mm, stop["clap_mm"]),
        }
    return found


def read_rows(path: Path) -> list[dict[str, str]]:
    """The rows of a CSV file of a Zemax run."""
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def measured(output: Path, stop_surface: int = 1) -> list[dict[str, float]]:
    """Each field's numbers from a run's ``own_fields/`` (or ``as_exported/``) folder: the radius
    the rays reach on the stop (Zemax surface ``stop_surface``), how many rays are stopped by then,
    and Zemax's entrance pupil diameter (EPDI)."""
    pupils = {
        row["field"]: float(row["entrance_pupil_diameter_mm"])
        for row in read_rows(output / "fields.csv")
    }
    found = []
    for row in read_rows(output / "surfaces.csv"):
        if int(float(row["surface"])) != stop_surface:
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
    lines = [
        f"{design} (raycrafter #{stop['issue']}): DIAM {stop['diam_mm']:g} mm, "
        f"CLAP {stop['clap_mm']:g} mm, stop on surface {stop['stop_surface']}"
    ]
    for name, expected in predictions(design).items():
        lines.append(
            f"  if Zemax fills {name}: rays reach {expected['stop_radius_mm']:.3f} mm on the "
            f"stop, EPD {expected['epd_mm']:.3f} mm, {expected['stopped']} of 469 stopped there"
        )
    found = measured(output, stop["stop_surface"])
    for field in found:
        lines.append(
            f"  Zemax, field {field['field']}: {field['stop_radius_mm']:.6f} mm, EPD "
            f"{field['epd_mm']:.6f} mm, {field['stopped']} stopped"
        )
    verdict = decide(design, found)
    meanings = HYPOTHESES[stop["issue"]]
    meaning = meanings.get(verdict, "neither answer: read the numbers above")
    lines.append(f"  VERDICT: {verdict}: {meaning}")
    if verdict in meanings:
        agrees = stopped_as_predicted(design, verdict, found)
        lines.append("  rays stopped as predicted: " + ("yes" if agrees else "NO, read them"))
    return "\n".join(lines)


def main() -> int:
    """Print the decision for each design that has a Zemax run."""
    missing = 0
    for design in DESIGNS:
        output = output_folder(design)
        if not (output / "surfaces.csv").exists():
            print(f"{design}: no Zemax run yet ({output} is missing).")
            missing += 1
            continue
        print(report(design, output))
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
