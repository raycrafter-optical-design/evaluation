"""Taking one black box out of a file that holds two (raycrafter #628), with a stand-in for Zemax
that traces rays: each "box" is a thin lens and a length of air."""

from __future__ import annotations

import math
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluation_tools" / "blackbox"))

import box_groups  # noqa: E402
import sample_blackbox as sampling  # noqa: E402

GROUPS = [
    {"name": "input", "entrance_pupil_mm": 8.5, "fields_deg": [0, 1, 3], "air_behind_mm": 27.9},
    {"name": "output", "entrance_pupil_mm": 16.0, "fields_deg": [0, 4, 8], "air_behind_mm": 50.0},
]


class Surface:
    """A flat surface, or a thin lens (``focal_mm``) that calls itself a black box. ``sag_mm`` is
    where rays are reported in front of or behind the vertex, as on a curved surface."""

    def __init__(self, thickness=0.0, focal_mm=None, sag_mm=0.0):
        self.Thickness, self.focal_mm, self.sag_mm = thickness, focal_mm, sag_mm
        self.TypeName = "Black Box Lens" if focal_mm else "Standard"
        self.Comment, self.Material, self.Radius, self.SemiDiameter = "", "", math.inf, 10.0
        self.IsStop = False
        self.solve_is_fixed = False
        self.ThicknessCell = SimpleNamespace(MakeSolveFixed=self.fix)

    def fix(self):
        assert self.focal_mm is None, "a box's own thickness cannot be read or fixed"
        self.solve_is_fixed = True


def counted(name, count, **members):
    """An object with ``members`` and a property ``name`` that calls ``count`` when it is read."""
    return type("Counted", (SimpleNamespace,), {name: property(lambda _: count())})(**members)


class Operand:
    def __init__(self, kind):
        self.Type = kind

    def ChangeType(self, kind):
        self.Type = kind


class StandInZemax:
    """As much of ``probe_blackbox.Probe`` as ``isolate_group`` uses."""

    def __init__(self):
        self.surfaces = [
            Surface(math.inf), Surface(5.0), Surface(3.0), Surface(6.4), Surface(), Surface(),
            Surface(2.5, focal_mm=-33.0), Surface(), Surface(27.9, sag_mm=0.4),
            Surface(9.3, focal_mm=66.0), Surface(-0.125), Surface(3.0), Surface(5.0), Surface(),
        ]  # fmt: skip
        self.surfaces[5].IsStop = True
        self.configurations = 2
        self.operands = [Operand("WAVE"), Operand("THIC"), Operand("MOFF")]
        self.fields = [SimpleNamespace(X=0.0, Y=0.0)]
        fields = counted(
            "NumberOfFields",
            lambda: len(self.fields),
            SetFieldType=lambda kind: setattr(self, "field_type", kind),
            GetFieldType=lambda: "Angle",
            AddField=lambda x, y, weight: self.fields.append(SimpleNamespace(X=x, Y=y)),
            GetField=lambda number: self.fields[number - 1],
        )
        wave = SimpleNamespace(Wavelength=0.78, IsPrimary=True)
        self.aperture = SimpleNamespace(
            ApertureType="EntrancePupilDiameter", ApertureValue=8.5, AFocalImageSpace=False
        )
        lens_data = counted(
            "NumberOfSurfaces",
            lambda: len(self.surfaces),
            GetSurfaceAt=lambda index: self.surfaces[index],
            RemoveSurfaceAt=self.remove,
        )
        editor = counted(
            "NumberOfConfigurations",
            lambda: self.configurations,
            SetCurrentConfiguration=lambda number: None,
            MakeSingleConfiguration=lambda: setattr(self, "configurations", 1),
            NumberOfOperands=3,
            GetOperandAt=lambda number: self.operands[number - 1],
        )
        self.oss = SimpleNamespace(
            LDE=lens_data,
            MCE=editor,
            update_status=lambda: "Okay",
            SystemData=SimpleNamespace(
                Aperture=self.aperture,
                Fields=fields,
                RayAiming=SimpleNamespace(RayAiming="Off"),
                Wavelengths=SimpleNamespace(NumberOfWavelengths=1, GetWavelength=lambda n: wave),
            ),
        )
        kinds = SimpleNamespace(
            ZemaxApertureType=SimpleNamespace(EntrancePupilDiameter="EntrancePupilDiameter"),
            FieldType=SimpleNamespace(Angle="Angle"),
        )
        operand_types = SimpleNamespace(MultiConfigOperandType=SimpleNamespace(MOFF="MOFF"))
        editors = SimpleNamespace(MCE=operand_types)
        self.zos = SimpleNamespace(ZOSAPI=SimpleNamespace(SystemData=kinds, Editors=editors))

    def remove(self, index):
        self.surfaces[5 if len(self.surfaces) == 14 else index].IsStop = False  # it has moved
        self.surfaces.pop(index)

    def trace(self, rays, to_surface, wave, from_surface=None):
        radius = self.aperture.ApertureValue / 2
        results = []
        for ray in rays:
            if from_surface is None:
                x, y, z, slope_x, slope_y = radius * ray[2], radius * ray[3], 0.0, 0.0, 0.0
                first = 1
            else:
                x, y, z, slope_x, slope_y = *ray[:3], ray[3] / ray[5], ray[4] / ray[5]
                first = from_surface
            for index in range(first, to_surface + 1):
                surface = self.surfaces[index]
                if index > first:
                    along = self.surfaces[index - 1].Thickness - z + surface.sag_mm
                    x, y, z = x + along * slope_x, y + along * slope_y, surface.sag_mm
                if surface.focal_mm and not (from_surface == index):
                    slope_x -= x / surface.focal_mm
                    slope_y -= y / surface.focal_mm
            n = 1 / math.sqrt(1 + slope_x**2 + slope_y**2)
            results.append(
                {"error": 0, "x": x, "y": y, "z": z, "l": slope_x * n, "m": slope_y * n, "n": n}
            )
        return results


@pytest.mark.parametrize(("number", "focal_mm"), [(0, -33.0), (1, 66.0)])
def test_one_box_is_left_behind_a_stop_and_sends_the_same_rays(number, focal_mm):
    zemax = StandInZemax()

    done = box_groups.isolate_group(zemax, GROUPS, number)

    assert [surface.focal_mm for surface in zemax.surfaces] == [None, None, focal_mm, None, None]
    assert zemax.surfaces[1].IsStop and zemax.surfaces[1].Thickness == box_groups.STOP_TO_BOX_MM
    assert zemax.surfaces[3].Thickness == GROUPS[number]["air_behind_mm"]
    assert zemax.aperture.ApertureValue == GROUPS[number]["entrance_pupil_mm"]
    assert [field.Y for field in zemax.fields] == GROUPS[number]["fields_deg"]
    assert zemax.configurations == 1 and {o.Type for o in zemax.operands} == {"MOFF"}
    assert done["surface_in_file"] == (6, 9)[number] and done["largest_difference"] < 1e-12


def test_a_box_that_no_longer_sends_the_same_rays_is_refused():
    zemax = StandInZemax()
    output_box = zemax.surfaces[9]

    def remove_and_change(index):
        zemax.remove(index)
        output_box.focal_mm = 66.001

    zemax.oss.LDE.RemoveSurfaceAt = remove_and_change
    with pytest.raises(RuntimeError, match="sends rays elsewhere"):
        box_groups.isolate_group(zemax, GROUPS, 1)


def test_a_file_with_another_number_of_boxes_is_refused():
    with pytest.raises(RuntimeError, match="black boxes on surfaces"):
        box_groups.isolate_group(StandInZemax(), GROUPS[:1], 0)


def test_each_group_is_a_lens_of_its_own_name():
    settings = {"box_groups": GROUPS}
    assert box_groups.lens_names("GBE02-B", settings) == ["GBE02-B_input", "GBE02-B_output"]
    assert box_groups.group_of("GBE02-B", settings, "GBE02-B_output") == 1
    assert box_groups.lens_names("SL50-2P2", {}) == ["SL50-2P2"]
    assert box_groups.group_of("SL50-2P2", {}, "SL50-2P2") is None


@pytest.mark.parametrize("group", ["input", "output"])
def test_the_expanders_groups_are_sampled_over_its_coating_and_both_of_its_files_wavelengths(group):
    wavelengths = sampling.range_wavelengths(f"GBE02-B_{group}", [0.78])
    assert {0.6328, 0.78, 0.98, 1.064} <= set(wavelengths)
    assert wavelengths[0] == pytest.approx(0.62) and wavelengths[-1] == pytest.approx(1.07)
    assert 12 <= len(wavelengths) <= sampling.ZEMAX_MOST_WAVELENGTHS
    assert max(b - a for a, b in zip(wavelengths, wavelengths[1:])) < 0.08  # um
