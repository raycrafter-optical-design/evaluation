"""The verdict history behind the progress charts (evaluation #225)."""

import json
import re
import subprocess
from pathlib import Path

import pytest

from evaluation_tools import build_summary, progress
from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.pages import progress_section

LENS = "from_zemax/lens"
OTHER = "from_raycrafter/other"


def point(designs: dict, date: str = "2026-12-01T00:00:00+00:00", **more) -> dict:
    return {"commit": "c", "date": date, "designs": designs, "not_scored": []} | more


def test_packing_the_history_loses_nothing():
    one = {LENS: {"optiland": [1, 0, 2, 1, 1]}, OTHER: {"raycrafter": [3, 0, 0, 0, 0]}}
    two = {LENS: {"optiland": [2, 0, 1, 0, 1]}, OTHER: {"raycrafter": [3, 0, 0, 0, 0]}}
    points = [point(one), point(two), point({LENS: two[LENS]}), point(one)]

    stored = progress.packed(points)

    assert stored[1]["designs"] == {LENS: {"optiland": [2, 0, 1, 0, 1]}}
    assert stored[2]["designs"] == {OTHER: None}
    assert progress.unpacked(json.loads(json.dumps(stored))) == points


def test_a_commit_that_changes_no_count_adds_no_point():
    counts = {LENS: {"optiland": [1, 0, 0]}}
    assert len(progress.changes_only([point(counts), point(counts), point({})])) == 2


def test_only_the_small_files_a_verdict_needs_are_read():
    design = "designs/from_zemax/lens"
    assert progress.needed(f"{design}/lens.ZMX")
    assert progress.needed(f"{design}/Zemax_reference_output/own_fields/fields.csv")
    assert progress.needed(f"{design}/Zemax_reference_output/own_fields/rays_at_image.csv")
    assert not progress.needed(f"{design}/Zemax_reference_output/own_fields/rays.csv")
    assert not progress.needed(f"{design}/superseded/old/run.json")
    assert not progress.needed(f"{design}/Zemax_reference_output/copy.zmx")


@pytest.mark.parametrize(
    "design",
    [
        "from_raycrafter/scan_system_SL50_TL200_Cousa",  # a Gaussian beam, its Zernike terms too
        "from_raycrafter/diesel2p",  # the same, and it needs Zemax's Wavefront Map
        "from_raycrafter/send_light_back_tilted",  # a beam that apertures cut
        "from_raycrafter/partly_filled_stop_lens_back_face",  # a filled stop
        "from_zemax/US005899585_Example01P",  # made in Zemax
    ],
)
def test_the_history_sets_aside_what_the_page_sets_aside(design, tmp_path):
    source = REPO_ROOT / "designs" / design
    copy = tmp_path / "designs" / design
    for path in source.rglob("*"):
        relative = path.relative_to(REPO_ROOT).as_posix()
        if path.is_file() and progress.needed(relative):
            (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / relative).symlink_to(path)
    entry = build_summary.build_design(source, write=False)
    counts = entry["raycrafter_counts"]
    assert progress.score(copy)["raycrafter"][:3] == [counts[each] for each in progress.STATUSES]


def test_an_old_comparison_takes_only_zemax_numbers_it_lacks():
    old = {"own": {"fields": [{"field": 1, "opd_worst_difference_waves": 0.5}]}}
    field = {"field": 1, "opd_worst_difference_waves": 0.1, "zemax_opd_rms_waves": 7.0}
    filled = progress.with_reference_values(old, {"own": {"fields": [field]}})
    assert filled["own"]["fields"] == [
        {"field": 1, "opd_worst_difference_waves": 0.5, "zemax_opd_rms_waves": 7.0}
    ]


def test_a_blob_reader_reads_each_file_whole(tmp_path):
    def git(*arguments: str) -> str:
        return progress.git(tmp_path, *arguments).strip()

    git("init", "-q")
    contents = [b"one\ntwo\n", b"", b"no newline"]
    blobs = []
    for number, content in enumerate(contents):
        (tmp_path / str(number)).write_bytes(content)
        blobs.append(git("hash-object", "-w", str(number)))
    reader = progress.BlobReader(tmp_path)
    assert [reader.read(blob) for blob in blobs] == contents
    reader.close()


def test_a_folder_without_git_history_draws_the_stored_points(tmp_path, monkeypatch):
    (tmp_path / "progress").mkdir()
    stored = {"last_commit": "0" * 40, "until": "2026-12-02T00:00:00+00:00", "points": [point({})]}
    (tmp_path / progress.HISTORY).write_text(json.dumps(stored))

    def no_git(*_arguments, **_options):
        raise subprocess.CalledProcessError(128, "git")

    monkeypatch.setattr(progress, "git", no_git)
    assert progress.load(tmp_path) == [point({}, until="2026-12-02T00:00:00+00:00")]


def test_a_file_optiland_refuses_today_is_one_fail_at_every_date(tmp_path):
    folder = tmp_path / "designs" / LENS / "optiland_analysis"
    folder.mkdir(parents=True)
    (folder / "results.json").write_text('{"import_refused": "no such glass"}')
    (tmp_path / "progress").mkdir()
    before = {
        LENS: {"raycrafter": [4, 3, 1, 0, 1], "optiland": [1, 5, 6, 2, 4]},
        OTHER: {"optiland": [1, 0, 2, 2, 0]},
    }
    stored = {"last_commit": None, "until": "2026-12-02T00:00:00+00:00", "points": [point(before)]}
    (tmp_path / progress.HISTORY).write_text(json.dumps(stored))

    drawn = progress.load(tmp_path)[0]["designs"]

    assert drawn[LENS] == {"raycrafter": [4, 3, 1, 0, 1], "optiland": [0, 0, 1, 1, 0]}
    assert drawn[OTHER] == before[OTHER]


def test_a_history_scored_with_other_rules_is_stale(tmp_path, monkeypatch):
    (tmp_path / "progress").mkdir()
    counts = {LENS: {"optiland": [1, 0, 2, 2, 0]}}
    stored = {"last_commit": "c", "until": "2026-12-01T00:00:00+00:00", "points": [point(counts)]}
    (tmp_path / progress.HISTORY).write_text(json.dumps(stored))
    monkeypatch.setattr(progress, "commits_of", lambda root, last: [(last, "a date")])
    monkeypatch.setattr(progress, "score_commits", lambda root, commits: [point(counts)])
    assert not progress.is_stale(tmp_path)
    monkeypatch.setattr(progress, "score_commits", lambda root, commits: [point({})])
    assert progress.is_stale(tmp_path)


def test_a_utc_date_is_the_same_whichever_git_wrote_it(tmp_path, monkeypatch):
    # "Z" from a newer git and "+00:00" from an older one made the stored history look stale.
    for written in ("2026-12-23T23:52:34Z", "2026-12-23T23:52:34+00:00"):
        monkeypatch.setattr(progress, "git", lambda *arguments, date=written: f"abc {date}\n")
        assert progress.commits_of(tmp_path) == [("abc", "2026-12-23T23:52:34Z")]


def test_a_design_whose_build_exits_is_not_scored(tmp_path, monkeypatch):
    def exits(design_dir, write):
        raise SystemExit("no single .zmx")

    monkeypatch.setattr("evaluation_tools.build_summary.build_design", exits)
    assert progress.score(tmp_path / "designs" / LENS) is None


def test_a_design_with_no_scored_row_does_not_count_as_matching():
    counts = {LENS: {"optiland": [0, 0, 0, 0, 0]}, "from_zemax/b": {"optiland": [4, 0, 0, 0, 0]}}
    compared = progress_section.tool_counts(point(counts), "optiland")
    assert progress_section.design_values(compared) == [1, 1, 1]


def test_rows_are_a_share_of_all_scored_rows():
    counts = [[6, 1, 1, 0, 1], [0, 0, 2, 2, 0]]  # 2 Failures and 1 Discrepancy in 10 rows
    assert progress_section.row_values(counts, "share") == [20.0, 10.0, 10.0]
    assert progress_section.row_values(counts, "rows") == [2, 1, 1]
    assert progress_section.row_values([], "rows") == [None, None, None]


def test_the_charts_draw_both_tiers_of_a_fail():
    names = [line["name"] for line in progress_section.ROW_LINES]
    assert names == ["Failures", "Discrepancies", "partial"]
    points = [point({LENS: {"optiland": [1, 0, 3, 2, 1]}}, until="2026-12-03T00:00:00+00:00")]
    shown = progress_section.design_section_html(points, LENS)
    assert "Failures" in shown and "Discrepancies" in shown


def test_a_design_is_scored_with_the_tiers_of_its_fails(monkeypatch):
    rows = [
        {"label": "Strehl ratio", "result": "fail", "delta": 0.3, "fail_limit": 0.05},
        {"label": "Chief ray", "result": "fail", "delta": 2.0, "fail_limit": 1.0},
        {"label": "Ray fan", "result": "partial"},
    ]
    entry = {"counts": {"match": 4, "partial": 1, "fail": 2}, "rows": rows}
    monkeypatch.setattr("evaluation_tools.build_summary.build_design", lambda d, write: entry)
    assert progress.score(Path("designs") / LENS) == {"optiland": [4, 1, 2, 1, 1]}


def test_a_refused_file_is_a_failure():
    assert progress.ONE_FAIL[progress.FAIL] == progress.ONE_FAIL[progress.FAILURE] == 1


def test_the_tiers_of_every_stored_point_add_up_to_its_fails():
    """At every date, for every design and tool, the Failures and the Discrepancies are the
    Fails (evaluation #225, WP4b): the history was scored with the severity of each Fail."""
    for stored in progress.read(progress.REPO_ROOT)["points"]:
        for design, counts in stored["designs"].items():
            for tool, numbers in counts.items():
                assert len(numbers) == 5, (stored["commit"], design, tool)
                failures, discrepancies = numbers[progress.FAILURE], numbers[progress.DISCREPANCY]
                assert failures + discrepancies == numbers[progress.FAIL], (
                    stored["commit"],
                    design,
                )


def test_a_design_page_has_the_section_only_with_a_history():
    until = "2026-12-03T00:00:00+00:00"
    points = [point({LENS: {"optiland": [1, 0, 2, 2, 0]}}, until=until)]
    assert progress_section.design_section_html(points, OTHER) == ""
    shown = progress_section.design_section_html(points, LENS)
    assert "Optiland: rows not matching Zemax" in shown and "RayCrafter:" not in shown


def test_the_stored_history_scores_the_designs_of_today():
    """The newest stored point has every design that has a verdict in the repository now."""
    history = progress.read(progress.REPO_ROOT)
    assert history["points"][-1]["designs"] and not history["points"][-1]["not_scored"]


def test_a_design_waiting_for_zemax_keeps_its_last_result_until_it_is_back():
    """The charts dipped from 116 designs to 44 for two hours, with no result changed."""
    before, after = {"raycrafter": [3, 0, 1, 0, 1]}, {"raycrafter": [4, 0, 0, 0, 0]}
    lens = {LENS: {"raycrafter": [1, 0, 0, 0, 0]}}
    points = [point(lens | {OTHER: before}), point(lens), point(lens | {OTHER: after})]

    held = progress.with_gaps_held(points)

    assert [each["designs"][OTHER] for each in held] == [before, before, after]


def test_a_design_that_was_removed_is_not_held():
    lens = {LENS: {"raycrafter": [1, 0, 0, 0, 0]}}
    removed = {OTHER: {"raycrafter": [3, 0, 0, 0, 0]}}

    held = progress.with_gaps_held([point(lens), point(lens | removed), point(lens)])

    assert [set(each["designs"]) for each in held] == [{LENS}, {LENS, OTHER}, {LENS}]


def test_a_large_file_is_copied_where_links_are_not_allowed(tmp_path, monkeypatch):
    """An ordinary Windows account may not make a symbolic link."""

    def refuse(*_):
        raise OSError(1314, "A required privilege is not held by the client")

    class Reader:
        def read(self, _blob):
            return b"0.5"

    seen = []
    monkeypatch.setattr(Path, "symlink_to", refuse)
    monkeypatch.setattr(progress, "NEEDED_FOR_DEFINITIONS", re.compile("large"))
    monkeypatch.setattr(
        progress, "score", lambda folder: seen.append((folder / "large.csv").read_bytes())
    )
    files = {"designs/from_zemax/one/large.csv": "blob"}
    progress._score_version(tmp_path, Reader(), tmp_path, "from_zemax/one", files)
    assert seen == [b"0.5"]
