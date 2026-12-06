"""A glass of a vendor's file replaced before Zemax analyses it (Cousa's SEAWATER), checked
against a stand-in for OpticStudio's lens data editor."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from evaluation_tools.from_zemax import zemax_replaced_glass as replaced

PLAN = {
    "from": "SEAWATER",
    "surfaces": [2, 3],
    "nd": 1.3336,
    "vd": 64.3,
    "dpgf": -0.19,
    "to": "water",
    "reason": "tissue stand-in",
}


class MaterialCell:
    """A material cell that takes a model glass, or ignores it (``refuse``)."""

    def __init__(self, refuse: bool = False) -> None:
        self.refuse = refuse
        self.data = SimpleNamespace(Type="Fixed", _S_MaterialModel=None)

    def CreateSolveType(self, kind: str) -> SimpleNamespace:
        return SimpleNamespace(
            Type=kind, _S_MaterialModel=SimpleNamespace(IndexNd=0, AbbeVd=0, dPgF=0)
        )

    def SetSolveData(self, solve: SimpleNamespace) -> None:
        if not self.refuse:
            self.data = solve

    def GetSolveData(self) -> SimpleNamespace:
        return self.data


class Row:
    def __init__(self, material: str, refuse: bool = False) -> None:
        self.Material = material
        self.MaterialCell = MaterialCell(refuse)


def stand_in(materials: list[str], refuse: bool = False) -> tuple[SimpleNamespace, SimpleNamespace]:
    rows = [Row(material, refuse) for material in materials]
    lde = SimpleNamespace(GetSurfaceAt=lambda number: rows[number])
    zos = SimpleNamespace(
        ZOSAPI=SimpleNamespace(
            Editors=SimpleNamespace(SolveType=SimpleNamespace(MaterialModel="MaterialModel"))
        )
    )
    return zos, SimpleNamespace(LDE=lde, update_status=lambda: None, rows=rows)


def test_the_named_surfaces_get_the_model_glass_and_it_is_read_back():
    zos, oss = stand_in(["", "BK7", "SEAWATER", "seawater", ""])
    assert replaced.replace_glass(zos, oss, PLAN) == [2, 3]
    model = oss.rows[2].MaterialCell.data._S_MaterialModel
    assert (model.IndexNd, model.AbbeVd, model.dPgF) == (1.3336, 64.3, -0.19)
    assert oss.rows[1].MaterialCell.data._S_MaterialModel is None  # others untouched


def test_a_surface_with_another_glass_stops_the_run_and_changes_nothing():
    zos, oss = stand_in(["", "BK7", "SEAWATER", "BK7"])
    with pytest.raises(RuntimeError, match="surface 3 has 'BK7', not SEAWATER"):
        replaced.replace_glass(zos, oss, PLAN)
    assert oss.rows[2].MaterialCell.data._S_MaterialModel is None


def test_a_value_zemax_did_not_take_stops_the_run():
    zos, oss = stand_in(["", "BK7", "SEAWATER", "SEAWATER"], refuse=True)
    with pytest.raises(RuntimeError, match="did not take"):
        replaced.replace_glass(zos, oss, PLAN)


def test_a_solve_zemax_refuses_stops_the_run_naming_the_surface():
    zos, oss = stand_in(["", "BK7", "SEAWATER", "SEAWATER"])

    def refuse(_kind: str) -> None:
        raise ValueError("cell is read-only")  # as a .NET exception would arrive

    oss.rows[3].MaterialCell.CreateSolveType = refuse
    with pytest.raises(RuntimeError, match="refused the model glass on surface 3"):
        replaced.replace_glass(zos, oss, PLAN)


def test_a_plan_that_is_not_clear_is_refused():
    replaced.check_plan(PLAN)
    for bad in (
        PLAN | {"surfaces": []},
        PLAN | {"surfaces": [2.5]},
        PLAN | {"nd": 0.9},
        PLAN | {"vd": "64"},
        {key: value for key, value in PLAN.items() if key != "reason"},
        PLAN | {"colour": "blue"},
    ):
        with pytest.raises(ValueError):
            replaced.check_plan(bad)


def test_apply_says_so_once_and_does_nothing_without_a_plan():
    zos, oss = stand_in(["", "BK7", "SEAWATER", "SEAWATER"])
    run = SimpleNamespace(zos=zos, oss=oss, settings={replaced.SETTING: PLAN}, warnings=[])
    run.warn = run.warnings.append
    assert replaced.apply(run) == [2, 3]
    assert replaced.apply(run) == [2, 3]
    assert len(run.warnings) == 1 and "SEAWATER" in run.warnings[0]
    assert replaced.apply(SimpleNamespace(settings={})) == []
