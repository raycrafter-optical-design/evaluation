"""A replaced Zemax run is removed only when git has every file of it."""

import json
import subprocess

import pytest

from evaluation_tools import replaced_runs
from evaluation_tools.from_zemax import make_zemax_reference as reference
from evaluation_tools.from_zemax import zemax_settings
from evaluation_tools.reference_guard import (
    reference_problems,
    replaced_by_a_new_run,
    staged_changes,
)

OUTPUT = zemax_settings.OUTPUT_FOLDER


def git(repo, *arguments):
    subprocess.run(["git", *arguments], cwd=repo, check=True, capture_output=True)


def write_run(output, date, spot):
    (output / "image_simulation").mkdir(parents=True, exist_ok=True)
    (output / "run.json").write_text(json.dumps({"date": date, "time": "10:00"}))
    (output / "spot.txt").write_text(spot * 20)
    (output / "image_simulation" / "image_simulation_run.json").write_text(
        json.dumps({"date": date, "image": spot})
    )
    (output / "image_simulation" / "image.txt").write_text(f"image {spot}" * 20)


@pytest.fixture
def design(tmp_path):
    """A design with a committed run, in a repository of its own."""
    design = tmp_path / "designs" / "from_zemax" / "a_design"
    write_run(design / OUTPUT, "2026-12-03", "old\n")
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "first run")
    return design


def test_a_committed_run_that_was_set_aside_is_removed(design):
    aside = zemax_settings.set_old_run_aside(design)
    assert replaced_runs.remove_if_in_git(aside)
    assert not (design / "superseded").exists()


def test_windows_line_endings_are_not_a_change(design):
    git(design, "config", "core.autocrlf", "true")
    for path in (design / OUTPUT).glob("*.txt"):
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert replaced_runs.remove_if_in_git(zemax_settings.set_old_run_aside(design))


@pytest.mark.parametrize("change", ["edited", "untracked", "staged", "ignored"])
def test_a_run_that_git_does_not_have_whole_stays(design, change):
    output = design / OUTPUT
    if change == "edited":
        (output / "spot.txt").write_text("a newer number")
    else:
        (output / "new.txt").write_text("a file of no commit")
    if change == "staged":
        git(design, "add", ".")
    if change == "ignored":
        (design / ".gitignore").write_text("new.txt\n")
    aside = zemax_settings.set_old_run_aside(design)
    assert not replaced_runs.remove_if_in_git(aside)
    assert (aside / OUTPUT / "spot.txt").exists() and (aside / OUTPUT / "run.json").exists()


@pytest.mark.parametrize("error", [FileNotFoundError, subprocess.TimeoutExpired("git", 1)])
def test_a_run_stays_if_git_cannot_be_asked(design, monkeypatch, error):
    aside = zemax_settings.set_old_run_aside(design)

    def no_git(*_arguments, **_options):
        raise error

    monkeypatch.setattr(replaced_runs.subprocess, "run", no_git)
    assert not replaced_runs.remove_if_in_git(aside)
    assert (aside / OUTPUT / "run.json").exists()


def test_a_run_outside_any_repository_stays(tmp_path):
    write_run(tmp_path / OUTPUT, "2026-12-03", "old\n")
    aside = zemax_settings.set_old_run_aside(tmp_path)
    assert not replaced_runs.remove_if_in_git(aside)
    assert (aside / OUTPUT / "run.json").exists()


def test_a_run_with_a_reason_to_keep_it_stays(design):
    aside = zemax_settings.set_old_run_aside(design)
    write_run(design / OUTPUT, "2026-12-05", "new\n")
    assert replaced_runs.replaced_runs(design) == [aside]
    (aside / replaced_runs.WHY_KEPT).write_text("A test reads it.\n")
    git(design, "add", ".")
    git(design, "commit", "-q", "-m", "kept")
    assert replaced_runs.replaced_runs(design) == []
    assert not replaced_runs.remove_if_in_git(aside)


def test_an_old_export_stays_until_the_new_run_is_compared(tmp_path):
    design = tmp_path / "from_raycrafter" / "a_design"
    old = design / "superseded" / "abc_def"
    write_run(old / OUTPUT, "2026-12-03", "old\n")
    assert replaced_runs.replaced_runs(design) == []  # waits for Zemax
    write_run(design / OUTPUT, "2026-12-05", "new\n")
    assert replaced_runs.replaced_runs(design) == []  # waits for its comparison
    (design / "raycrafter_analysis").mkdir()
    (design / "raycrafter_analysis" / "zemax_comparison.json").write_text("{}")
    assert replaced_runs.replaced_runs(design) == [old]


def test_the_zemax_script_replaces_a_committed_step_and_keeps_another(design, monkeypatch):
    """``--only``: the first new output replaces the committed one; the second is set aside, as
    the first new one is in no commit."""
    monkeypatch.setattr(reference, "software_versions", lambda zos: {})

    class Opened:
        def __enter__(self):
            return design / "a.zmx", None

        def __exit__(self, *_error):
            return False

    monkeypatch.setattr(reference, "opened_lens_file", lambda *_arguments: Opened())
    monkeypatch.setattr(reference, "wavelength_number", lambda sampling: 1)
    settings = {"sampling": {}, "image_simulation": {}}
    texts = iter(["second", "third"])

    def step(run, _source):
        run.write_json("image_simulation/image_simulation_run.json", {"image": next(texts)})

    monkeypatch.setitem(reference.ADDED_STEP_FUNCTIONS, "image_simulation", step)
    record = design / OUTPUT / "image_simulation" / "image_simulation_run.json"

    assert reference.run_only(None, None, design, settings, "image_simulation") == 0
    assert json.loads(record.read_text())["image"] == "second"
    assert not (design / "superseded").exists()

    reference.run_only(None, None, design, settings, "image_simulation")
    assert json.loads(record.read_text())["image"] == "third"
    (kept,) = (design / "superseded").rglob("image_simulation_run.json")
    assert json.loads(kept.read_text())["image"] == "second"


# ------------------------------------------------------------------ the pre-commit hook ---
def refused(design):
    repo = design.parents[2]
    git(repo, "add", "-A")
    changes = staged_changes(repo)
    return reference_problems(changes, replaced_by_a_new_run(repo, changes))


def test_the_guard_allows_a_whole_new_run_over_an_old_one(design):
    (design / OUTPUT / "image_simulation" / "image.txt").unlink()
    write_run(design / OUTPUT, "2026-12-05", "new\n")
    assert refused(design) == []


def test_the_guard_refuses_an_edit_or_a_deletion_without_a_new_run(design):
    (design / OUTPUT / "spot.txt").write_text("a better number\n")
    (design / OUTPUT / "image_simulation" / "image.txt").unlink()
    path = f"designs/from_zemax/a_design/{OUTPUT}"
    assert refused(design) == [
        f"deleted: {path}/image_simulation/image.txt",
        f"modified: {path}/spot.txt",
    ]


def test_the_guard_refuses_a_record_edited_but_for_its_date_and_a_whole_run_deleted(design):
    record = design / OUTPUT / "run.json"
    record.write_text(json.dumps({"date": "2026-12-03", "time": "10:00", "warnings": []}))
    assert len(refused(design)) == 1
    git(design, "rm", "-r", "-q", "-f", OUTPUT)
    assert len(refused(design)) == 4


def test_the_guard_allows_only_the_folder_of_a_step_run_again(design):
    step = design / OUTPUT / "image_simulation"
    (step / "image_simulation_run.json").write_text(json.dumps({"date": "2026-12-05"}))
    (step / "image.txt").write_text("a new image")
    assert refused(design) == []
    (design / OUTPUT / "spot.txt").write_text("a better number\n")
    assert refused(design) == [f"modified: designs/from_zemax/a_design/{OUTPUT}/spot.txt"]


def test_the_guard_allows_only_whole_runs_to_be_removed_from_superseded(design):
    aside = zemax_settings.set_old_run_aside(design)
    write_run(design / OUTPUT, "2026-12-05", "new\n")
    git(design, "add", "-A")
    git(design, "commit", "-q", "-m", "new run")

    (aside / OUTPUT / "spot.txt").unlink()
    assert len(refused(design)) == 1
    git(design, "rm", "-r", "-q", "-f", "superseded")
    assert refused(design) == []
    git(design, "rm", "-r", "-q", "-f", OUTPUT)
    assert len(refused(design)) == 8  # the design would have no run at all
