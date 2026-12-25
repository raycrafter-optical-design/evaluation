"""The Relative Illumination step of evaluation #194 (``zemax_relative_illumination.py``), without
Zemax: its settings, and the step run against a small model of OpticStudio's analysis window."""

import json
from types import SimpleNamespace

import pytest

from evaluation_tools.from_zemax import make_zemax_reference as reference
from evaluation_tools.from_zemax import zemax_relative_illumination as step
from evaluation_tools.from_zemax import zemax_settings
from evaluation_tools.from_zemax.zemax_settings import (
    RELATIVE_ILLUMINATION,
    find_design,
    relative_illumination_plan,
)

RECORD = f"{RELATIVE_ILLUMINATION}/{RELATIVE_ILLUMINATION}_run.json"


def test_the_plan_is_checked():
    good = {"ray_densities": [50, 200], "field_density": 49, "reason": "why"}
    plan = relative_illumination_plan({RELATIVE_ILLUMINATION: good})
    assert plan == {"ray_densities": [50, 200], "field_density": 49}
    for bad in ({"ray_densities": []}, {"ray_densities": [0]}, {"field_density": 1.5}):
        with pytest.raises(SystemExit, match="relative_illumination"):
            relative_illumination_plan({RELATIVE_ILLUMINATION: {**good, **bad}})


def test_the_step_is_added_to_a_run_and_does_not_make_a_design_pending(tmp_path):
    assert RELATIVE_ILLUMINATION in zemax_settings.ADDED_STEPS
    assert set(reference.ADDED_STEP_FUNCTIONS) == set(zemax_settings.ADDED_STEPS)
    settings = {"zmx": "a.zmx", "sampling": {}}
    output = tmp_path / "Zemax_reference_output"
    output.mkdir()
    (output / "run.json").write_text(json.dumps({"settings": settings}))
    asked = {**settings, RELATIVE_ILLUMINATION: {"ray_densities": [50], "field_density": 9}}
    (tmp_path / "zemax_analyses.json").write_text(json.dumps(asked))
    assert zemax_settings.pending_reason(tmp_path) is None


@pytest.mark.parametrize("design", ["cousa_with_paraxial_scan_engine", "FTH100-1064"])
def test_the_designs_ask_for_it(design):
    path = find_design(design) / "zemax_analyses.json"
    settings = json.loads(path.read_text(encoding="utf-8"))
    assert relative_illumination_plan(settings)["ray_densities"][0] == 50  # known to run


class FakeSettings:
    """An analysis's settings; ``RayDensity`` above ``largest`` is cut to it, or raises an error
    (``refuses``)."""

    def __init__(self, largest, refuses=False):
        self.largest = largest
        self.refuses = refuses
        self.density = 10
        self.FieldDensity = 10
        self.UsePolarization = True
        self.RemoveVignettingFactors = True
        self.LogScale = False
        self.ScanType = "Plus_Y"
        self.wavelength = None
        self.Wavelength = SimpleNamespace(SetWavelengthNumber=self.set_wavelength)

    def set_wavelength(self, number):
        self.wavelength = number

    @property
    def RayDensity(self):
        return self.density

    @RayDensity.setter
    def RayDensity(self, value):
        if self.refuses and value > self.largest:
            raise ValueError("value is out of range")
        self.density = min(value, self.largest)


def fake_run(tmp_path, monkeypatch, largest=1000, series=1, refuses=False):
    """A ``Run`` whose OpticStudio gives one curve; the windows opened are in ``run.windows``."""
    monkeypatch.setattr(step, "require_okay", lambda run, name: None)
    monkeypatch.setattr(step, "write_text", lambda run, relative, results: run.path(relative))
    monkeypatch.setattr(step, "write_curves", lambda run, relative, results: None)
    windows = []

    def new_analysis(kind):
        assert kind == "RelativeIllumination"
        settings = FakeSettings(largest, refuses)
        results = SimpleNamespace(NumberOfMessages=0, NumberOfDataSeries=series)
        window = SimpleNamespace(
            settings=settings,
            closed=False,
            GetSettings=lambda: settings,
            ApplyAndWaitForCompletion=lambda: None,
            GetResults=lambda: results,
        )
        window.Close = lambda: setattr(window, "closed", True)
        windows.append(window)
        return window

    oss = SimpleNamespace(
        Analyses=SimpleNamespace(New_Analysis_SettingsFirst=new_analysis),
        update_status=lambda: "Okay",
    )
    kinds = SimpleNamespace(RelativeIllumination="RelativeIllumination")
    zos = SimpleNamespace(ZOSAPI=SimpleNamespace(Analysis=SimpleNamespace(AnalysisIDM=kinds)))
    settings = {
        "sampling": {"wavelength": 2},
        RELATIVE_ILLUMINATION: {"ray_densities": [50, 200], "field_density": 49},
    }
    run = reference.Run(zos, oss, tmp_path, settings)
    run.windows = windows
    return run


def record_of(tmp_path):
    return json.loads((tmp_path / RECORD).read_text(encoding="utf-8"))


def test_each_density_is_an_analysis_with_its_settings_read_back(tmp_path, monkeypatch):
    run = fake_run(tmp_path, monkeypatch)
    step.do_relative_illumination(run)
    assert run.failed == [] and all(window.closed for window in run.windows)
    assert [window.settings.wavelength for window in run.windows] == [2, 2]
    record = record_of(tmp_path)
    assert record["status"] == "Okay" and record["failed"] == []
    held = {"RayDensity": 200, "FieldDensity": 49, "UsePolarization": False}
    assert record["per_density"]["200"]["held"] == held
    assert record["per_density"]["200"]["zemax_defaults"]["RemoveVignettingFactors"] is True


def test_a_density_zemax_does_not_hold_fails_alone(tmp_path, monkeypatch):
    run = fake_run(tmp_path, monkeypatch, largest=100)
    step.do_relative_illumination(run)
    assert run.failed == ["relative_illumination/ray_density_200"]
    record = record_of(tmp_path)
    assert record["per_density"]["200"]["held"]["RayDensity"] == 100
    assert record["per_density"]["50"]["data_series"] == 1


def test_a_density_zemax_refuses_with_an_error_fails_alone_and_is_explained(tmp_path, monkeypatch):
    run = fake_run(tmp_path, monkeypatch, largest=100, refuses=True)
    step.do_relative_illumination(run)
    assert run.failed == ["relative_illumination/ray_density_200"]
    assert all(window.closed for window in run.windows)
    record = record_of(tmp_path)
    assert record["per_density"]["200"] == {"error": "value is out of range"}
    assert record["per_density"]["50"]["data_series"] == 1


def test_an_analysis_without_a_curve_is_a_failure(tmp_path, monkeypatch):
    run = fake_run(tmp_path, monkeypatch, series=0)
    step.do_relative_illumination(run)
    assert len(run.failed) == 2


def test_an_invalid_system_stops_the_step_and_is_recorded(tmp_path, monkeypatch):
    run = fake_run(tmp_path, monkeypatch)

    def refuse(run, name):
        raise RuntimeError(f"{name}: Zemax says the system is not valid")

    monkeypatch.setattr(step, "require_okay", refuse)
    with pytest.raises(RuntimeError, match="not valid"):
        step.do_relative_illumination(run)
    assert run.windows == [] and "not valid" in record_of(tmp_path)["failed"][0]
