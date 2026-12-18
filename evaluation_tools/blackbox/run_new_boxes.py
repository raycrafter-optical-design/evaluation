# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = []
# ///
"""Every Zemax step for the new black boxes, one after the other (TL200-2P2 and FTH100-1064).

Run on the Windows PC that has OpticStudio, with OpticStudio closed::

    uv run run_new_boxes.py            # everything
    uv run run_new_boxes.py --list     # only print the commands

A step that fails does not stop the others. All output is also saved to
``blackbox_files/run_new_boxes.log``, and the steps that failed are listed at the end.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BLACKBOX_TOOLS = REPO_ROOT / "evaluation_tools" / "blackbox"
ZEMAX_TOOLS = REPO_ROOT / "evaluation_tools" / "from_zemax"
LOG_FILE = REPO_ROOT / "blackbox_files" / "run_new_boxes.log"
NEW_BOXES = ["TL200-2P2", "FTH100-1064"]

# (folder, script, arguments before the design names, arguments after them). The quick steps
# come first, so that a problem shows early.
STEPS = [
    (BLACKBOX_TOOLS, "probe_blackbox.py", ["--design"], []),
    (BLACKBOX_TOOLS, "probe_blackbox.py", ["--design"], ["--transmission"]),
    (BLACKBOX_TOOLS, "sample_blackbox.py", ["--design"], []),
    (BLACKBOX_TOOLS, "sample_blackbox.py", ["--design"], ["--range"]),
    (ZEMAX_TOOLS, "make_zemax_reference.py", [], []),
    (ZEMAX_TOOLS, "save_zemax_layouts.py", [], []),
]


def run_step(folder: Path, command: list[str], log) -> bool:
    """Run one command, showing and saving what it prints; return whether it succeeded."""
    heading = f"\n===== {folder.name}: {' '.join(command)} =====\n"
    print(heading, end="", flush=True)
    log.write(heading)
    process = subprocess.Popen(
        command,
        cwd=folder,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    for line in process.stdout:
        print(line, end="", flush=True)
        log.write(line)
        log.flush()
    return process.wait() == 0


def main() -> int:
    """Run every step, or list them."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--list", action="store_true", help="only print the commands")
    parser.add_argument("--only", choices=NEW_BOXES, help="run one lens")
    arguments = parser.parse_args()
    boxes = [arguments.only] if arguments.only else NEW_BOXES
    log_file = (
        LOG_FILE.with_stem(f"{LOG_FILE.stem}_{arguments.only}") if arguments.only else LOG_FILE
    )
    commands = [
        (folder, ["uv", "run", script, *before, *boxes, *after])
        for folder, script, before, after in STEPS
    ]
    if arguments.list:
        for folder, command in commands:
            print(f"{folder.name}: {' '.join(command)}")
        return 0

    log_file.parent.mkdir(exist_ok=True)
    with log_file.open("w", encoding="utf-8") as log:
        failed = [" ".join(c) for folder, c in commands if not run_step(folder, c, log)]
        summary = f"\nFinished: {len(commands) - len(failed)} of {len(commands)} steps worked.\n"
        summary += "".join(f"  FAILED: {command}\n" for command in failed)
        print(summary)
        log.write(summary)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
