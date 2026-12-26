"""Zemax's own sensitivity table (raycrafter #257, stage B): the script's step on a stand-in for
the ZOS-API, and the comparison on made-up tables. That the real API has the names the step uses
is only known once it has run in Zemax."""

import csv
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from evaluation_tools.from_raycrafter import tolerancing_designs as stage_a
from evaluation_tools.from_raycrafter import tolerancing_sensitivity as S
from evaluation_tools.from_zemax import zemax_settings, zemax_tolerancer
from evaluation_tools.pages.tolerancing_builds_section import sensitivity_rows

FOLDER = stage_a.BY_NAME[S.ACHROMAT].folder
PLAN = {
    "file": "lens.zmx",
    "compensator_surface": 4,
    "compensator_reach_mm": 5.0,
    "sampling": 10,
    "operands": [
        {"type": "TEDY", "surfaces": [2, 4], "size": 4.0},
        {"type": "TSTX", "surfaces": [4], "size": 0.2},
    ],
    "saved": [{"type": "TEDY", "surfaces": [2, 4], "size": 1.0}],
}


# ------------------------------------------------------------------- a stand-in for the API ---
class Row:
    """A row of the tolerance editor."""

    def __init__(self) -> None:
        self.Type, self.Min, self.Max = "TOFF", 0.0, 0.0
        self.Param1 = self.Param2 = self.Param3 = 0
        for number in (1, 2, 3):
            setattr(self, f"Param{number}Cell", SimpleNamespace(Header=f"Int{number}"))

    def ChangeType(self, kind) -> bool:  # noqa: N802 (ZOS-API's names)
        self.Type = kind
        return True


class Editor:
    """The tolerance editor: its first row always stays."""

    def __init__(self) -> None:
        self.rows = [Row(), Row(), Row()]

    @property
    def NumberOfOperands(self) -> int:  # noqa: N802
        return len(self.rows)

    def RemoveOperandAt(self, number) -> None:  # noqa: N802
        del self.rows[number - 1]

    def GetOperandAt(self, number) -> Row:  # noqa: N802
        return self.rows[number - 1]

    def AddOperand(self) -> Row:  # noqa: N802
        self.rows.append(Row())
        return self.rows[-1]


class Tool:
    """The Tolerancing tool: writes its report and data beside the lens, and a file for SAVE."""

    ResultFilename, ErrorMessage, Succeeded = r"C:\Users\someone\Temp\tolerancing.TXT", "", True
    CriterionCycle, IsForceRayAimingUsed, SetupPolynomial = "Auto", False, "None"
    SetupMode = SetupChange = SetupCache = Criterion = CriterionComp = CriterionField = None
    CriterionSampling = NumberOfRuns = NumberToSave = OutputFile = TolDataFile = None
    OpenDataViewer = SaveTolDataFile = None

    def __init__(self, run) -> None:
        self.run, self.closed = run, False

    def RunAndWaitForCompletion(self) -> None:  # noqa: N802
        folder = self.run.opened[-1].parent
        for name in self.run.tool_writes:
            text = "File : C:\\Users\\someone\\Temp\\lens.zmx\r\nmade by Zemax\r\n"
            (folder / name).write_bytes(text.encode("utf-16"))
        if any(row.Type == "SAVE" for row in self.run.oss.TDE.rows):
            (folder / "TSAV_MIN_0001.ZMX").write_text("a perturbed lens")

    def Close(self) -> None:  # noqa: N802
        self.closed = True


class Viewer:
    """The Tolerance Data Viewer: each operand's change is a tenth of its limit."""

    FileName = ""

    def __init__(self, rows) -> None:
        self.rows = [row for row in rows if row.Type not in ("COMP", "SAVE")]
        self.SensitivityData = self
        self.NumberOfCriteria, self.NumberOfCompensators = 1, 1
        self.NumberOfResultOperands = len(self.rows)

    def RunAndWaitForCompletion(self) -> None:  # noqa: N802
        assert Path(self.FileName).exists()

    def GetCriterion(self, _number):  # noqa: N802
        return SimpleNamespace(Name="RMS Wavefront", NominalValue=0.0147)

    def GetCompensator(self, _number):  # noqa: N802
        return SimpleNamespace(OperandType="COMP", Minimum=-0.1, Maximum=0.1, Mean=0.0)

    def GetOperand(self, number):  # noqa: N802
        row = self.rows[number]
        effect = SimpleNamespace(
            EstimatedChangeMinimum=-row.Min / 10.0, EstimatedChangeMaximum=row.Max / 10.0
        )
        return SimpleNamespace(
            OperandType=row.Type,
            Minimum=row.Min,
            Maximum=row.Max,
            GetEffectOnCriterion=lambda _criterion: effect,
        )

    def Close(self) -> None:  # noqa: N802
        """Nothing is held open."""


class QuickFocus:
    """Quick Focus: moves the image of a file with one field only."""

    Criterion = UseCentroid = None

    def __init__(self, oss) -> None:
        self.oss = oss

    def RunAndWaitForCompletion(self) -> None:  # noqa: N802
        assert self.oss.SystemData.Fields.NumberOfFields == 1
        self.oss.last.Thickness -= 0.042

    def Close(self) -> None:  # noqa: N802
        """Nothing is held open."""


class Fields:
    """Three fields."""

    NumberOfFields = 3

    def DeleteFieldAt(self, number) -> None:  # noqa: N802
        assert number == self.NumberOfFields > 1
        self.NumberOfFields -= 1


class FakeRun:
    """What the step uses of ``make_zemax_reference.Run``."""

    def __init__(self, output: Path) -> None:
        self.output, self.opened, self.failed, self.warnings = output, [], [], []
        self.tool_writes = ["tolerancing.ZTD", "tolerancing.TXT"]
        self.tools: list[Tool] = []
        operands = ("COMP", "SAVE", *zemax_tolerancer.SURFACES_NAMED)
        self.names = SimpleNamespace(
            SetupModes=SimpleNamespace(Sensitivity="Sensitivity"),
            SetupChanges=SimpleNamespace(LinearDifference="LinearDifference"),
            SetupCaches=SimpleNamespace(RecomputeAll="RecomputeAll"),
            Criterions=SimpleNamespace(RMSWavefront="RMSWavefront"),
            CriterionComps=SimpleNamespace(OptimizeAll_DLS="OptimizeAll_DLS"),
            CriterionFields=SimpleNamespace(UserDefined="UserDefined"),
        )
        types = SimpleNamespace(**{name: name for name in operands})
        self.zos = SimpleNamespace(
            ZOSAPI=SimpleNamespace(
                Editors=SimpleNamespace(TDE=SimpleNamespace(ToleranceOperandType=types)),
                Tools=SimpleNamespace(
                    Tolerancing=self.names,
                    General=SimpleNamespace(
                        QuickFocusCriterion=SimpleNamespace(RMSWavefront="RMSWavefront")
                    ),
                ),
            )
        )
        self.oss = SimpleNamespace(
            LDE=SimpleNamespace(NumberOfSurfaces=6, GetSurfaceAt=lambda _number: self.oss.last),
            Tools=SimpleNamespace(
                OpenQuickFocus=lambda: QuickFocus(self.oss),
                OpenTolerancing=self._open_tool,
                OpenToleranceDataViewer=lambda: Viewer(self.oss.TDE.rows),
            ),
        )

    def _open_tool(self) -> Tool:
        self.tools.append(Tool(self))
        return self.tools[-1]

    def open_file(self, path: Path) -> None:
        self.opened.append(path)
        self.oss.TDE = Editor()
        self.oss.last = SimpleNamespace(Thickness=241.3)
        self.oss.SystemData = SimpleNamespace(Fields=Fields())

    def attempt(self, step, function) -> None:
        try:
            function()
        except Exception as error:  # noqa: BLE001  (as Run.attempt)
            self.failed.append((step, str(error)))

    def warn(self, message) -> None:
        self.warnings.append(message)

    def path(self, relative) -> Path:
        path = self.output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def write_csv(self, relative, rows) -> None:
        with self.path(relative).open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    def write_json(self, relative, content) -> None:
        self.path(relative).write_text(json.dumps(content))


@pytest.fixture
def run(tmp_path, monkeypatch) -> FakeRun:
    monkeypatch.setattr(zemax_tolerancer, "require_okay", lambda _run, _step: None)
    monkeypatch.setattr(zemax_tolerancer, "WAIT_FOR_FILE_S", 0.0)
    (tmp_path / "lens.zmx").write_text("the design's file")
    return FakeRun(tmp_path / "output")


def _do(run: FakeRun) -> Path:
    zemax_tolerancer.do_zemax_tolerancer(
        run, {"zemax_tolerancer": PLAN}, run.output.parent, run.open_file
    )
    return run.output / "zemax_tolerancer"


def test_the_step_keeps_the_table_the_report_and_the_saved_lenses(run) -> None:
    folder = _do(run)

    assert run.failed == [] and run.warnings == []
    editor = stage_a.csv_rows(folder / "tolerance_editor.csv")
    assert [row["type"] for row in editor] == ["COMP", "TEDY", "TSTX"]
    assert (editor[0]["param1"], editor[0]["min"], editor[0]["max"]) == ("4", "-5.0", "5.0")
    table = stage_a.csv_rows(folder / "sensitivity.csv")
    assert [float(row["change_at_max"]) for row in table] == pytest.approx([0.4, 0.02])
    assert json.loads((folder / "nominal.json").read_text())["nominal"] == 0.0147
    assert (folder / "saved/TSAV_MIN_0001.ZMX").exists()
    # The PC's folders, which name its user, are left out of what is committed
    assert (folder / "report.txt").read_text(encoding="utf-8") == "File : lens.zmx\nmade by Zemax\n"
    settings = json.loads((folder / "settings.json").read_text())
    assert settings["ResultFilename"] == "tolerancing.TXT"
    assert settings["quick_focus_moved_image_mm"] == pytest.approx(-0.042)
    # The design's own file is never opened, as Zemax writes beside the one it has open
    assert all(path.parent != run.output.parent for path in run.opened)
    assert all(tool.closed for tool in run.tools)


def test_a_name_the_api_does_not_have_is_said_with_those_it_has(run) -> None:
    run.names.Criterions = SimpleNamespace(RMSWavefrontError=1)
    _do(run)
    assert "has no RMSWavefront: it has ['RMSWavefrontError']" in run.failed[0][1]
    assert all(tool.closed for tool in run.tools)  # or no other tool would open


def test_a_setting_that_does_not_take_stops_the_step(run, monkeypatch) -> None:
    monkeypatch.setattr(Tool, "SetupMode", property(lambda _s: "SkipSensitivity", lambda _s, _v: 0))
    _do(run)
    assert "SetupMode was set to Sensitivity and reads back as SkipSensitivity" in run.failed[0][1]


def test_a_failure_leaves_its_reason_and_the_settings_so_far_in_files_git_takes(
    run, monkeypatch
) -> None:
    def stopped(_self) -> None:
        raise OSError(r"cannot write C:\Users\someone\Temp\tolerancing.ZTD")

    monkeypatch.setattr(Tool, "RunAndWaitForCompletion", stopped)
    folder = _do(run)
    assert len(run.failed) == 2  # both parts were tried
    for part in ("sensitivity", "saved"):
        said = json.loads((folder / f"{part}_failed.json").read_text())["error"]
        assert said == "OSError: cannot write tolerancing.ZTD"
    assert json.loads((folder / "settings.json").read_text())["Criterion"] == "RMSWavefront"


def test_a_cell_a_row_does_not_use_need_not_be_readable(run, monkeypatch) -> None:
    def unused(_self):
        raise ValueError("not used by this operand")

    monkeypatch.setattr(Row, "Param3", property(unused, lambda _s, _v: None), raising=False)
    folder = _do(run)
    assert run.failed == []
    editor = stage_a.csv_rows(folder / "tolerance_editor.csv")
    assert editor[0]["param3"] == "unreadable: not used by this operand"


def test_a_row_that_reads_back_otherwise_stops_the_step(run, monkeypatch) -> None:
    monkeypatch.setattr(Row, "Param2", property(lambda _s: 7, lambda _s, _v: None), raising=False)
    _do(run)
    assert "row 1 was set to" in run.failed[0][1]


def test_no_data_file_fails_the_table_and_the_saved_lenses_are_still_made(run) -> None:
    run.tool_writes = []
    folder = _do(run)
    ((step, reason),) = run.failed
    assert step == "zemax_tolerancer sensitivity" and "wrote no tolerancing.ZTD" in reason
    assert (folder / "saved/TSAV_MIN_0001.ZMX").exists()


@pytest.mark.parametrize(
    "operand",
    [
        {"type": "TIRX", "surfaces": [2], "size": 1.0},
        {"type": "TEDY", "surfaces": [2], "size": 1.0},
        {"type": "TEDY", "surfaces": [2, 4], "size": 0.0},
    ],
)
def test_an_operand_the_step_cannot_write_is_refused(operand) -> None:
    with pytest.raises(SystemExit, match="not an operand this step can write"):
        zemax_tolerancer.tolerancer_plan({"zemax_tolerancer": {**PLAN, "operands": [operand]}})


# ------------------------------------------------------------------------- the comparison ---
def _table(folder: Path, ours: dict, key: str = "") -> None:
    """Zemax's table made from RayCrafter's numbers (``key``: another of a row's, if it has it)."""
    output = folder / S.OUTPUT
    output.mkdir(parents=True)
    (output / "nominal.json").write_text(json.dumps({"nominal": ours["nominal"]}))
    with (output / "sensitivity.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["type", "min", "max", "change_at_min", "change_at_max"])
        for row in ours["operands"]:
            changes = [
                row.get(f"rms_at_{word}{key}", row[f"rms_at_{word}"]) - ours["nominal"]
                for word in ("min", "max")
            ]
            writer.writerow([row["type"], -row["size"], row["size"], *changes])


@pytest.fixture
def copied(tmp_path) -> Path:
    folder = tmp_path / S.ACHROMAT
    shutil.copytree(FOLDER / S.FOLDER, folder / S.FOLDER)
    return folder


def test_raycrafters_own_numbers_match_and_another_pivot_does_not(copied) -> None:
    ours = S.raycrafter_table()
    (row,) = sensitivity_rows(S.compare_sensitivity(copied))
    assert row["result"] is None and "has not been run" in row["note"]

    _table(copied, ours)
    rows = sensitivity_rows(S.compare_sensitivity(copied))
    assert len(rows) == 1 + len(S.OPERANDS)
    assert all(row["result"] == "match" for row in rows)

    shutil.rmtree(copied / S.OUTPUT)
    _table(copied, ours, key="_about_middle")
    results = {
        row["label"]: row["result"] for row in sensitivity_rows(S.compare_sensitivity(copied))
    }
    assert {label for label, result in results.items() if result != "match"} == {
        label for label in results if "TETX" in label or "TETY" in label
    }


def test_a_table_in_another_order_is_compared_operand_by_operand(copied) -> None:
    ours = S.raycrafter_table()
    _table(copied, {**ours, "operands": ours["operands"][::-1]})
    rows = sensitivity_rows(S.compare_sensitivity(copied))
    assert all(row["result"] == "match" for row in rows)


def test_the_predictions_are_not_written_again_once_zemax_has_run(copied, monkeypatch) -> None:
    before = (copied / S.PREDICTIONS_FILE).read_bytes()
    (copied / S.OUTPUT).mkdir(parents=True)
    monkeypatch.setattr(stage_a, "FROM_RAYCRAFTER", copied.parent)
    with pytest.raises(SystemExit, match="stay as they were run"):
        S.write_sensitivity()
    assert (copied / S.PREDICTIONS_FILE).read_bytes() == before


def test_a_table_of_other_operands_or_none_is_a_fail(copied) -> None:
    (copied / S.OUTPUT).mkdir(parents=True)
    (row,) = sensitivity_rows(S.compare_sensitivity(copied))
    assert row["result"] == "fail" and "not what was asked" in row["note"]


def test_the_committed_predictions_file_and_settings_are_those_made_now() -> None:
    settings = json.loads((FOLDER / stage_a.SETTINGS_FILE).read_text(encoding="utf-8"))
    assert settings[S.FOLDER] == json.loads(json.dumps(S.SETTINGS))
    assert S.FOLDER in zemax_settings.ADDED_STEPS
    assert "TETX ±1" in zemax_tolerancer.plan_text(settings)
    text = (FOLDER / S.SETTINGS["file"]).read_text(encoding="utf-8")
    assert text == S.tolerancer_file()
