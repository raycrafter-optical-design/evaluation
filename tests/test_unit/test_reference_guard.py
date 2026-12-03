"""Tests for the hook that keeps Zemax reference output from being edited."""

import subprocess

from evaluation_tools.reference_guard import reference_problems, staged_changes

REFERENCE = "designs/from_zemax/a_design/Zemax_reference_output/spot.txt"


def git(repo, *arguments):
    subprocess.run(["git", *arguments], cwd=repo, check=True, capture_output=True)


def make_repo_with_reference(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "Test")
    reference = tmp_path / REFERENCE
    reference.parent.mkdir(parents=True)
    reference.write_text("RMS radius 1.234\n" * 20, encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "first run")
    return reference


def test_adding_reference_output_is_allowed():
    assert reference_problems([["A", REFERENCE]]) == []


def test_other_files_may_change_freely():
    assert reference_problems([["M", "designs/from_zemax/a_design/design.json"]]) == []


def test_editing_or_deleting_reference_output_is_refused(tmp_path):
    reference = make_repo_with_reference(tmp_path)
    reference.write_text("RMS radius 9.999\n", encoding="utf-8")
    other = reference.parent.parent / "Authors_reference_output" / "plot.txt"
    other.parent.mkdir()
    other.write_text("x\n", encoding="utf-8")
    git(tmp_path, "add", ".")

    assert reference_problems(staged_changes(tmp_path)) == [f"modified: {REFERENCE}"]

    git(tmp_path, "rm", "-q", "--cached", REFERENCE)
    assert reference_problems(staged_changes(tmp_path)) == [f"deleted: {REFERENCE}"]


def test_moving_reference_output_into_superseded_is_allowed_but_elsewhere_is_not(tmp_path):
    make_repo_with_reference(tmp_path)
    superseded = "designs/from_zemax/a_design/superseded/abc123/Zemax_reference_output/spot.txt"
    (tmp_path / superseded).parent.mkdir(parents=True)
    git(tmp_path, "mv", REFERENCE, superseded)
    assert reference_problems(staged_changes(tmp_path)) == []

    git(tmp_path, "mv", superseded, "designs/from_zemax/a_design/spot.txt")
    git(tmp_path, "add", "-A")
    assert reference_problems(staged_changes(tmp_path)) == [f"moved: {REFERENCE}"]


def test_a_new_run_over_an_old_one_is_allowed_if_the_old_one_is_kept_in_superseded(tmp_path):
    from evaluation_tools.reference_guard import kept_in_superseded

    reference = make_repo_with_reference(tmp_path)
    kept = reference.parent.parent / "superseded" / "2026-12-03_settings_changed"
    copy = kept / "Zemax_reference_output" / "spot.txt"
    copy.parent.mkdir(parents=True)
    copy.write_text(reference.read_text(encoding="utf-8"), encoding="utf-8")
    reference.write_text("RMS radius 9.999\n", encoding="utf-8")
    git(tmp_path, "add", ".")

    changes = staged_changes(tmp_path)
    assert reference_problems(changes) == [f"modified: {REFERENCE}"]
    assert reference_problems(changes, kept_in_superseded(tmp_path, changes)) == []


def test_a_new_run_is_refused_if_the_kept_copy_is_not_the_old_content(tmp_path):
    from evaluation_tools.reference_guard import kept_in_superseded

    reference = make_repo_with_reference(tmp_path)
    copy = reference.parent.parent / "superseded" / "x" / "Zemax_reference_output" / "spot.txt"
    copy.parent.mkdir(parents=True)
    copy.write_text("something else\n", encoding="utf-8")
    reference.write_text("RMS radius 9.999\n", encoding="utf-8")
    git(tmp_path, "add", ".")
    changes = staged_changes(tmp_path)
    assert reference_problems(changes, kept_in_superseded(tmp_path, changes)) == [
        f"modified: {REFERENCE}"
    ]
