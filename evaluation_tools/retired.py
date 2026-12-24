"""Comparisons taken out because they mean nothing as set up: ``progress/retired.json``.

Rob (2026-12-23): "There is no point having absurd tests that mean nothing." A field the
evaluation added that is not realistic use (the off-axis parabolas at 1 degree, 16 waves RMS) is
replaced by a sensible one; and where a strongly aberrated field is kept on purpose (to test the
rays there), no diffraction number is scored at it. Each case is one entry of the list::

    {"design": "from_zemax/thorlabs_oap_MPD129-G01", "fields": ["1 deg"],
     "quantities": "all", "kind": "a", "reason": "...", "date": "2026-12-23"}

``quantities`` is ``"all"`` (the field is gone: every number of it) or ``"diffraction"`` (its
Strehl ratio, PSF and diffraction MTF only; a geometric MTF stays, as it means something at any
aberration). ``kind`` is the audit's (evaluation #225, WP3c): ``a``, a field we added that is not
realistic use; ``b``, a case kept on purpose to test something else.

Two more forms (WP3d):

* ``"zmx_sha256": "..."`` with ``"quantities": "all"`` and no fields: a whole export of a design
  made in RayCrafter, replaced by a realistic one (``plate_tilt_in_water`` at 20 degrees). A
  comparison of that export is not scored at any date (``export_retired``), as if Zemax had not
  been run on it.
* ``"rows": ["wavefront", ...]`` with ``"quantities": "rows"``: every row of either tool whose
  title has one of the words (case ignored), for a quantity the design cannot mean anything for
  (``twinkle_collection``, a collector, has no wavefront). Applied to the rows
  (``without_retired_rows``), as the numbers behind them have changed names over time.

And one for a black box in a system (WP3e):

* ``"inserted_surfaces_sha256": "..."`` with ``"quantities": "all"`` and no fields: a whole Zemax
  run of a design whose ``inserted_surfaces`` (the lenses put behind the box) were then changed
  (``LSM54-850-in-system`` with its AC508-075-B). The hash is of those settings as the run's
  ``run.json`` records them (``inserted_surfaces_sha256``). Every comparison of that run, of either
  tool, is not scored at any date (``run_retired``), as if Zemax had not been run.

And one for a black box run with a stand-in glass since replaced (evaluation #272):

* ``"replaced_glass_sha256": "..."`` with ``"quantities": "all"`` and no fields: a whole Zemax
  run made with the model glass that stood in for the file's SEAWATER (``replaced_glass`` in
  ``zemax_analyses.json``) before it was refitted (``Cousa``: the water of raycrafter #569).
  The hash is of the glass's surfaces, nd, vd and dPgF as the run's ``run.json`` records them
  (``replaced_glass_sha256``); the words ``to`` and ``reason`` are not in it. Like the lenses
  above, it retires that run at every date (``run_retired``).

And one for a whole tool on a kind of design (WP3f):

* ``"design": "blackbox"`` (a kind, not one design) with ``"quantities": "tool"`` and
  ``"tools": ["surrogate"]``: that tool's comparison is not scored on any design of the kind, at
  any date (``tool_retired``). Optiland cannot read a vendor's black box; the surrogate in
  Optiland tested our ray-transfer plugin inside Optiland, not Optiland.

The list is applied wherever a comparison is read to be scored (``load_results``): the pages, the
scoreboard, and every past result the progress charts score again (``progress.py``). So removing
a case makes no step in the charts ("removal of these does not represent progress", Rob), and an
old analysis file read again cannot bring it back.
"""

from __future__ import annotations

import copy
import hashlib
import html
import json
import re
from pathlib import Path

from evaluation_tools.designs import REPO_ROOT, load_json

RETIRED = Path("progress") / "retired.json"
ALL = "all"
DIFFRACTION = "diffraction"
ROWS = "rows"
INSERTED = "inserted_surfaces_sha256"
REPLACED_GLASS = "replaced_glass_sha256"
TOOL = "tool"
FIELD_KEYS = ("field", "field_deg", "field_mm")
# Per-field entries of a design made in RayCrafter that its rows always read: a retired one is
# kept as "not run", which those rows leave out (``raycrafter_image_rows``).
ALWAYS_READ = ("strehl", "mtf", "all_wavelengths_mtf")
# The figures of one field, numbered from 1 in field order (``compare_raycrafter``)
FIELD_FIGURE = re.compile(r"^(?P<stem>.*field_)(?P<number>\d+)$")
# A field's folder in a Zemax run: field_+0p006_deg, field_-2_mm
RUN_FIELD = re.compile(r"^field_([-+]?[0-9p]+)_(?:deg|mm)$")


def entries(root: Path = REPO_ROOT) -> list[dict]:
    """Every entry of ``progress/retired.json`` (empty if there is no list)."""
    path = root / RETIRED
    return load_json(path)["retired"] if path.exists() else []


def design_key(design_dir: Path) -> str:
    """``kind/name`` of a design folder, as the list names it (also for a copy of a past
    version under a temporary ``designs/`` folder, as ``progress.py`` scores it)."""
    return f"{design_dir.parent.name}/{design_dir.name}"


def for_design(design_dir: Path, root: Path = REPO_ROOT) -> list[dict]:
    """The entries of one design, and those of its whole kind (``"design": "blackbox"``)."""
    names = (design_key(design_dir), design_dir.parent.name)
    return [entry for entry in entries(root) if entry["design"] in names]


def tool_retired(design_dir: Path, tool: str, root: Path = REPO_ROOT) -> dict | None:
    """The entry that retires a whole tool's comparison of the design (``"quantities":
    "tool"``), or None."""
    return next(
        (
            entry
            for entry in for_design(design_dir, root)
            if entry["quantities"] == TOOL and tool in entry["tools"]
        ),
        None,
    )


def whole_fields(key: str, root: Path = REPO_ROOT) -> list[str]:
    """The fields of a design (``kind/name``) retired with every comparison of theirs."""
    return [
        name
        for entry in entries(root)
        if entry["design"] == key and entry["quantities"] == ALL
        for name in entry.get("fields", [])
    ]


def export_retired(results: dict, design_dir: Path, root: Path = REPO_ROOT) -> dict | None:
    """The entry that retires the export a comparison is of (its ``zmx_sha256``), or None."""
    sha256 = results.get("zmx_sha256")
    return next(
        (
            entry
            for entry in for_design(design_dir, root)
            if sha256 and entry.get("zmx_sha256") == sha256
        ),
        None,
    )


def inserted_surfaces_sha256(settings: dict) -> str | None:
    """SHA-256 of a run's ``inserted_surfaces`` (keys sorted, as JSON), or None if it has none."""
    plan = settings.get("inserted_surfaces")
    if plan is None:
        return None
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()


def replaced_glass_sha256(settings: dict) -> str | None:
    """SHA-256 of a run's stand-in glass (its surfaces and nd, vd and dPgF, as JSON), or None if
    it has none. The words ``from``, ``to`` and ``reason`` are left out: they say nothing of the
    glass Zemax traced."""
    plan = settings.get("replaced_glass")
    if plan is None:
        return None
    numbers = {key: plan[key] for key in ("surfaces", "nd", "vd", "dpgf")}
    return hashlib.sha256(json.dumps(numbers, sort_keys=True).encode()).hexdigest()


def run_retired(design_dir: Path, root: Path = REPO_ROOT) -> dict | None:
    """The entry that retires the design's Zemax run (``Zemax_reference_output/run.json``, by the
    ``inserted_surfaces`` or the ``replaced_glass`` it was made with), or None: the run is
    current, or there is none."""
    run_path = design_dir / "Zemax_reference_output" / "run.json"
    if not run_path.exists():
        return None
    settings = load_json(run_path).get("settings") or {}
    hashes = {
        INSERTED: inserted_surfaces_sha256(settings),
        REPLACED_GLASS: replaced_glass_sha256(settings),
    }
    return next(
        (
            entry
            for entry in for_design(design_dir, root)
            if any(sha and entry.get(key) == sha for key, sha in hashes.items())
        ),
        None,
    )


def retired_row_words(design_dir: Path, root: Path = REPO_ROOT) -> tuple[str, ...]:
    """The words of the design's retired rows, in lower case (empty if none are retired)."""
    return tuple(
        word.lower()
        for entry in for_design(design_dir, root)
        if entry["quantities"] == ROWS
        for word in entry["rows"]
    )


def without_retired_rows(rows: list[dict], words: tuple[str, ...]) -> list[dict]:
    """The verdict rows whose title has none of the retired ``words`` (``retired_row_words``)."""
    if not words:
        return rows
    return [row for row in rows if not any(word in row["label"].lower() for word in words)]


def field_number(text: str) -> float:
    """The number of a field's name: ``"1 deg"``, ``"1°"``, ``"0.5 mm"``."""
    return float(re.match(r"\s*([-+]?[0-9.]+(?:[eE][-+]?\d+)?)", text).group(1))


def same_field(value: float, names: list[str]) -> bool:
    """Whether a field's value is one of the named fields (within 1e-9)."""
    return any(abs(value - field_number(name)) < 1e-9 for name in names)


def field_value(entry: dict) -> float | None:
    """The field of a per-field entry, in its own unit; None if it names none."""
    for key in FIELD_KEYS:
        if isinstance(entry.get(key), (int, float)):
            return float(entry[key])
    if isinstance(entry.get("field"), str):
        try:
            return field_number(entry["field"])
        except AttributeError:
            return None
    return None


def is_diffraction(key: str) -> bool:
    """Whether a per-field number is a diffraction one: a Strehl ratio, a PSF or a diffraction
    MTF (Zemax's FFT or Huygens, or RayCrafter's), not a geometric MTF."""
    name = key.lower()
    return "geometric" not in name and any(word in name for word in ("strehl", "mtf", "psf"))


def without_retired(results: dict, design_dir: Path, root: Path = REPO_ROOT) -> dict:
    """A comparison (a ``zemax_comparison.json``'s content) without its retired cases.

    Every list of per-field entries (``fields``, ``psf_sections``), at the top or in a system
    (``own_fields``...), loses a retired field (``quantities`` ``"all"``) or that field's
    diffraction numbers (``"diffraction"``). Lists that follow the fields' order
    (``field_angle_deg``) and the figures of one field (``mtf_field_N``) follow. Numbers worked
    out over every field together (a worst difference over the fields) cannot be split, and stay.
    The input is not changed.
    """
    retired = [entry for entry in for_design(design_dir, root) if "fields" in entry]
    if not retired:
        return results
    results = copy.deepcopy(results)
    whole = [name for entry in retired if entry["quantities"] == ALL for name in entry["fields"]]
    diffraction = {
        name: entry["reason"]
        for entry in retired
        if entry["quantities"] == DIFFRACTION
        for name in entry["fields"]
    }
    kept_numbers = _drop_fields(results, whole)
    for system in [results, *(v for v in results.values() if isinstance(v, dict))]:
        for entry in system.get("fields", []) if isinstance(system.get("fields"), list) else []:
            value = field_value(entry)
            if value is None or not same_field(value, list(diffraction)):
                continue
            reason = next(r for n, r in diffraction.items() if same_field(value, [n]))
            for key in [k for k in entry if is_diffraction(k)]:
                if key in ALWAYS_READ and design_dir.parent.name == "from_raycrafter":
                    entry[key] = {"not_run": f"Not compared (retired): {reason}"}
                else:
                    del entry[key]
        if isinstance(system.get("psf_sections"), list):
            system["psf_sections"] = [
                section
                for section in system["psf_sections"]
                if field_value(section) is None
                or not same_field(field_value(section), list(diffraction))
            ]
    if kept_numbers is not None and isinstance(results.get("figs"), dict):
        results["figs"] = _renumbered_figures(results["figs"], kept_numbers)
    return results


def _drop_fields(results: dict, names: list[str]) -> list[int] | None:
    """Remove the named fields from every per-field list; the 1-based numbers of the fields kept
    in the first list of fields that lost any (for its figures), else None."""
    if not names:
        return None
    kept_numbers = None
    for system in [results, *(v for v in results.values() if isinstance(v, dict))]:
        fields = system.get("fields")
        if isinstance(fields, list):
            keep = [
                i
                for i, entry in enumerate(fields)
                if field_value(entry) is None or not same_field(field_value(entry), names)
            ]
            if len(keep) < len(fields):
                system["fields"] = [fields[i] for i in keep]
                angles = system.get("field_angle_deg")
                if isinstance(angles, dict):
                    system["field_angle_deg"] = {
                        tool: [values[i] for i in keep] if len(values) == len(fields) else values
                        for tool, values in angles.items()
                    }
                if kept_numbers is None:
                    kept_numbers = [i + 1 for i in keep]
        if isinstance(system.get("psf_sections"), list):
            system["psf_sections"] = [
                section
                for section in system["psf_sections"]
                if field_value(section) is None or not same_field(field_value(section), names)
            ]
    return kept_numbers


def _renumbered_figures(figures: dict, kept_numbers: list[int]) -> dict:
    """The figures with those of a removed field gone and the others numbered in order."""
    renumbered = {}
    for name, path in figures.items():
        found = FIELD_FIGURE.match(name)
        if not found:
            renumbered[name] = path
            continue
        number = int(found.group("number"))
        if number in kept_numbers:
            renumbered[f"{found.group('stem')}{kept_numbers.index(number) + 1}"] = path
    return renumbered


def _what(entry: dict) -> str:
    """What an entry takes out, in a few words."""
    if entry["quantities"] == ROWS:
        return "Rows about " + ", ".join(entry["rows"]) + ", both tools"
    if "zmx_sha256" in entry:
        return f"The export {entry['zmx_sha256'][:8]}, every comparison"
    if INSERTED in entry:
        return f"The Zemax run with the lenses {entry[INSERTED][:8]}, every comparison"
    if REPLACED_GLASS in entry:
        return f"The Zemax run with the water glass {entry[REPLACED_GLASS][:8]}, every comparison"
    scope = "every comparison" if entry["quantities"] == ALL else "no Strehl ratio, PSF or MTF"
    return f"{', '.join(entry['fields'])}: {scope}"


def load_results(path: Path, design_dir: Path) -> dict:
    """A design's ``zemax_comparison.json``, without its retired cases (``without_retired``)."""
    return without_retired(json.loads(path.read_text(encoding="utf-8")), design_dir)


def fields_run(design_dir: Path) -> list[float] | None:
    """The fields of the design's current Zemax run, from its folders ``field_+0p006_deg``
    (in their own unit); None if it has no run or no such folder."""
    reference = design_dir / "Zemax_reference_output"
    values = [
        float(found.group(1).replace("p", "."))
        for folder in reference.glob("*/field_*")
        if folder.is_dir() and (found := RUN_FIELD.match(folder.name))
    ]
    return sorted(values) or None


def still_in_the_run(entry: dict, design_dir: Path) -> bool:
    """Whether a retired field is still one of the current Zemax run's. A field retired with
    every comparison (``"all"``) that a later run no longer has is history only: the progress
    charts still leave it out, but today's page has nothing of it to explain."""
    if INSERTED in entry or REPLACED_GLASS in entry:
        return run_retired(design_dir) is not None
    if entry["quantities"] != ALL or "fields" not in entry:
        return True
    run = fields_run(design_dir)
    return run is None or any(same_field(value, entry["fields"]) for value in run)


def note_html(design_dir: Path) -> str:
    """A short paragraph for the design's page: what was taken out of its scores, and why; ""
    if nothing was, or if only fields the current Zemax run no longer has were."""
    # A retired tool is said in its own section of the page (``zemax_run_page.build``)
    found = [
        entry
        for entry in for_design(design_dir)
        if entry["quantities"] != TOOL and still_in_the_run(entry, design_dir)
    ]
    if not found:
        return ""
    items = "".join(
        f"<li>{html.escape(_what(entry))}. {html.escape(entry['reason'])}</li>" for entry in found
    )
    return (
        '<div class="retired"><p class="src"><b>Not scored here, at any date</b> '
        "(<code>progress/retired.json</code>):</p>"
        f'<ul class="src">{items}</ul></div>'
    )
