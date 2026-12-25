"""The one command for the Zemax PC: which steps it finds waiting, in which order, and that a
step that fails does not stop the others. No Zemax."""

from __future__ import annotations

import io
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from evaluation_tools.blackbox.sampling_domain import sampling_request
from evaluation_tools.from_zemax import (
    make_zemax_reference,
    run_zemax_session,
    zemax_rays,
    zemax_wide_fields,
)
from evaluation_tools.from_zemax.run_zemax_session import Step, waiting_steps
from evaluation_tools.from_zemax.zemax_settings import pending_reason
from evaluation_tools.from_zemax.zemax_wide_fields import launch_problem, wide_field_points

WIDE = {"zar": "vendor/box.zar", "wide_fields": {"fields": [[0, 16], [10.15, 10]]}}


def write_json(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content))


def write_samples(folder: Path, request: dict) -> None:
    write_json(folder / "info.json", {"sampling_request": request})
    (folder / "samples.npz").write_bytes(b"")


@pytest.fixture
def folders(tmp_path):
    """Two boxes already run and drawn (one with samples of the old domain), and an ordinary
    design never run."""
    boxes, ordinary, files = tmp_path / "blackbox", tmp_path / "from_zemax", tmp_path / "files"
    for name in ("SL50-2P2", "FTH100-1064"):
        design = boxes / name
        write_json(design / "design.json", {})
        write_json(design / "zemax_analyses.json", WIDE if name == "SL50-2P2" else {"zar": "f"})
        write_json(design / "Zemax_reference_output" / "run.json", {"settings": {}})
        write_json(files / "probe_output" / name / "probe.json", {})
    write_json(boxes / "SL50-2P2" / "Zemax_reference_output" / "run.json", {"settings": WIDE})
    write_json(
        boxes / "FTH100-1064" / "Zemax_reference_output" / "run.json", {"settings": {"zar": "f"}}
    )
    write_json(boxes / "SL50-2P2" / "Zemax_layouts" / "layouts.json", {"views_saved": ["a"]})
    write_json(boxes / "FTH100-1064" / "Zemax_layouts" / "layouts.json", {"views_saved": []})
    write_json(ordinary / "new_design" / "zemax_analyses.json", {"zmx": "a.zmx"})
    write_samples(files / "samples_range" / "SL50-2P2", {"field_at_least_deg": 13.8})
    return boxes, ordinary, files


def planned(folders) -> list[str]:
    boxes, ordinary, files = folders
    asked = {"SL50-2P2": ("samples_range",), "FTH100-1064": ()}
    return [
        " ".join(step.arguments) for step in waiting_steps(asked, files, boxes, [ordinary, boxes])
    ]


def test_what_is_waiting_is_found_and_the_boxes_come_first(folders):
    assert planned(folders) == [
        "sample_blackbox.py --design SL50-2P2 --range",
        "make_zemax_reference.py SL50-2P2 --only wide_fields",
        "save_zemax_layouts.py FTH100-1064",
        "make_zemax_reference.py --pending",  # new_design: nothing had to be added to the script
    ]


def test_what_has_been_done_is_not_done_again(folders):
    boxes, ordinary, files = folders
    write_samples(files / "samples_range" / "SL50-2P2", sampling_request("SL50-2P2"))
    (boxes / "SL50-2P2" / "Zemax_reference_output" / "wide_fields").mkdir()
    write_json(boxes / "FTH100-1064" / "Zemax_layouts" / "layouts.json", {"views_saved": ["b"]})
    write_json(ordinary / "new_design" / "Zemax_reference_output" / "run.json", {})
    assert planned(folders) == []


def test_samples_that_failed_or_lack_a_band_are_still_waiting(folders):
    folder = folders[2] / "samples_range" / "SL50-2P2"
    request = sampling_request("SL50-2P2")
    write_json(folder / "info.json", {"sampling_request": request, "failed": "Traceback"})
    assert planned(folders)[0].startswith("sample_blackbox.py")
    write_samples(folder / "infrared", request)
    write_samples(folder / "visible", {"field_at_least_deg": 7.0})
    assert planned(folders)[0].startswith("sample_blackbox.py")
    write_samples(folder / "visible", request)
    assert not planned(folders)[0].startswith("sample_blackbox.py")


def test_a_box_never_probed_is_probed_first(folders):
    (folders[2] / "probe_output" / "SL50-2P2" / "probe.json").unlink()
    assert planned(folders)[0] == "probe_blackbox.py --design SL50-2P2"
    # The first boxes were probed under their archives' names
    write_json(folders[2] / "probe_output" / "box" / "probe.json", {})
    assert planned(folders)[0].startswith("sample_blackbox.py")


def test_a_step_that_fails_is_reported_and_leaves_the_next_to_run(tmp_path, monkeypatch):
    monkeypatch.setattr(Step, "command", property(lambda self: [sys.executable, *self.arguments]))
    log = io.StringIO()
    bad = Step(tmp_path, ["-c", "print('some output'); raise SystemExit(1)"], "")
    assert run_zemax_session.run_step(bad, log) is False
    assert run_zemax_session.run_step(Step(tmp_path, ["-c", "print('fine')"], ""), log) is True
    assert "some output" in log.getvalue() and "FAILED after" in log.getvalue()


def test_every_box_of_the_session_is_a_design_with_wide_fields_that_can_be_read():
    for name, sets in run_zemax_session.BOXES.items():
        design = run_zemax_session.BLACK_BOX_DESIGNS / name
        if sets:
            assert wide_field_points(run_zemax_session.settings_of(design))
        # Asking for them replaces nothing of the run that exists
        assert "wide_fields" not in (pending_reason(design) or "")


def test_a_wide_field_zemax_launches_elsewhere_is_refused():
    chief = {"ErrorCode": 0, "L": 0.0, "M": 0.0, "N": 1.0}
    assert launch_problem(chief, 0.0, 0.0) is None
    assert "asked for (10.15, 0)" in launch_problem(chief, 10.15, 0.0)
    assert "does not reach" in launch_problem(chief | {"ErrorCode": 2}, 0.0, 0.0)
    with pytest.raises(SystemExit, match="pairs"):
        wide_field_points({"wide_fields": {"fields": [16]}})


def test_the_wide_fields_step_records_each_field_and_zemax_s_codes(monkeypatch):
    def trace(run, hx, hy, surface, wavelength=None, pupil=None, opd_mode=None):
        x, y = (math.tan(math.radians(11.5 * h)) for h in (hx, hy))
        n = 1 / math.sqrt(1 + x * x + y * y)
        chief = {"L": x * n, "M": y * n, "N": n, "ErrorCode": 0, "vignetteCode": 0}
        return [chief] if surface == 1 else [chief, chief | {"ErrorCode": 6}]

    monkeypatch.setattr(zemax_rays, "trace_pupil", trace)
    monkeypatch.setattr(make_zemax_reference, "trace_pupil", trace)
    monkeypatch.setattr(make_zemax_reference, "beam_numbers", lambda run, hx, hy: {"hx": hx})
    written = {}
    run = SimpleNamespace(
        settings=WIDE,
        oss=SimpleNamespace(update_status=lambda: ""),
        attempt=lambda step, function: function(),
        write_csv=written.__setitem__,
        write_json=written.__setitem__,
    )
    system = {"field_type": "Angle", "fields": [{"x": 0.0, "y": 0.0}, {"x": 0.0, "y": 11.5}]}

    zemax_wide_fields.do_wide_fields(run, system, make_zemax_reference.trace_extra_fields)

    numbers = written["wide_fields/extra_fields.csv"]
    assert [(row["field_x_deg"], row["field_y_deg"]) for row in numbers] == [(0, 16), (10.15, 10)]
    fields = written["wide_fields/wide_fields_run.json"]["fields"]
    assert fields[1]["rays_by_code"] == {
        "error 0, vignetting 0": 1,
        "error 6, vignetting 0": 1,
    }


def test_only_the_steps_of_the_designs_named_are_done(monkeypatch):
    folder = Path("tools")
    steps = [
        Step(folder, ["sample_blackbox.py", "--design", "SL50-2P2"], "samples"),
        Step(folder, ["make_zemax_reference.py", "--pending"], "first, second"),
        Step(folder, ["make_zemax_reference.py", "third", "--only", "pop"], "none"),
    ]
    monkeypatch.setattr(run_zemax_session, "find_design", lambda name: Path(name))
    assert run_zemax_session.steps_of(steps, []) == steps
    chosen = run_zemax_session.steps_of(steps, ["second", "third"])
    assert [step.arguments for step in chosen] == [
        ["make_zemax_reference.py", "second"],
        ["make_zemax_reference.py", "third", "--only", "pop"],
    ]
    assert run_zemax_session.steps_of(steps, ["fourth"]) == []


def test_a_misspelt_design_is_refused():
    with pytest.raises(SystemExit):
        run_zemax_session.steps_of([], ["send_light_bakc"])
