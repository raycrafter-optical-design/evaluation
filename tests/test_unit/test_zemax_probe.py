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
    # Pending only while its export has had no Zemax run, never because of the probe step.
    assert zemax_settings.pending_reason(DESIGN) in (None, "no run yet")
