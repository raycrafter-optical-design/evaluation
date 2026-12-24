"""The check of a bench with vendors' black boxes spliced in (``zemax_box_check``): that Zemax
holds a black-box surface for every box, and says the loaded system is valid. With fake
OpticStudio objects: nothing here has been run in Zemax."""

import pytest

from evaluation_tools.from_zemax import zemax_box_check, zemax_variants

BOXES = {"Thorlabs SL50-2P2": "../../blackbox/SL50-2P2", "Pacific Optica Cousa": "../x"}


class FakeOss:
    def __init__(self, status=""):
        self.status = status

    def update_status(self):
        return self.status


class FakeRun:
    def __init__(self, status=""):
        self.oss = FakeOss(status)
        self.settings = {"black_box_files": BOXES}
        self.warnings = []
        self.failed = []

    def warn(self, message):
        self.warnings.append(message)

    def attempt(self, step, function):
        try:
            return function()
        except Exception:  # noqa: BLE001  (as Run.attempt: the step fails, the run goes on)
            self.failed.append(step)
            return None


def system_with(*types):
    return {
        "surfaces": [
            {"surface": number, "type": kind, "comment": f"box {number}"}
            for number, kind in enumerate(types)
        ]
    }


def rays_reaching_the_image(monkeypatch, codes=(0, 0, 0, 0, 0)):
    def fake_trace(run, hx, hy, surface, wavelength=None, pupil=None, opd_mode=None):
        return [{"px": 0, "py": 0, "ErrorCode": code} for code in codes]

    monkeypatch.setattr(zemax_variants, "trace_pupil", fake_trace)


def test_one_black_box_surface_for_each_box_and_a_valid_system_is_silent(monkeypatch):
    rays_reaching_the_image(monkeypatch)
    run = FakeRun()
    system = system_with("Standard", "Black Box Lens", "Standard", "Black Box Lens")
    zemax_box_check.check_boxes_read(run, system, "as_exported")
    assert run.warnings == [] and run.failed == []


def test_a_box_zemax_did_not_read_is_a_warning_naming_the_surfaces_it_has(monkeypatch):
    rays_reaching_the_image(monkeypatch)
    run = FakeRun()
    zemax_box_check.check_boxes_read(run, system_with("Standard", "Black Box Lens"), "as_exported")
    (warning,) = run.warnings
    assert "1 black-box surfaces" in warning and "2 boxes" in warning
    assert "Thorlabs SL50-2P2" in warning and "Pacific Optica Cousa" in warning


def test_a_system_zemax_calls_invalid_fails_the_step_but_not_the_run(monkeypatch):
    rays_reaching_the_image(monkeypatch)
    run = FakeRun(status="Surface 17: the black box file was not found")
    system = system_with("Black Box Lens", "Black Box Lens")
    zemax_box_check.check_boxes_read(run, system, "as_exported")
    assert run.failed == ["as_exported black boxes: status and check rays"]


def test_a_ray_that_does_not_reach_the_image_fails_the_step(monkeypatch):
    rays_reaching_the_image(monkeypatch, codes=(0, 0, 5, 0, 0))
    run = FakeRun()
    zemax_box_check.check_boxes_read(
        run, system_with("Black Box Lens", "Black Box Lens"), "as_exported"
    )
    assert run.failed and run.warnings == []


@pytest.mark.parametrize("kind", ["Standard", "Coordinate Break"])
def test_only_black_box_surfaces_are_counted(kind):
    assert zemax_box_check.black_box_surfaces(system_with(kind, "Black Box Lens")) == [
        {"surface": 1, "type": "Black Box Lens", "comment": "box 1"}
    ]
