"""Surfaces inserted into a lens file before Zemax analyses it (a black box in a system, #34),
checked against a stand-in for OpticStudio's lens data editor."""

from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from evaluation_tools.from_zemax import zemax_inserted_surfaces as inserted

PLAN = {
    "after_surface": 2,
    "thickness_mm": 300.0,
    "surfaces": [
        {
            "comment": "lens front",
            "radius_mm": 100.0,
            "thickness_mm": 5.0,
            "material": "N-BK7",
            "semi_diameter_mm": 12.7,
        },
        {"comment": "lens back", "radius_mm": -100.0, "thickness_mm": 200.0},
        {"comment": "flat window", "thickness_mm": 2.0, "material": "N-BK7"},
    ],
}


class Cell:
    """The semi-diameter cell: automatic until made fixed."""

    def __init__(self) -> None:
        self.solve = "Automatic"

    def MakeSolveFixed(self) -> None:
        self.solve = "Fixed"

    def GetSolveData(self) -> SimpleNamespace:
        return SimpleNamespace(Type=self.solve)


class Apertures:
    def __init__(self) -> None:
        self.CurrentType = "None"

    def CreateApertureTypeSettings(self, kind: str) -> str:
        return kind

    def ChangeApertureTypeSettings(self, kind: str) -> None:
        self.CurrentType = kind


class Row:
    def __init__(self, thickness: float = 0.0, material: str = "") -> None:
        self.Thickness, self.Material, self.Comment = thickness, material, ""
        self.Radius = math.inf
        self.SemiDiameter = 0.0
        self.SemiDiameterCell = Cell()
        self.ApertureData = Apertures()


class Editor:
    """Object, stop, the box's output plane, image."""

    def __init__(self) -> None:
        self.rows = [Row(math.inf), Row(10.0), Row(50.0), Row()]

    @property
    def NumberOfSurfaces(self) -> int:
        return len(self.rows)

    def GetSurfaceAt(self, number: int) -> Row:
        return self.rows[number]

    def InsertNewSurfaceAt(self, number: int) -> Row:
        self.rows.insert(number, Row())
        return self.rows[number]


def stand_in_run() -> SimpleNamespace:
    apertures = SimpleNamespace(FloatingAperture="FloatingAperture")
    lde_names = SimpleNamespace(SurfaceApertureTypes=apertures)
    zos = SimpleNamespace(ZOSAPI=SimpleNamespace(Editors=SimpleNamespace(LDE=lde_names)))
    oss = SimpleNamespace(LDE=Editor(), update_status=lambda: None)
    return SimpleNamespace(zos=zos, oss=oss)


def test_the_surfaces_go_in_front_of_the_image_as_the_settings_say():
    run = stand_in_run()
    assert inserted.insert_surfaces(run.zos, run.oss, PLAN) == [3, 4, 5]
    rows = run.oss.LDE.rows
    assert len(rows) == 7 and rows[2].Thickness == 300.0
    assert (rows[3].Radius, rows[3].Material, rows[3].Thickness) == (100.0, "N-BK7", 5.0)
    assert rows[3].SemiDiameter == 12.7 and rows[3].ApertureData.CurrentType == "FloatingAperture"
    assert rows[4].ApertureData.CurrentType == "None"  # no semi-diameter given: nothing blocked
    assert (rows[4].Radius, rows[4].Material) == (-100.0, "")
    assert math.isinf(rows[5].Radius) and rows[5].Material == "N-BK7"
    assert rows[6].Thickness == 0.0  # the image is still last


class RefusingRow(Row):
    """A surface whose glass Zemax does not find, so the material stays empty."""

    def __setattr__(self, name: str, value: object) -> None:
        super().__setattr__(name, "" if name == "Material" else value)


class RefusingEditor(Editor):
    def InsertNewSurfaceAt(self, number: int) -> Row:
        self.rows.insert(number, RefusingRow())
        return self.rows[number]


def test_a_value_zemax_did_not_take_stops_the_run():
    run = stand_in_run()
    run.oss.LDE = RefusingEditor()
    with pytest.raises(RuntimeError, match="inserted surface 3 reads back material"):
        inserted.insert_surfaces(run.zos, run.oss, PLAN)


def test_a_plan_that_is_not_clear_is_refused():
    assert math.isinf(inserted.inserted_rows(PLAN)[2]["radius_mm"])
    bad_surfaces = [
        [],
        [{"radius_mm": 5.0}],
        [{"thickness_mm": 1.0, "glass": "N-BK7"}],
    ]
    for surfaces in bad_surfaces:
        with pytest.raises(ValueError):
            inserted.inserted_rows(PLAN | {"surfaces": surfaces})
    run = stand_in_run()
    with pytest.raises(RuntimeError, match="image"):
        inserted.insert_surfaces(run.zos, run.oss, PLAN | {"after_surface": 3})


def test_a_value_of_the_wrong_type_is_refused_clearly():
    air = PLAN | {"surfaces": [{"thickness_mm": 1.0, "material": None}]}
    assert inserted.inserted_rows(air)[0]["material"] == ""
    for surface in (
        {"thickness_mm": 1.0, "radius_mm": "50"},
        {"thickness_mm": 1.0, "semi_diameter_mm": True},
        {"thickness_mm": 1.0, "material": 5},
    ):
        with pytest.raises(ValueError, match="inserted surface 1"):
            inserted.inserted_rows(PLAN | {"surfaces": [surface]})


def test_surface_numbers_of_the_file_move_back_behind_the_insertion():
    settings = {"inserted_surfaces": PLAN}
    assert inserted.renumbered([1, 2, 3], settings) == [1, 2, 6]
    assert inserted.renumbered([1, 2, 3], {}) == [1, 2, 3]
