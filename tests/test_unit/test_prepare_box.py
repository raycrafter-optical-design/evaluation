"""The preparation of a black-box file for sampling, with a stand-in for Zemax."""

import math
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluation_tools" / "blackbox"))

import prepare_box  # noqa: E402


def surface(number: int, thickness: float, is_stop: bool = False, kind: str = "Standard") -> dict:
    return {"surface": number, "thickness": thickness, "is_stop": is_stop, "type": kind}


def test_a_file_with_its_stop_on_surface_one_is_left_alone(monkeypatch):
    rows = [surface(0, 0.0), surface(1, 12.0, is_stop=True), surface(2, 5.0, kind="BlackBox")]
    monkeypatch.setattr(prepare_box, "read_surfaces", lambda probe: rows)

    assert prepare_box.unfold_before_box(SimpleNamespace()) is None


def test_unfolding_keeps_the_path_length_from_stop_to_box(monkeypatch):
    # Object, a dummy, the stop, two mirrors (the second leg runs backwards), the box, image
    rows = [
        surface(0, math.inf),
        surface(1, 0.0),
        surface(2, 12.0, is_stop=True),
        surface(3, -20.0),
        surface(4, 7.0),
        surface(5, 50.0, kind="BlackBox"),
        surface(6, 0.0),
    ]
    stop_cell = SimpleNamespace(Thickness=12.0, ThicknessCell=SimpleNamespace(MakeSolveFixed=list))
    removed = []

    def remove(index):
        removed.append(index)
        del rows[index]
        for number, row in enumerate(rows):  # as Zemax renumbers its surfaces
            row["surface"] = number

    editor = SimpleNamespace(RemoveSurfaceAt=remove, GetSurfaceAt=lambda index: stop_cell)
    probe = SimpleNamespace(
        oss=SimpleNamespace(
            LDE=editor, MCE=SimpleNamespace(NumberOfConfigurations=1), update_status=lambda: "Okay"
        ),
        trace=lambda rays, to_surface, wave: [{"error": 0, "x": 1, "y": 2, "l": 0, "m": 0}] * 4,
    )
    monkeypatch.setattr(prepare_box, "read_surfaces", lambda probe: rows)
    monkeypatch.setattr(prepare_box, "read_settings", lambda probe: {"primary_wavelength": 1})

    done = prepare_box.unfold_before_box(probe)

    assert removed == [4, 3, 1]
    assert stop_cell.Thickness == pytest.approx(39.0)
    assert done["surfaces_removed"] == 3


def test_image_height_fields_become_the_chief_rays_angles(monkeypatch):
    held = [SimpleNamespace(X=0.0, Y=0.0), SimpleNamespace(X=0.0, Y=10.0)]
    state = {"field_type": "RealImageHeight"}

    def settings(probe):
        return {
            "field_type": state["field_type"],
            "primary_wavelength": 1,
            "fields": [{"x": field.X, "y": field.Y} for field in held],
        }

    def trace(rays, to_surface, wave):
        # A positive image height is reached by a ray going down, at 3 deg for the outer field
        angles = [math.radians(-3.0 * hy) for _, hy, _, _ in rays]
        return [{"error": 0, "m": math.sin(a), "n": math.cos(a)} for a in angles]

    fields = SimpleNamespace(
        SetFieldType=lambda kind: state.update(field_type=kind),
        GetField=lambda number: held[number - 1],
    )
    probe = SimpleNamespace(
        trace=trace,
        oss=SimpleNamespace(
            SystemData=SimpleNamespace(Fields=fields), update_status=lambda: "Okay"
        ),
        zos=SimpleNamespace(
            ZOSAPI=SimpleNamespace(
                SystemData=SimpleNamespace(FieldType=SimpleNamespace(Angle="Angle"))
            )
        ),
    )
    monkeypatch.setattr(prepare_box, "read_settings", settings)

    assert prepare_box.fields_as_angles(probe) == pytest.approx([0.0, 3.0])
    assert [field.Y for field in held] == pytest.approx([0.0, 3.0])
