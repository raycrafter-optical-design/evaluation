# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = []
# ///
"""Every Zemax step that is waiting, one after the other, in one command.

Run on the Windows PC that has OpticStudio, with OpticStudio closed::

    uv run run_zemax_session.py --list     # only print the steps, and why each is waiting
    uv run run_zemax_session.py            # do them
    uv run run_zemax_session.py <design> ...   # only what is waiting for those, in that order

The steps, in this order:

1. The black boxes of ``BOXES``, in the order of need given there: probed if that was never done,
   sampled if the samples are not of the domain now asked for (``blackbox/sampling_domain.py``),
   any step asked for in ``zemax_analyses.json`` that has no output yet (``--only``), and the
   layout picture if there is none.
2. ``make_zemax_reference.py --pending``: every design never run, or run with other settings. A new
   design needs nothing here: its folder is enough.
3. Such ``--only`` steps and layout pictures of any other design.

Each step is a command of its own: one that fails does not stop the others, and those that failed
are listed at the end. What is waiting is worked out afresh each time, so after a session that was
cut short, or a failure, the same command does only what is left. All output is also saved in
``blackbox_files/zemax_session_<date>_<time>.log``.
"""

from __future__ import annotations

import argparse
import datetime
import json
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

# This is run as a script, so the repository is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation_tools.blackbox import beam_expanders  # noqa: E402
from evaluation_tools.blackbox.box_groups import lens_names  # noqa: E402
from evaluation_tools.blackbox.sampling_domain import sampled_as_asked  # noqa: E402
from evaluation_tools.from_zemax.zemax_settings import (  # noqa: E402
    ADDED_STEPS,
    BLACK_BOX_DESIGNS,
    DESIGNS,
    OUTPUT_FOLDER,
    REPO_ROOT,
    SETTINGS_FILE,
    designs_without_layouts,
    find_design,
    pending_designs,
)

BLACKBOX_TOOLS = REPO_ROOT / "evaluation_tools" / "blackbox"
ZEMAX_TOOLS = REPO_ROOT / "evaluation_tools" / "from_zemax"
BLACKBOX_FILES = REPO_ROOT / "blackbox_files"
RANGE, FILE_WAVELENGTHS = "samples_range", "samples"  # sample_blackbox's folders

# The black boxes to keep sampled, the most needed first, and which sets of each: the packaged
# surrogates are fitted to ``samples_range``. ``samples`` (many rays at the file's own few
# wavelengths) is made again only for the SL50-2P2, whose wider edge cuts the beam most.
# FTH100-1064 stays as it was sampled in December 2026 (its fall-off is inside): no set.
BOXES: dict[str, tuple[str, ...]] = {
    "SL50-2P2": (RANGE, FILE_WAVELENGTHS),
    "Cousa": (RANGE,),
    "Avocado": (RANGE,),
    "FTH100-1064": (),
    "TL200-2P2": (RANGE,),
    "LSM04-BB": (RANGE,),
    "LSM54-850": (RANGE,),
    "LSM54-1050": (RANGE,),
    # Two boxes each, sampled one at a time (``box_groups``)
    **{name: (RANGE,) for name in beam_expanders.EXPANDERS},
}


class Step(NamedTuple):
    """One command: the folder it runs in, the script with its arguments, and why it is waiting."""

    folder: Path
    arguments: list[str]
    reason: str

    @property
    def command(self) -> list[str]:
        """The command to run in ``folder``."""
        return ["uv", "run", *self.arguments]


def settings_of(design_dir: Path) -> dict:
    """A design's ``zemax_analyses.json``."""
    return json.loads((design_dir / SETTINGS_FILE).read_text(encoding="utf-8"))


def never_probed(design_dir: Path, files: Path) -> bool:
    """Whether a box has no probe output, under its design's name or its vendor archive's; for a
    design of several boxes, whether any of them has none."""
    settings = settings_of(design_dir)
    archive = Path(settings.get("zar", design_dir.name)).stem

    def probed(name: str) -> bool:
        return (files / "probe_output" / name / "probe.json").exists()

    return not (all(map(probed, lens_names(design_dir.name, settings))) or probed(archive))


def steps_without_output(design_dir: Path) -> list[str]:
    """The ``--only`` steps a design's settings ask for that its Zemax run does not hold; none if
    it has not been run at all (its run will do them)."""
    output = design_dir / OUTPUT_FOLDER
    if not (design_dir / SETTINGS_FILE).exists() or not (output / "run.json").exists():
        return []
    asked = settings_of(design_dir)
    return [step for step in ADDED_STEPS if step in asked and not (output / step).is_dir()]


def added_steps(design_dir: Path) -> list[Step]:
    """One command for each of ``steps_without_output``."""
    return [
        Step(
            ZEMAX_TOOLS,
            ["make_zemax_reference.py", design_dir.name, "--only", name],
            f"{SETTINGS_FILE} asks for it and {OUTPUT_FOLDER}/ has none",
        )
        for name in steps_without_output(design_dir)
    ]


def layout_step(name: str) -> Step:
    """The command for a design's layout picture."""
    return Step(ZEMAX_TOOLS, ["save_zemax_layouts.py", name], "no layout picture yet")


def box_steps(
    design_dir: Path, sets: Iterable[str], files: Path, without_layout: Iterable[str]
) -> list[Step]:
    """What is waiting for one black box."""
    name = design_dir.name
    steps = []
    if never_probed(design_dir, files):
        for extra in ([], ["--transmission"]):
            arguments = ["probe_blackbox.py", "--design", name, *extra]
            steps.append(Step(BLACKBOX_TOOLS, arguments, "never probed"))
    for samples in sets:
        lenses = lens_names(name, settings_of(design_dir))
        if not all(sampled_as_asked(files / samples / lens, lens) for lens in lenses):
            arguments = ["sample_blackbox.py", "--design", name]
            arguments += ["--range"] if samples == RANGE else []
            steps.append(Step(BLACKBOX_TOOLS, arguments, f"{samples}: not of the domain asked for"))
    steps += added_steps(design_dir)
    if name in without_layout:
        steps.append(layout_step(name))
    return steps


def waiting_steps(
    boxes: dict[str, tuple[str, ...]] = BOXES,
    files: Path = BLACKBOX_FILES,
    box_designs: Path = BLACK_BOX_DESIGNS,
    parents: list[Path] = DESIGNS,
) -> list[Step]:
    """Every step that is waiting, in the order to run them."""
    without_layout = designs_without_layouts(parents)
    steps: list[Step] = []
    for name, sets in boxes.items():
        steps += box_steps(box_designs / name, sets, files, without_layout)
    pending = pending_designs(parents)
    if pending:
        steps.append(
            Step(ZEMAX_TOOLS, ["make_zemax_reference.py", "--pending"], ", ".join(pending))
        )
    for parent in parents:
        for design_dir in sorted(path for path in parent.glob("*") if path.name not in boxes):
            if design_dir.name not in pending:  # the run it waits for does its added steps too
                steps += added_steps(design_dir)
    steps += [layout_step(name) for name in without_layout if name not in boxes]
    return steps


def steps_of(steps: list[Step], names: list[str]) -> list[Step]:
    """The steps that are of the designs named, all of them if none is, in the order the designs
    are named (so that a step never tried before can be left to the end); ``--pending`` becomes a
    run of those designs alone.

    Raises
    ------
    SystemExit
        If there is no design of a name (a misspelt one would look like nothing waiting).
    """
    if not names:
        return steps
    for name in names:
        find_design(name)
    chosen = []
    for step in steps:
        script, *rest = step.arguments
        if rest == ["--pending"]:
            pending = [name for name in step.reason.split(", ") if name in names]
            if pending:
                chosen.append(Step(step.folder, [script, *pending], "no run with these settings"))
        elif any(name in rest for name in names):
            chosen.append(step)
    return sorted(
        chosen, key=lambda step: min(names.index(name) for name in names if name in step.arguments)
    )


def run_step(step: Step, log) -> bool:
    """Run one command, showing and saving what it prints; return whether it succeeded."""
    started = datetime.datetime.now()
    heading = f"\n===== {started:%H:%M:%S} {step.folder.name}: {' '.join(step.command)} =====\n"
    print(heading, end="", flush=True)
    log.write(heading)
    try:
        process = subprocess.Popen(
            step.command,
            cwd=step.folder,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        )
    except OSError as error:  # uv itself is not found
        print(error)
        log.write(f"{error}\n")
        return False
    with process:
        for line in process.stdout:
            print(line, end="", flush=True)
            log.write(line)
            log.flush()
    worked = process.returncode == 0
    seconds = (datetime.datetime.now() - started).total_seconds()
    ending = f"----- {'worked' if worked else 'FAILED'} after {seconds:.0f} s\n"
    print(ending, end="", flush=True)
    log.write(ending)
    return worked


def main() -> int:
    """Run every step that is waiting, or list them."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--list", action="store_true", help="only print the steps; no Zemax")
    parser.add_argument("designs", nargs="*", help="only these designs' steps (default: all)")
    parser.add_argument(
        "--expanders", action="store_true", help="the steps of every beam expander (GBE...)"
    )
    arguments = parser.parse_args()
    designs = [*arguments.designs, *(beam_expanders.EXPANDERS if arguments.expanders else ())]
    steps = steps_of(waiting_steps(), designs)
    if not steps:
        print("Nothing is waiting for Zemax.")
        return 0
    for number, step in enumerate(steps, start=1):
        print(f"{number}. {step.folder.name}: {' '.join(step.command)}\n     ({step.reason})")
    if arguments.list:
        return 0

    BLACKBOX_FILES.mkdir(exist_ok=True)
    log_file = BLACKBOX_FILES / f"zemax_session_{datetime.datetime.now():%Y-%m-%d_%H%M}.log"
    with log_file.open("w", encoding="utf-8") as log:
        failed = [" ".join(step.command) for step in steps if not run_step(step, log)]
        summary = f"\nFinished: {len(steps) - len(failed)} of {len(steps)} steps worked.\n"
        summary += "".join(f"  FAILED: {command}\n" for command in failed)
        print(summary + f"Log: {log_file}")
        log.write(summary)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
