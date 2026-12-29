"""The history of the verdicts, for the progress charts: every past result scored with today's rules.

The verdict of a row depends on the result files and on the rules (tolerances, what counts as a
failure). The results of every commit are in git, so the rules in use now can be applied to all of
them: the charts then show how the results changed, and not when a rule did (evaluation #225).

``progress/history.json`` holds the counts of the designs at each commit of ``main`` where any
count changed (``packed``: only the designs that changed). It is text, and is committed. A tool's
counts on a design are ``[match, partial, fail, failure, discrepancy]``: the last two split the
Fails by severity (``pages/severity.py``; evaluation #225, WP4b), so they always add up to the
third. Two commands write it, from the repository root::

    uv run python -m evaluation_tools.progress            # add the commits since the last one
    uv run python -m evaluation_tools.progress --rescore  # all of them: after a rule changes

One process reads only the small files the verdicts need, straight from git, into a temporary
folder (about 15 MB, and 150 MB of Zemax's rays, each file once), and scores a design again only
where its files changed.

A result too old for today's code (its file lacks a number a row needs) cannot be scored: the
design is left out at that commit and counted in ``not_scored``.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from evaluation_tools.designs import BLACKBOX, FROM_RAYCRAFTER, FROM_ZEMAX, REPO_ROOT

HISTORY = Path("progress") / "history.json"
BRANCH = "origin/main"
STATUSES = ("match", "partial", "fail")
# The positions in a tool's counts; the Fails' tiers follow the statuses (``score``)
MATCH, PARTIAL, FAIL, FAILURE, DISCREPANCY = range(5)
ONE_FAIL = (0, 0, 1, 1, 0)  # the counts of a file a tool refuses to load: a Failure
KINDS = (FROM_ZEMAX, FROM_RAYCRAFTER, BLACKBOX)
# Files a verdict is worked out from; everything else in a design (rays, maps, pictures) is large
NEEDED_NAMES = ("fields.csv", "template.html")
NEEDED_SUFFIXES = (".json", ".zmx", ".ZMX")
# What shows that an f-number or Zernike row is a different definition (``from_zemax/zemax_beam.py``):
# without it a past result would count as a Fail what today's page sets aside.
NEEDED_FOR_DEFINITIONS = re.compile(
    r"/Zemax_reference_output/(as_exported|own_fields)/"
    r"(rays_at_image\.csv|surfaces\.csv|saved_by_zemax\.zmx"
    r"|field_\+0_[a-z]+/ray_fan_curves\.csv|field_[^/]+/(zernike_standard\.txt|wavefront_map_grid\.csv))$"
)
# Zemax's own numbers that newer comparisons store beside a difference: {name: where it is needed}
REFERENCE_VALUES = {
    "zemax_opd_rms_waves": "opd_worst_difference_waves",
    "zemax_largest_zernike_waves": "zernike_worst_difference_waves",
    "pupil_mapping_residual": "mtf",
}


def git(root: Path, *arguments: str) -> str:
    """The output of a git command in ``root``."""
    return subprocess.run(
        ["git", "-C", str(root), *arguments], capture_output=True, text=True, check=True
    ).stdout


class BlobReader:
    """Reads file contents from git through one ``git cat-file --batch`` process (starting one
    process for each of the thousands of files is what makes this slow)."""

    def __init__(self, root: Path) -> None:
        self.process = subprocess.Popen(
            ["git", "-C", str(root), "cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )

    def read(self, blob: str) -> bytes:
        """The content of one blob."""
        self.process.stdin.write(f"{blob}\n".encode())
        self.process.stdin.flush()
        size = int(self.process.stdout.readline().split()[2])
        content = self.process.stdout.read(size)
        self.process.stdout.read(1)  # the newline git adds
        return content

    def close(self) -> None:
        """End the git process."""
        self.process.stdin.close()
        self.process.stdout.close()
        self.process.wait()


def needed(path: str) -> bool:
    """Whether a file of a design is one a verdict may be worked out from."""
    name = path.rsplit("/", 1)[-1]
    if "/superseded/" in path:
        return False  # an old run
    if NEEDED_FOR_DEFINITIONS.search(path):
        return True
    if name.lower().endswith(".zmx") and path.count("/") != 3:
        return False  # a changed copy of the lens file
    return name.endswith(NEEDED_SUFFIXES) or name in NEEDED_NAMES


def design_of(path: str) -> str | None:
    """``kind/name`` of the design a file belongs to, or None (a file of no design; the kinds had
    no folders of their own in the first commits, which are not scored)."""
    parts = path.split("/")
    return "/".join(parts[1:3]) if len(parts) > 3 and parts[1] in KINDS else None


def files_at(root: Path, commit: str) -> dict[str, dict[str, str]]:
    """``{design: {path: blob}}`` of the needed files at a commit."""
    found: dict[str, dict[str, str]] = defaultdict(dict)
    for line in git(root, "ls-tree", "-r", "-z", commit, "--", "designs").split("\0"):
        if not line:
            continue
        details, path = line.split("\t", 1)
        design = design_of(path)
        if design and needed(path):
            found[design][path] = details.split()[2]
    return found


def with_reference_values(old: dict, now: dict) -> dict:
    """An old comparison with the reference values of ``REFERENCE_VALUES`` it lacks, taken from
    today's: they are worked out from Zemax's own rays, so they did not change with the tool."""
    systems = [(old, now)] + [
        (results, now[name])
        for name, results in old.items()
        if isinstance(results, dict) and isinstance(now.get(name), dict)
    ]
    for results, today in systems:
        pairs = [(results, today)]
        if isinstance(results.get("fields"), list):
            by_field = {_field(entry): entry for entry in today.get("fields", [])}
            pairs += [(entry, by_field.get(_field(entry), {})) for entry in results["fields"]]
        for entry, reference in pairs:
            for name, needed_by in REFERENCE_VALUES.items():
                if needed_by in entry and name not in entry and name in reference:
                    entry[name] = reference[name]
    return old


def _field(entry: dict) -> tuple:
    """What identifies a field in a comparison."""
    return tuple((key, entry[key]) for key in ("field", "field_deg", "field_mm") if key in entry)


def score(design_dir: Path) -> dict | None:
    """``{tool: [match, partial, fail, failure, discrepancy]}`` of one design with today's rules
    (the Fails split by their severity, ``pages/severity.py``); None if its files are too old to
    score. A design not compared with Zemax yet gives an empty dict."""
    from evaluation_tools.build_summary import build_design
    from evaluation_tools.pages import severity

    try:
        with contextlib.redirect_stdout(io.StringIO()):
            entry = build_design(design_dir, write=False)
    except (
        SystemExit,
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        IndexError,
        FileNotFoundError,
    ):
        return None
    own = "surrogate" if design_dir.parent.name == BLACKBOX else "optiland"
    scored = {}
    for tool, key, rows in (
        ("raycrafter", "raycrafter_counts", "raycrafter_rows"),
        (own, "counts", "rows"),
    ):
        if key in entry:
            tiers = severity.tier_counts(entry.get(rows, []))
            counts = [entry[key][status] for status in STATUSES]
            scored[tool] = counts + [tiers[severity.FAILURE], tiers[severity.DISCREPANCY]]
            if counts[FAIL] != tiers[severity.FAILURE] + tiers[severity.DISCREPANCY]:
                raise ValueError(f"{design_dir}: {tool}'s Fails and their tiers differ")
    return scored


def commits_of(root: Path, after: str | None = None, last: str = BRANCH) -> list[tuple[str, str]]:
    """``(commit, date)`` of each commit of ``main`` that changed a design, oldest first, up to
    ``last``."""
    span = f"{after}..{last}" if after else last
    log = git(root, "log", "--first-parent", "--reverse", "--format=%H %cI", span, "--", "designs")
    # Newer versions of git write UTC as "Z", older ones as "+00:00": one spelling, so that the
    # stored history is not taken for stale on a computer with the other git.
    return [tuple(line.replace("+00:00", "Z").split()) for line in log.splitlines()]


def score_commits(root: Path, commits: list[tuple[str, str]]) -> list[dict]:
    """The counts of every design at each commit, scored with today's rules."""
    results: dict[tuple, dict | None] = {}  # by the design's files, so each version is done once
    points = []
    with tempfile.TemporaryDirectory() as temporary, closing(BlobReader(root)) as reader:
        for commit, date in commits:
            designs, not_scored = {}, []
            for design, files in sorted(files_at(root, commit).items()):
                if f"designs/{design}/design.json" not in files:
                    continue
                version = (design, *sorted(files.items()))
                if version not in results:
                    results[version] = _score_version(root, reader, Path(temporary), design, files)
                counts = results[version]
                if counts is None:
                    not_scored.append(design)
                elif counts:
                    designs[design] = counts
            points.append(
                {"commit": commit[:10], "date": date, "designs": designs, "not_scored": not_scored}
            )
    return points


def _score_version(
    root: Path, reader: BlobReader, temporary: Path, design: str, files: dict[str, str]
) -> dict | None:
    """Write one version of a design's files under ``temporary``, score it, and remove them."""
    with tempfile.TemporaryDirectory(dir=temporary) as folder:
        for path, blob in files.items():
            target = Path(folder) / path
            target.parent.mkdir(parents=True, exist_ok=True)
            if NEEDED_FOR_DEFINITIONS.search(path):  # large, and the same at most commits
                once = temporary / "large" / blob
                if not once.exists():
                    once.parent.mkdir(exist_ok=True)
                    once.write_bytes(reader.read(blob))
                try:
                    target.symlink_to(once)
                except OSError:  # an ordinary Windows account may not make links
                    shutil.copyfile(once, target)
                continue
            content = reader.read(blob)
            today = root / path
            if path.endswith("_analysis/zemax_comparison.json") and today.exists():
                now = json.loads(today.read_text(encoding="utf-8"))
                content = json.dumps(with_reference_values(json.loads(content), now)).encode()
            target.write_bytes(content)
        return score(Path(folder) / "designs" / design)


def changes_only(points: list[dict]) -> list[dict]:
    """The points whose counts differ from the point before."""
    kept: list[dict] = []
    for point in points:
        same = kept and all(point[key] == kept[-1][key] for key in ("designs", "not_scored"))
        if not same:
            kept.append(point)
    return kept


def packed(points: list[dict]) -> list[dict]:
    """The points as stored: only the designs that changed since the point before, with null for
    one that is no longer there."""
    stored, before = [], {}
    for point in points:
        now = point["designs"]
        changed = {design: counts for design, counts in now.items() if before.get(design) != counts}
        changed |= {design: None for design in before if design not in now}
        stored.append(point | {"designs": changed})
        before = now
    return stored


def unpacked(stored: list[dict]) -> list[dict]:
    """The points with every design's counts, from ``packed`` ones."""
    points, designs = [], {}
    for point in stored:
        designs = {k: v for k, v in (designs | point["designs"]).items() if v is not None}
        points.append(point | {"designs": designs})
    return points


def read(root: Path) -> dict:
    """The stored history: ``last_commit``, its date ``until``, and ``points`` (unpacked)."""
    path = root / HISTORY
    if not path.exists():
        return {"last_commit": None, "until": None, "points": []}
    stored = json.loads(path.read_text(encoding="utf-8"))
    return stored | {"points": unpacked(stored["points"])}


def extended(root: Path, history: dict) -> dict:
    """The history with the commits of ``main`` since its last one."""
    commits = commits_of(root, history["last_commit"])
    if not commits:
        return history
    points = changes_only(history["points"] + score_commits(root, commits))
    return {"last_commit": commits[-1][0], "until": commits[-1][1], "points": points}


def is_stale(root: Path) -> bool:
    """Whether scoring every commit again gives other counts than the stored file has: the rules
    have changed since it was written (30 s; ``publish_pages.py`` then refuses to publish)."""
    history = read(root)
    if not history["last_commit"]:
        return False
    again = changes_only(score_commits(root, commits_of(root, last=history["last_commit"])))
    return again != history["points"]


def refused_now(root: Path) -> set[str]:
    """The designs (``kind/name``) whose file Optiland refuses to load today."""
    return {
        f"{path.parents[2].name}/{path.parents[1].name}"
        for path in root.glob("designs/*/*/optiland_analysis/results.json")
        if "import_refused" in json.loads(path.read_text(encoding="utf-8"))
    }


def with_gaps_held(points: list[dict]) -> list[dict]:
    """The points with a design that is missing for a while kept at its last counts until it is back.

    A design exported again by a newer RayCrafter has no verdict until Zemax has been run on the new
    file. Left out meanwhile, it made the charts dip (from 116 designs to 44 on 22 December) though
    no result had changed. A design that never comes back is not held: it was removed.
    """
    last_seen = {design: at for at, point in enumerate(points) for design in point["designs"]}
    held: list[dict] = []
    before: dict[str, dict] = {}
    for at, point in enumerate(points):
        waiting = {
            design: counts
            for design, counts in before.items()
            if design not in point["designs"] and last_seen[design] > at
        }
        before = waiting | point["designs"]
        held.append(point | {"designs": before})
    return held


def with_refusals(points: list[dict], refused: set[str]) -> list[dict]:
    """The points with Optiland's result on each ``refused`` design as one Fail at every date.

    An older Optiland that did read such a file filled in the missing glass with placeholder
    numbers, so its rows were never a comparison of the same lens. Counting them until the day
    the newer Optiland refused the file would draw a change of rule as progress (evaluation #225).
    """
    return [
        point
        | {
            "designs": {
                design: counts | {"optiland": list(ONE_FAIL)}
                if design in refused and "optiland" in counts
                else counts
                for design, counts in point["designs"].items()
            }
        }
        for point in points
    ]


@lru_cache
def load(root: Path) -> list[dict]:
    """The points to draw, each with ``until``, the date of the newest commit scored.

    Commits newer than the stored file are scored too, without writing it, so that a published
    page is up to date. Where git has not the history (a shallow clone, a test's folder), the
    stored points are all there is. A warning says if the rules have changed since the file was
    written, as its points were then scored with the old ones. A file Optiland refuses today is
    one Fail at every date (``with_refusals``); the stored file keeps what was scored.
    """
    history = read(root)
    if history["last_commit"]:
        try:
            again = score_commits(root, [(history["last_commit"], history["until"])])[0]
            if again["designs"] != history["points"][-1]["designs"]:
                print(
                    "WARNING: the verdict rules have changed since progress/history.json was "
                    "written; run python -m evaluation_tools.progress --rescore",
                    file=sys.stderr,
                )
            history = extended(root, history)
        except subprocess.CalledProcessError:
            pass
    points = with_refusals(history["points"], refused_now(root))
    return [point | {"until": history["until"]} for point in points]


def main() -> None:
    """Run the command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rescore", action="store_true", help="score every commit again")
    arguments = parser.parse_args()
    nothing = {"last_commit": None, "until": None, "points": []}
    history = extended(REPO_ROOT, nothing if arguments.rescore else read(REPO_ROOT))
    lines = ",\n".join(json.dumps(p, separators=(",", ":")) for p in packed(history["points"]))
    path = REPO_ROOT / HISTORY
    path.parent.mkdir(exist_ok=True)
    path.write_text(
        f'{{"last_commit": "{history["last_commit"]}", "until": "{history["until"]}", '
        f'"points": [\n{lines}\n]}}\n',
        encoding="utf-8",
    )
    print(f"{len(history['points'])} points in {HISTORY}, to {history['until']}")


if __name__ == "__main__":
    main()
