"""Zemax's own sensitivity table for a few tolerance operands, for ``make_zemax_reference.py``
(raycrafter #257, stage B): what Zemax's tolerancer says one error costs, beside RayCrafter's.

Asked for by a design's ``zemax_analyses.json`` (added to a run that exists with ``--only
zemax_tolerancer``)::

    "zemax_tolerancer": {"file": "zemax_tolerancer/on_axis.zmx", "compensator_surface": 4,
                         "compensator_reach_mm": 5.0, "sampling": 10,
                         "operands": [{"type": "TEDY", "surfaces": [2, 4], "size": 4.0}, ...],
                         "saved": [{"type": "TETX", ...}], "reason": "..."}

The question is kept to one whose answer needs no knowledge of how Zemax averages: one field, on
the axis; the criterion RMS Wavefront; one compensator, the thickness in front of the image; each
error at - and + its size; no Monte Carlo. Steps:

1. The file is copied to a temporary folder and opened there, as Zemax writes its results beside
   the lens. All fields but the first are deleted, and Quick Focus puts the image at the best RMS
   wavefront of that one, so that the nominal criterion is of a focused lens whether or not Zemax
   moves its compensators for it. The status must be Okay.
2. The tolerance editor is filled: ``COMP``, then the operands. Every cell is read back
   (``tolerance_editor.csv``, with Zemax's own name of each cell, so that a cell that means
   something else than was thought shows).
3. The Tolerancing tool runs in Sensitivity mode. Every setting is read back
   (``settings.json``). Its text report is kept (``report.txt``).
4. The Tolerance Data Viewer opens the ``.ZTD`` file and the numbers are read:
   ``nominal.json`` and ``sensitivity.csv``.
5. As a step of its own, the ``saved`` operands are run again, each followed by ``SAVE``, and
   the lens files Zemax writes of its own perturbed systems are kept in ``saved/``: they show how
   Zemax tilts an element, and about which point.

NOT YET RUN IN ZEMAX: written without OpticStudio from ZOSPy 2.2.0's stubs of the API
(``ITolerancing``, ``IToleranceDataViewer``, ``IToleranceDataEditor``) and Ansys's example 14.
That files are named without a folder, and results counted from 0, is as Ansys's forum shows it
(community.zemax.com, "How to save all tolerancing data"). Every name is looked up before it is
used, and a missing one stops the step with those there are. What each step wrote before a failure
is kept, and the failure itself in ``<step>_failed.json`` (logs are not in git): with those,
``tolerance_editor.csv``, ``settings.json`` and ``report.txt`` a failure can be understood without
another run. The PC's folders are taken out of every text, as they name its user.
"""

from __future__ import annotations

import logging
import math
import shutil
import tempfile
import time
from collections.abc import Callable
from pathlib import Path, PureWindowsPath
from typing import Any

from evaluation_tools.from_zemax.zemax_perturbed import wavefront_criterion
from evaluation_tools.from_zemax.zemax_settings import without_folder
from evaluation_tools.from_zemax.zemax_variants import require_okay
from evaluation_tools.from_zemax.zemax_windows import plain

LOG = logging.getLogger("make_zemax_reference")
FOLDER = "zemax_tolerancer"
PLAN_KEYS = ("file", "compensator_surface", "compensator_reach_mm", "sampling", "operands")
# How many surfaces each operand names: an element's two, a surface's one, and a thickness and
# the one that would take up the change (here the compensator's own, so that it does not matter).
SURFACES_NAMED = {"TEDX": 2, "TEDY": 2, "TETX": 2, "TETY": 2, "TSTX": 1, "TSTY": 1, "TTHI": 2}
DATA_FILE, REPORT_FILE = "tolerancing.ZTD", "tolerancing.TXT"
SAVED_FILES = "TSAV*"  # what Zemax calls the files that SAVE writes
WAIT_FOR_FILE_S = 5.0


def tolerancer_plan(settings: dict[str, Any]) -> dict[str, Any]:
    """The design's ``zemax_tolerancer`` settings, checked (no Zemax needed).

    Raises
    ------
    SystemExit
        If a key is missing, or an operand is not one of ``SURFACES_NAMED`` with its number of
        surfaces and a size above 0.
    """
    plan = settings[FOLDER]
    missing = [key for key in PLAN_KEYS if key not in plan]
    if missing:
        raise SystemExit(f"{FOLDER}: no {', '.join(missing)}")
    if not plan["operands"]:
        raise SystemExit(f"{FOLDER}: no operands")
    for operand in [*plan["operands"], *plan.get("saved", [])]:
        count = SURFACES_NAMED.get(operand["type"])
        if count is None or len(operand["surfaces"]) != count or not operand["size"] > 0.0:
            raise SystemExit(f"{FOLDER}: {operand} is not an operand this step can write")
    return plan


def plan_text(settings: dict[str, Any]) -> str:
    """What the step does, for ``--list``."""
    plan = tolerancer_plan(settings)
    listed = ", ".join(f"{each['type']} ±{each['size']:g}" for each in plan["operands"])
    return (
        f"    Zemax's Tolerancing tool on {plan['file']}: Sensitivity, RMS wavefront of the first "
        f"field, the image distance the one compensator, {listed}: {FOLDER}/ (or alone, on a "
        f"design already run: --only {FOLDER}). Not yet run in Zemax"
    )


def member(kind: Any, name: str) -> Any:
    """A member of one of ZOSAPI's enumerations; ValueError with those there are if it is not
    there."""
    if not hasattr(kind, name):
        names = [each for each in dir(kind) if not each.startswith("_")]
        raise ValueError(f"{getattr(kind, '__name__', kind)} has no {name}: it has {names}")
    return getattr(kind, name)


# Settings that Zemax may keep its own way without changing what is asked: a file's name with its
# folder, the pupil's sampling held to what it allows, no Monte Carlo runs held to a few. They are
# recorded as read back, with a warning if they differ.
MAY_DIFFER = ("OutputFile", "TolDataFile", "CriterionSampling", "NumberOfRuns", "NumberToSave")


def set_and_read(run: Any, tool: Any, name: str, value: Any) -> str:
    """Set one setting of a tool and return it as read back; an error if it did not take, but a
    warning for those of ``MAY_DIFFER``."""
    if not hasattr(tool, name):
        raise AttributeError(f"the tool has no {name}")
    setattr(tool, name, value)
    found = getattr(tool, name)
    if str(found) != str(value):
        message = f"{name} was set to {value} and reads back as {found}"
        if name not in MAY_DIFFER:
            raise RuntimeError(message)
        run.warn(f"{FOLDER}: {message}")
    return str(found)


def _read(getter: Callable[[], Any]) -> Any:
    """A cell of the editor, or why it cannot be read: a row may have cells it does not use."""
    try:
        return plain(getter())
    except Exception as error:  # noqa: BLE001  (those that were set are checked by the caller)
        return f"unreadable: {error}"


def _is(found: Any, wanted: float) -> bool:
    """Whether a number read back is the one that was set, but for rounding."""
    return isinstance(found, (int, float)) and math.isclose(found, wanted, rel_tol=1e-9)


def fill_editor(run: Any, operands: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Replace the tolerance editor's rows by ``operands`` (each ``type``, ``numbers``, and
    ``min`` and ``max`` or neither) and return the rows as read back.

    Raises
    ------
    RuntimeError
        If a row does not read back as it was set.
    """
    editor = run.oss.TDE
    types = run.zos.ZOSAPI.Editors.TDE.ToleranceOperandType
    while editor.NumberOfOperands > 1:  # one row always stays
        before = editor.NumberOfOperands
        editor.RemoveOperandAt(before)
        if editor.NumberOfOperands >= before:
            raise RuntimeError(f"a row of the tolerance editor could not be removed ({before})")
    rows = []
    for number, operand in enumerate(operands, start=1):
        there = number <= editor.NumberOfOperands  # the row that stayed
        row = editor.GetOperandAt(number) if there else editor.AddOperand()
        if not row.ChangeType(member(types, operand["type"])):
            raise RuntimeError(f"row {number} was not made {operand['type']}")
        for parameter, value in enumerate(operand["numbers"], start=1):
            setattr(row, f"Param{parameter}", int(value))
        if "min" in operand:
            row.Min, row.Max = float(operand["min"]), float(operand["max"])
        row = editor.GetOperandAt(number)
        found = {
            "row": number,
            "type": str(row.Type),
            **{f"param{n}": _read(lambda n=n: getattr(row, f"Param{n}")) for n in (1, 2, 3)},
            "min": _read(lambda: float(row.Min)),
            "max": _read(lambda: float(row.Max)),
            **{
                f"param{n}_is": _read(lambda n=n: str(getattr(row, f"Param{n}Cell").Header))
                for n in (1, 2, 3)
            },
        }
        rows.append(found)
        wrong = found["type"] != operand["type"] or any(
            found[f"param{n}"] != int(value) for n, value in enumerate(operand["numbers"], start=1)
        )
        if "min" in operand:
            wrong = wrong or not all(_is(found[end], operand[end]) for end in ("min", "max"))
        if wrong:
            raise RuntimeError(f"row {number} was set to {operand} and reads back as {found}")
    if editor.NumberOfOperands != len(operands):
        raise RuntimeError(f"the editor has {editor.NumberOfOperands} rows, not {len(operands)}")
    return rows


def editor_rows(plan: dict[str, Any], operands: list[dict[str, Any]], save: bool) -> list[dict]:
    """What ``fill_editor`` is given: the compensator, then each operand (followed by ``SAVE``
    with its number where ``save``)."""
    reach_mm = float(plan["compensator_reach_mm"])
    rows: list[dict[str, Any]] = [
        # COMP: the surface, and 0 for its thickness
        {
            "type": "COMP",
            "numbers": [plan["compensator_surface"], 0],
            "min": -reach_mm,
            "max": reach_mm,
        }
    ]
    for number, operand in enumerate(operands, start=1):
        size = float(operand["size"])
        rows.append(
            {"type": operand["type"], "numbers": operand["surfaces"], "min": -size, "max": size}
        )
        if save:
            rows.append({"type": "SAVE", "numbers": [number]})
    return rows


def run_tolerancing(run: Any, plan: dict[str, Any], found: dict[str, Any]) -> None:
    """Run the Tolerancing tool on the editor's rows (module docstring). Its settings as read
    back, and what it said of itself, are put into ``found`` as they come, so that they are there
    if it fails."""
    names = run.zos.ZOSAPI.Tools.Tolerancing
    tool = run.oss.Tools.OpenTolerancing()
    if tool is None:
        raise RuntimeError("the Tolerancing tool did not open (is another tool open?)")
    try:
        for name, value in (
            ("SetupMode", member(names.SetupModes, "Sensitivity")),
            ("SetupChange", member(names.SetupChanges, "LinearDifference")),
            ("SetupCache", member(names.SetupCaches, "RecomputeAll")),
            ("Criterion", member(names.Criterions, "RMSWavefront")),
            ("CriterionSampling", int(plan["sampling"])),
            ("CriterionComp", member(names.CriterionComps, "OptimizeAll_DLS")),
            ("CriterionField", member(names.CriterionFields, "UserDefined")),
            ("NumberOfRuns", 0),
            ("NumberToSave", 0),
            ("OpenDataViewer", False),
            ("OutputFile", REPORT_FILE),  # names alone: Zemax writes beside the lens
            ("SaveTolDataFile", True),
            ("TolDataFile", DATA_FILE),
        ):
            found[name] = set_and_read(run, tool, name, value)
        for name in ("CriterionCycle", "IsForceRayAimingUsed", "SetupPolynomial"):  # left alone
            found[f"{name}_as_it_comes"] = str(getattr(tool, name, "not there"))
        tool.RunAndWaitForCompletion()
        found["ErrorMessage"] = without_folder(str(getattr(tool, "ErrorMessage", "")))
        found["ResultFilename"] = PureWindowsPath(str(tool.ResultFilename)).name
        if hasattr(tool, "Succeeded") and not tool.Succeeded:
            raise RuntimeError(f"the Tolerancing tool did not succeed: {found['ErrorMessage']}")
    finally:
        tool.Close()


def _written(folder: Path, name: str) -> Path:
    """A file Zemax has written in ``folder``, waited for a little; RuntimeError with what is
    there if it is not."""
    waited_until = time.monotonic() + WAIT_FOR_FILE_S
    while True:
        for path in folder.rglob("*"):
            if path.name.lower() == name.lower():
                return path
        if time.monotonic() > waited_until:
            there = sorted(path.name for path in folder.rglob("*"))
            raise RuntimeError(f"Zemax wrote no {name} beside the lens, only {there}")
        time.sleep(0.2)


def _keep_text(run: Any, source: Path, relative: str) -> None:
    """Keep a text Zemax wrote as UTF-8 (it writes UTF-16), without the PC's folders."""
    raw = source.read_bytes()
    wide = raw.startswith((b"\xff\xfe", b"\xfe\xff"))
    text = raw.decode("utf-16") if wide else raw.decode("utf-8-sig", errors="replace")
    text = without_folder(text.replace("\r\n", "\n"))
    run.path(relative).write_text(text, encoding="utf-8", newline="\n")


def read_sensitivity(run: Any, data_file: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The criterion's nominal value and the compensator's range, and one row an operand, from
    the ``.ZTD`` file (the Tolerance Data Viewer).

    Raises
    ------
    RuntimeError
        If the viewer does not open or has no sensitivity data.
    """
    viewer = run.oss.Tools.OpenToleranceDataViewer()
    if viewer is None:
        raise RuntimeError("the Tolerance Data Viewer did not open")
    try:
        viewer.FileName = str(data_file)
        viewer.RunAndWaitForCompletion()
        if hasattr(viewer, "Succeeded") and not viewer.Succeeded:
            raise RuntimeError(f"the Tolerance Data Viewer did not succeed: {viewer.ErrorMessage}")
        data = viewer.SensitivityData
        if data is None or data.NumberOfCriteria < 1:
            raise RuntimeError(f"{data_file.name} holds no sensitivity data")
        criterion = data.GetCriterion(0)
        nominal = {
            "criterion": str(criterion.Name),
            "nominal": plain(float(criterion.NominalValue)),
            "compensators": [
                {
                    "type": str(each.OperandType),
                    "min": plain(float(each.Minimum)),
                    "max": plain(float(each.Maximum)),
                    "mean": plain(float(each.Mean)),
                }
                for each in map(data.GetCompensator, range(data.NumberOfCompensators))
            ],
        }
        rows = []
        for index in range(data.NumberOfResultOperands):
            operand = data.GetOperand(index)
            effect = operand.GetEffectOnCriterion(0)
            rows.append(
                {
                    "operand": index + 1,
                    "type": str(operand.OperandType),
                    "min": plain(float(operand.Minimum)),
                    "max": plain(float(operand.Maximum)),
                    "change_at_min": plain(float(effect.EstimatedChangeMinimum)),
                    "change_at_max": plain(float(effect.EstimatedChangeMaximum)),
                }
            )
        return nominal, rows
    finally:
        viewer.Close()


def _open_on_axis(run: Any, source: Path, folder: Path, open_file: Callable[[Path], Any]) -> float:
    """Open a copy of the file in ``folder`` with its first field alone, put its image at the best
    RMS wavefront (Quick Focus, called as ``zemax_tolerancing`` calls it) and check its status;
    return how far the image was moved (mm)."""
    copied = folder / source.name
    shutil.copyfile(source, copied)
    try:
        open_file(copied)
    except SystemExit as error:  # a glass Zemax does not have, say: the rest is still done
        raise RuntimeError(f"{source.name} could not be opened: {error}") from error
    fields = run.oss.SystemData.Fields
    while fields.NumberOfFields > 1:
        fields.DeleteFieldAt(fields.NumberOfFields)
    require_okay(run, f"{FOLDER} {source.name}, its first field alone")
    last = run.oss.LDE.GetSurfaceAt(run.oss.LDE.NumberOfSurfaces - 2)
    before_mm = float(last.Thickness)
    tool = run.oss.Tools.OpenQuickFocus()
    try:
        tool.Criterion = wavefront_criterion(run)[0]
        tool.UseCentroid = True
        tool.RunAndWaitForCompletion()
    finally:
        tool.Close()
    require_okay(run, f"{FOLDER} {source.name}, after Quick Focus")
    return float(last.Thickness) - before_mm


def _failure_kept(run: Any, part: str, function: Callable[[], None]) -> None:
    """Do one part of the step; if it fails, keep why beside its output, as logs are not in git."""
    try:
        function()
    except Exception as error:
        said = without_folder(f"{type(error).__name__}: {error}")
        run.write_json(f"{FOLDER}/{part}_failed.json", {"error": said})
        LOG.error("%s %s: %s", FOLDER, part, said)
        raise


def do_zemax_tolerancer(
    run: Any, settings: dict[str, Any], design_dir: Path, open_file: Callable[[Path], Any]
) -> None:
    """The two steps of the module docstring; ``run`` is ``make_zemax_reference.Run``. If one
    fails, it is logged and the other is still done."""
    plan = tolerancer_plan(settings)
    LOG.info("==== %s", FOLDER)
    source = design_dir / plan["file"]
    for part, function in (("sensitivity", _sensitivity), ("saved", _saved)):
        if part == "sensitivity" or plan.get("saved"):
            run.attempt(
                f"{FOLDER} {part}",
                lambda part=part, function=function: _failure_kept(
                    run, part, lambda: function(run, plan, source, open_file)
                ),
            )


def _sensitivity(
    run: Any, plan: dict[str, Any], source: Path, open_file: Callable[[Path], Any]
) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary)
        found: dict[str, Any] = {
            "quick_focus_moved_image_mm": _open_on_axis(run, source, folder, open_file)
        }
        rows = fill_editor(run, editor_rows(plan, plan["operands"], save=False))
        run.write_csv(f"{FOLDER}/tolerance_editor.csv", rows)
        try:
            run_tolerancing(run, plan, found)
        finally:
            run.write_json(f"{FOLDER}/settings.json", found)
        try:  # the report is a second copy of the numbers: without it the step goes on
            _keep_text(run, _written(folder, REPORT_FILE), f"{FOLDER}/report.txt")
        except (OSError, RuntimeError) as error:
            run.warn(f"{FOLDER}: no text report: {error}")
        nominal, table = read_sensitivity(run, _written(folder, DATA_FILE))
        run.write_json(f"{FOLDER}/nominal.json", nominal)
        run.write_csv(f"{FOLDER}/sensitivity.csv", table)
        asked = [each["type"] for each in plan["operands"]]
        if sorted(row["type"] for row in table) != sorted(asked):  # the order may be Zemax's
            raise RuntimeError(f"the table is of {[row['type'] for row in table]}, not {asked}")
        LOG.info("nominal %s %s waves, %d operands", *list(nominal.values())[:2], len(table))


def _saved(run: Any, plan: dict[str, Any], source: Path, open_file: Callable[[Path], Any]) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary)
        _open_on_axis(run, source, folder, open_file)
        fill_editor(run, editor_rows(plan, plan["saved"], save=True))
        run_tolerancing(run, plan, {})
        kept = [path for path in sorted(folder.rglob(SAVED_FILES)) if path.is_file()]
        for path in kept:
            shutil.copyfile(path, run.path(f"{FOLDER}/saved/{path.name}"))
        if not kept:
            there = sorted(path.name for path in folder.rglob("*"))
            raise RuntimeError(f"SAVE wrote no {SAVED_FILES} beside the lens, only {there}")
