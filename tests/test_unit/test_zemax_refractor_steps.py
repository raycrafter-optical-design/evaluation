"""The ``chromatic`` and ``optimise`` steps (raycrafter #420, #421), on a made-up OpticStudio: they
cannot be run here, so these check what they write, that their settings are checked, and that the
five refractor designs and the five SCTs ask for them."""

import csv
import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from evaluation_tools.from_zemax import make_zemax_reference as reference
from evaluation_tools.from_zemax import zemax_chromatic, zemax_optimise, zemax_settings
from evaluation_tools.from_zemax.zemax_optimise import optimise_plan

REPO = Path(__file__).resolve().parents[2]
REFRACTORS = sorted((REPO / "designs" / "from_raycrafter").glob("refractor_*"))
SCTS = sorted((REPO / "designs" / "from_raycrafter").glob("sct_*"))


class Cell:
    """An editor cell: a value, and whether it was made a variable."""

    def __init__(self) -> None:
        self.IntegerValue = 0
        self.DoubleValue = 0.0
        self.Value = ""  # what the editor shows: text, as Zemax gives it
        self.variable = False

    def MakeSolveVariable(self) -> bool:
        self.variable = True
        return True


class Surface:
    def __init__(self, radius: float, thickness: float, material: str = "") -> None:
        self.Radius, self.Thickness, self.Material = radius, thickness, material
        self.RadiusCell, self.ThicknessCell = Cell(), Cell()
        self.cells: dict[str, Cell] = {}

    def GetSurfaceCell(self, column: str) -> Cell:
        return self.cells.setdefault(column, Cell())


class MeritRow:
    def __init__(self) -> None:
        self.TypeName, self.Target, self.Weight, self.Value = "", 0.0, 0.0, 0.0
        self.cells: dict[str, Cell] = {}

    def ChangeType(self, kind: str) -> bool:
        self.TypeName = kind
        return True

    def GetOperandCell(self, column: str) -> Cell:
        return self.cells.setdefault(column, Cell())


class MeritEditor:
    """The merit function editor: rows, the wizard (which writes one row) and operand values."""

    def __init__(self, wavelengths) -> None:
        self.rows: list[MeritRow] = []
        self.wavelength_weights_at_wizard: list[float] = []

        def wizard_ok() -> None:
            self.wavelength_weights_at_wizard = [w.Weight for w in wavelengths.items]
            row = MeritRow()
            row.ChangeType("RSCE")
            self.rows.append(row)

        common = SimpleNamespace(OK=wizard_ok)
        # The ring counts the wizard offers, by label, as the ZOS-API lists them.
        ring_labels = [str(count) for count in range(1, 21)]
        self.SEQOptimizationWizard = SimpleNamespace(
            CommonSettings=common,
            PupilIntegrationMethod=0,
            Arm=0,
            NumberOfRings=len(ring_labels),
            GetRingAt=lambda index: ring_labels[index],
            GlassMin=1.0,
            GlassMax=10.0,
            GlassEdge=1.0,
            AirMin=0.5,
            AirMax=1000.0,
            AirEdge=0.5,
        )

    @property
    def NumberOfOperands(self) -> int:
        return len(self.rows)

    def DeleteAllRows(self) -> int:
        count = len(self.rows)
        self.rows = []
        return count

    def InsertNewOperandAt(self, number: int) -> MeritRow:
        row = MeritRow()
        self.rows.insert(number - 1, row)
        return row

    def GetOperandAt(self, number: int) -> MeritRow:
        return self.rows[number - 1]

    def CalculateMeritFunction(self) -> float:
        return 0.5

    def GetOperandValue(self, kind, int1, int2, *data) -> float:
        return {"EFFL": 1016.0, "AXCL": 1e-7 if (int1, int2) == (2, 3) else -0.5167}.get(kind, 1.0)


def made_up_run(tmp_path: Path, settings: dict) -> reference.Run:
    """A run on a made-up OpticStudio holding an air-spaced doublet at d, F and C."""
    items = [SimpleNamespace(Wavelength=um, Weight=1.0) for um in (0.5875618, 0.4861327, 0.6562725)]
    wavelengths = SimpleNamespace(
        items=items, NumberOfWavelengths=3, GetWavelength=lambda number: items[number - 1]
    )
    surfaces = [
        Surface(float("inf"), float("inf")),
        Surface(600.0, 9.0, "N-BK7"),
        Surface(-400.0, 0.3),
        Surface(-405.0, 6.0, "N-F2"),
        Surface(-1500.0, 1007.8),
        Surface(0.0, 0.0),
    ]
    lde = SimpleNamespace(
        NumberOfSurfaces=len(surfaces), GetSurfaceAt=lambda number: surfaces[number]
    )
    names = SimpleNamespace(**{name: name for name in ("EFFL", "AXCL", "RSCE")})
    columns = SimpleNamespace(**{name: name for name in ("Param1", "Param2", "Param3", "Param4")})
    surface_columns = SimpleNamespace(**{f"Par{number}": f"Par{number}" for number in range(1, 9)})

    class Optimiser:
        MaxCores, InitialMeritFunction, CurrentMeritFunction, Targets, Variables = 8, 0.5, 0.4, 3, 5

        def RunAndWaitForCompletion(self) -> bool:
            surfaces[1].Radius = 610.0  # the optimiser moved a radius
            return True

        def Close(self) -> bool:
            return True

    optimization = SimpleNamespace(
        OptimizationAlgorithm=SimpleNamespace(DampedLeastSquares="DLS"),
        OptimizationCycles=SimpleNamespace(Automatic="auto"),
    )
    zos = SimpleNamespace(
        ZOSAPI=SimpleNamespace(
            Editors=SimpleNamespace(
                MFE=SimpleNamespace(MeritOperandType=names, MeritColumn=columns),
                LDE=SimpleNamespace(SurfaceColumn=surface_columns),
            ),
            Tools=SimpleNamespace(Optimization=optimization),
        )
    )
    saved: list[str] = []
    oss = SimpleNamespace(
        LDE=lde,
        MFE=MeritEditor(wavelengths),
        SystemData=SimpleNamespace(
            Wavelengths=wavelengths, Aperture=SimpleNamespace(AFocalImageSpace=False)
        ),
        Tools=SimpleNamespace(OpenLocalOptimization=Optimiser),
        update_status=lambda: None,
        save_as=lambda path: saved.append(str(path)),
        saved=saved,
    )
    return reference.Run(zos, oss, tmp_path, settings)


def fake_beam_numbers(run, hx, hy, wavelength=None):
    return {"effective_focal_length_mm": 1016.0, "rms_spot_centroid_mm": 0.001 * (wavelength or 1)}


def test_the_chromatic_step_on_a_made_up_run(tmp_path, monkeypatch):
    monkeypatch.setattr(zemax_chromatic, "beam_numbers", fake_beam_numbers)
    analyses = []
    monkeypatch.setattr(
        zemax_chromatic, "run_analysis", lambda run, relative, name, values: analyses.append(name)
    )
    run = made_up_run(tmp_path, {"sampling": {}})
    zemax_chromatic.do_chromatic(run)
    assert run.failed == []
    with (tmp_path / "chromatic/by_wavelength.csv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["wavelength"] for row in rows] == ["1", "2", "3", "0"]  # 0: all together
    with (tmp_path / "chromatic/axial_colour.csv").open(encoding="utf-8") as stream:
        pairs = list(csv.DictReader(stream))
    assert [(p["wavelength_1"], p["wavelength_2"]) for p in pairs] == [
        ("1", "2"),
        ("1", "3"),
        ("2", "3"),
    ]
    assert float(pairs[2]["axcl_mm"]) == pytest.approx(1e-7)
    assert analyses == ["FocalShiftDiagram"]


def test_the_optimise_step_on_a_made_up_run(tmp_path, monkeypatch):
    monkeypatch.setattr(zemax_optimise, "beam_numbers", fake_beam_numbers)
    settings = {
        "sampling": {},
        "optimise": {
            "focal_length_mm": 1016.0,
            "same_focus_wavelengths": [2, 3],
            "merit_wavelengths": [1],
            "criteria": ["spot"],
        },
    }
    run = made_up_run(tmp_path, settings)
    zemax_optimise.do_optimise(
        run, optimise_plan(settings), lambda: {}, lambda system: [(0.0, 0.0), (0.0, 1.0)]
    )
    assert run.failed == []
    record = json.loads((tmp_path / "optimise/spot/optimise_run.json").read_text())
    assert record["variable_radii_surfaces"] == [1, 2, 3, 4]  # the flat image is not varied
    assert record["variable_thickness_surface"] == 4
    assert (record["initial_merit"], record["final_merit"]) == (0.5, 0.4)
    # C and F had weight 0 while the wizard ran, and their weights were then put back.
    assert run.oss.MFE.wavelength_weights_at_wizard == [1.0, 0.0, 0.0]
    assert [w.Weight for w in run.oss.SystemData.Wavelengths.items] == [1.0, 1.0, 1.0]
    rows = run.oss.MFE.rows
    assert [row.TypeName for row in rows] == ["EFFL", "AXCL", "RSCE"]
    assert rows[0].Target == 1016.0
    assert (rows[1].cells["Param1"].IntegerValue, rows[1].cells["Param2"].IntegerValue) == (2, 3)
    before = json.loads((tmp_path / "optimise/spot/before.json").read_text())
    after = json.loads((tmp_path / "optimise/spot/after.json").read_text())
    assert (before["surfaces"][1]["radius_mm"], after["surfaces"][1]["radius_mm"]) == (600.0, 610.0)
    assert len(after["beams"]) == 4  # two fields, at d and with all wavelengths
    assert run.oss.saved and run.oss.saved[0].endswith("system.zmx")
    # evaluation #217: 6 rings by default, found by label; no boundaries unless asked for.
    assert record["wizard"]["Ring"] == 5 and record["wizard"]["rings"] == 6
    assert not record["wizard"]["IsGlassUsed"] and not record["wizard"]["IsAirUsed"]


def test_the_optimise_step_sets_rings_and_boundaries(tmp_path, monkeypatch):
    """evaluation #217: the wizard's rings and its glass and air limits, as the plan asks; the
    largest thicknesses left free."""
    monkeypatch.setattr(zemax_optimise, "beam_numbers", fake_beam_numbers)
    boundaries = {"glass_min_mm": 3.0, "glass_edge_mm": 3.5, "air_min_mm": 0.4, "air_edge_mm": 0.4}
    settings = {
        "sampling": {},
        "optimise": {
            "focal_length_mm": 1016.0,
            "same_focus_wavelengths": [2, 3],
            "criteria": ["wavefront"],
            "rings": 8,
            "boundaries": boundaries,
        },
    }
    run = made_up_run(tmp_path, settings)
    zemax_optimise.do_optimise(
        run, optimise_plan(settings), lambda: {}, lambda system: [(0.0, 0.0), (0.0, 1.0)]
    )
    assert run.failed == []
    wizard = json.loads((tmp_path / "optimise/wavefront/optimise_run.json").read_text())["wizard"]
    assert (wizard["Ring"], wizard["rings"]) == (7, 8)
    assert wizard["IsGlassUsed"] and wizard["IsAirUsed"]
    assert (wizard["GlassMin"], wizard["GlassEdge"]) == (3.0, 3.5)
    assert (wizard["AirMin"], wizard["AirEdge"]) == (0.4, 0.4)
    assert wizard["GlassMax"] == wizard["AirMax"] == zemax_optimise.UNBOUNDED_MM


def test_rings_the_wizard_does_not_offer_fail_that_step(tmp_path, monkeypatch):
    monkeypatch.setattr(zemax_optimise, "beam_numbers", fake_beam_numbers)
    settings = {
        "sampling": {},
        "optimise": {"focal_length_mm": 100.0, "same_focus_wavelengths": None, "rings": 20},
    }
    run = made_up_run(tmp_path, settings)
    run.oss.MFE.SEQOptimizationWizard.NumberOfRings = 12  # this OpticStudio lists 1 to 12
    zemax_optimise.do_optimise(run, optimise_plan(settings), lambda: {}, lambda system: [])
    assert run.failed == ["optimise spot"]


def test_the_optimise_step_varies_the_chosen_radii_and_asphere_terms(tmp_path, monkeypatch):
    """#421: an SCT's optimise varies only some radii and its asphere's terms, holding no
    colour focus (``same_focus_wavelengths`` null)."""
    monkeypatch.setattr(zemax_optimise, "beam_numbers", fake_beam_numbers)
    settings = {
        "sampling": {},
        "optimise": {
            "focal_length_mm": 1016.0,
            "same_focus_wavelengths": None,
            "criteria": ["wavefront"],
            "radius_surfaces": [1, 4],
            "asphere_terms": [[2, 2], [2, 3]],
        },
    }
    run = made_up_run(tmp_path, settings)
    zemax_optimise.do_optimise(
        run, optimise_plan(settings), lambda: {}, lambda system: [(0.0, 0.0), (0.0, 1.0)]
    )
    assert run.failed == []
    record = json.loads((tmp_path / "optimise/wavefront/optimise_run.json").read_text())
    assert record["variable_radii_surfaces"] == [1, 4]
    assert record["variable_asphere_terms"] == [[2, 2], [2, 3]]
    surfaces = [run.oss.LDE.GetSurfaceAt(number) for number in range(6)]
    assert [s.RadiusCell.variable for s in surfaces] == [False, True, False, False, True, False]
    assert surfaces[2].cells["Par2"].variable and surfaces[2].cells["Par3"].variable
    assert "Par4" not in surfaces[2].cells
    assert [row.TypeName for row in run.oss.MFE.rows] == ["EFFL", "RSCE"]  # no AXCL
    before = json.loads((tmp_path / "optimise/wavefront/before.json").read_text())
    assert "axcl_mm" not in before
    assert [term["parameter"] for term in before["asphere_terms"]] == [2, 3]


@pytest.mark.parametrize(
    "changed",
    [
        {"focal_length_mm": -1},
        {"same_focus_wavelengths": [2]},
        {"radius_surfaces": [0]},
        {"asphere_terms": [[2]]},
        {"criteria": ["strehl"]},
        {"merit_wavelengths": []},
        {"rings": 0},
        {"rings": 3.5},
        {"boundaries": {"glass_thickness_mm": 3.0}},
        {"boundaries": {"air_min_mm": -1.0}},
    ],
)
def test_a_wrong_optimise_plan_is_refused(changed):
    plan = {"focal_length_mm": 100.0, "same_focus_wavelengths": [2, 3], **changed}
    with pytest.raises(SystemExit):
        optimise_plan({"optimise": plan})


def test_the_new_steps_are_added_steps_that_the_script_knows():
    for name in (zemax_settings.CHROMATIC, zemax_settings.OPTIMISE):
        assert name in zemax_settings.ADDED_STEPS
        assert name in reference.ADDED_STEP_FUNCTIONS


def test_the_five_refractors_ask_for_the_new_steps():
    assert [path.name for path in REFRACTORS] == [
        "refractor_achromat_12in_f4",
        "refractor_achromat_4in_f10",
        "refractor_ed_4in_f7",
        "refractor_triplet_4in_f4",
        "refractor_triplet_4in_f7",
    ]
    optimised = []
    for folder in REFRACTORS:
        settings = zemax_settings.load_settings(folder)
        names = zemax_settings.planned_systems(settings)
        assert names[:2] == ["as_exported", zemax_settings.CHROMATIC]
        if zemax_settings.OPTIMISE in names:
            optimise_plan(settings)
            optimised.append(folder.name)
    assert optimised == ["refractor_achromat_4in_f10", "refractor_triplet_4in_f7"]


def test_the_five_scts_ask_for_the_new_steps():
    assert [path.name for path in SCTS] == [
        "sct_14in_f10",
        "sct_8in_f10",
        "sct_8in_f10_flat_corrector",
        "sct_8in_flat_secondary",
        "sct_8in_flat_slower_primary",
    ]
    optimised = []
    for folder in SCTS:
        settings = zemax_settings.load_settings(folder)
        names = zemax_settings.planned_systems(settings)
        assert names[:2] == ["as_exported", zemax_settings.CHROMATIC]
        if zemax_settings.OPTIMISE in names:
            plan = optimise_plan(settings)
            assert plan["pair"] is None and plan["asphere_terms"]
            optimised.append(folder.name)
    assert optimised == ["sct_8in_f10"]


def sag_mm(radius_mm: float, height_mm: float) -> float:
    """A sphere's sag at ``height_mm`` (0 for a flat surface)."""
    if radius_mm == 0.0:
        return 0.0
    return radius_mm - math.copysign(math.sqrt(radius_mm**2 - height_mm**2), radius_mm)


def lens_surfaces_of(zmx: Path) -> list[dict[str, float]]:
    """Each surface's radius, thickness after it, glass and semi-diameter, from a ``.zmx``."""
    surfaces: list[dict] = []
    for line in zmx.read_text(encoding="utf-8", errors="replace").splitlines():
        words = line.split()
        if not words:
            continue
        if words[0] == "SURF":
            surfaces.append({"radius_mm": 0.0, "thickness_mm": 0.0, "glass": "", "semi_mm": 0.0})
        elif surfaces and words[0] == "CURV":
            curvature = float(words[1])
            surfaces[-1]["radius_mm"] = 1.0 / curvature if curvature else 0.0
        elif surfaces and words[0] == "DISZ" and words[1] != "INFINITY":
            surfaces[-1]["thickness_mm"] = float(words[1])
        elif surfaces and words[0] == "GLAS":
            surfaces[-1]["glass"] = words[1]
        elif surfaces and words[0] == "DIAM":
            surfaces[-1]["semi_mm"] = float(words[1])
    return surfaces


@pytest.mark.parametrize("name", ["refractor_achromat_4in_f10", "refractor_triplet_4in_f7"])
def test_raycrafter_s_design_starts_inside_the_optimiser_s_limits(name):
    """evaluation #217: the glass and air limits are RayCrafter's own, so the design Zemax starts
    from keeps them (else the optimiser would begin by paying a penalty RayCrafter never did)."""
    folder = REPO / "designs" / "from_raycrafter" / name
    limits = optimise_plan(zemax_settings.load_settings(folder))["boundaries"]
    surfaces = lens_surfaces_of(folder / f"{name}.zmx")
    last_lens = max(number for number, surface in enumerate(surfaces) if surface["glass"])
    for number in range(1, last_lens + 1):  # each gap from a lens surface to the next
        front, back = surfaces[number], surfaces[number + 1]
        height_mm = max(front["semi_mm"], back["semi_mm"])
        centre_mm = front["thickness_mm"]
        edge_mm = centre_mm - sag_mm(front["radius_mm"], height_mm)
        edge_mm += sag_mm(back["radius_mm"], height_mm)
        kind = "glass" if front["glass"] else "air"
        assert centre_mm >= limits[f"{kind}_min_mm"] - 1e-6, (number, kind, centre_mm)
        assert edge_mm >= limits[f"{kind}_edge_mm"] - 1e-6, (number, kind, edge_mm)
