"""The Zemax output that tests read real files from, while a design waits for a Zemax run."""

from __future__ import annotations

import json
from pathlib import Path

OUTPUT_FOLDER = "Zemax_reference_output"


def latest_zemax_output(design: Path) -> Path:
    """The design's ``Zemax_reference_output``, or, if Zemax has not been run on its present
    export, the latest one moved to ``superseded/``.

    Optiland 0.7.0's writer changed the text of 72 exports but not their optics, so their Zemax
    output was superseded until a person runs Zemax again. The tests that read real Zemax files
    of those designs read the superseded run meanwhile, and the new one once it is there.

    Parameters
    ----------
    design : pathlib.Path
        A design's folder.
    """
    current = design / OUTPUT_FOLDER
    if (current / "run.json").exists():
        return current
    runs = [run.parent for run in (design / "superseded").glob(f"*/{OUTPUT_FOLDER}/run.json")]
    if not runs:
        return current
    return max(runs, key=when_run)


def when_run(output: Path) -> tuple[str, str]:
    """The date and time of a Zemax run (``run.json``), for ordering runs."""
    run = json.loads((output / "run.json").read_text("utf-8"))
    return run["date"], run.get("time", "")
