"""The probe step: several exports of one design traced (no Zemax: the trace is faked)."""

import json
from pathlib import Path

from evaluation_tools.from_zemax import zemax_probe, zemax_settings

DESIGN = Path(__file__).resolve().parents[2] / "designs/from_raycrafter/parabolic_scan_engine"


class FakeRun:
    def __init__(self) -> None:
        self.written: dict[str, list] = {}

    def attempt(self, step, function):
        return function()

    def write_csv(self, relative, rows):
        self.written[relative] = rows


def test_the_probe_reports_the_chief_ray_and_the_rays_stopped(monkeypatch) -> None:
    def fake_trace(run, hx, hy, surface):
        ray = {"X": 0.0, "Y": 100.0, "ErrorCode": 0, "vignetteCode": 0}
        return [ray, {**ray, "vignetteCode": 8}, {**ray, "ErrorCode": 1}]

    monkeypatch.setattr(zemax_probe, "trace_pupil", fake_trace)
    run, opened = FakeRun(), []

    zemax_probe.do_probe(run, {"files": ["a.zmx"], "surfaces": [8]}, DESIGN, opened.append)

    assert opened == [DESIGN / "a.zmx"]
    assert run.written["probe/probe.csv"] == [
        {
            "file": "a.zmx",
            "surface": 8,
            "chief_x_mm": 0.0,
            "chief_y_mm": 100.0,
            "rays": 3,
            "rays_stopped": 2,
        }
    ]


def test_the_scan_engines_probe_files_are_there_and_do_not_make_it_pending() -> None:
    settings = json.loads((DESIGN / "zemax_analyses.json").read_text(encoding="utf-8"))

    assert all((DESIGN / name).is_file() for name in settings["probe"]["files"])
    assert zemax_settings.PROBE in zemax_settings.ADDED_STEPS
    # An added step, run with --only probe: it does not make the design pending.
    assert zemax_settings.pending_reason(DESIGN) is None


class FakeCell:
    def __init__(self, header: str, value: str) -> None:
        self.Header, self.Value = header, value


class FakeSurface:
    def __init__(self) -> None:
        self.TypeName, self.Radius, self.Conic = "Standard", -100.0, -1.0
        self.changed_to = None

    def GetSurfaceTypeSettings(self, surface_type):
        return surface_type

    def ChangeType(self, settings) -> None:
        self.changed_to, self.TypeName = settings, "Off-Axis Conic Freeform"

    def GetSurfaceCell(self, column):
        return FakeCell("Off-Axis Y" if column == "Par1" else "", "100")


class FakeZemaxRun(FakeRun):
    def __init__(self, tmp_path: Path) -> None:
        super().__init__()
        surface_types = type(
            "SurfaceType", (), {"Standard": "Standard", "OffAxisConicFreeform": "OACF"}
        )
        columns = type("SurfaceColumn", (), {f"Par{n}": f"Par{n}" for n in range(26)})
        lde = type("LDE", (), {"SurfaceType": surface_types, "SurfaceColumn": columns})
        self.zos = type(
            "Zos", (), {"ZOSAPI": type("Api", (), {"Editors": type("Ed", (), {"LDE": lde})})}
        )
        self.surface = FakeSurface()
        self.saved: list[Path] = []
        self.oss = type(
            "Oss",
            (),
            {
                "LDE": type("Editor", (), {"GetSurfaceAt": lambda _self, n: self.surface})(),
                "save_as": lambda _self, path: self.saved.append(path),
            },
        )()
        self.tmp_path = tmp_path

    def path(self, relative: str) -> Path:
        return self.tmp_path / relative


def test_the_probe_converts_a_surface_saves_and_traces_it(monkeypatch, tmp_path) -> None:
    def fake_trace(run, hx, hy, surface):
        return [{"X": 0.0, "Y": -100.0, "ErrorCode": 0, "vignetteCode": 0}]

    monkeypatch.setattr(zemax_probe, "trace_pupil", fake_trace)
    run, opened = FakeZemaxRun(tmp_path), []
    plan = {
        "files": [],
        "surfaces": [9],
        "convert": {"file": "a.zmx", "surface": 9, "type": "OffAxis"},
    }

    zemax_probe.do_probe(run, plan, DESIGN, opened.append)

    assert opened == [DESIGN / "a.zmx"]
    assert run.surface.changed_to == "OACF"
    assert run.saved == [(tmp_path / "probe/converted.zmx").resolve()]
    assert run.written["probe/probe.csv"][0]["file"] == "converted a.zmx"
    assert run.written["probe/probe.csv"][0]["rays_stopped"] == 0
