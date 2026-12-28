"""An exported file that Zemax refuses: Zemax's own message, kept as the design's one result.

``make_zemax_reference.py`` asks Zemax for its status before it analyses anything, and stops with
Zemax's message if the system is not valid (a glass used outside the range of its dispersion
formula, for example). Then there is no number to compare: the page has one Fail row with that
message and no other row (``pages/refused_export_page.py``).

The message is only in ``run.log``, which git ignores, so ``compare_zemax.py`` copies it into
``raycrafter_analysis/zemax_comparison.json``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.export_record import RECORD_FILE, ZEMAX_OUTPUT_FOLDER
from evaluation_tools.versions import versions

EXPORTED_SYSTEM_FAILED = "system as_exported"  # as ``run.json`` names the step
# The exception's own line: the traceback above it quotes the script's code, which has the words too
ZEMAX_SAYS = re.compile(r"^RuntimeError: .*Zemax says the system is not valid: (.+)$", re.MULTILINE)


def refused_by_zemax(output: Path) -> bool:
    """Whether a run (``Zemax_reference_output``) could not even open the exported file."""
    failed_steps = load_json(output / "run.json").get("failed_steps", [])
    return EXPORTED_SYSTEM_FAILED in failed_steps and not (output / "as_exported").exists()


def zemax_message(output: Path) -> str:
    """What Zemax said of the file, from the run's log.

    Raises
    ------
    SystemExit
        If the log is not here (git ignores it) or holds no message of Zemax's: the step may
        then have failed for a reason of the script's own, which is not a refusal.
    """
    log = output / "run.log"
    said = ZEMAX_SAYS.findall(log.read_text(encoding="utf-8")) if log.exists() else []
    if not said:
        raise SystemExit(f"{output.parent.name}: the run failed, and {log} does not say why")
    return said[0].strip()


def refused_results(design_dir: Path) -> dict[str, Any]:
    """The content of ``zemax_comparison.json`` for a file Zemax refuses, without its figures."""
    output = design_dir / ZEMAX_OUTPUT_FOLDER
    run = load_json(output / "run.json")
    return {
        "versions": {**versions(), **run["versions"]},
        "zemax_run": run["date"],
        "zemax_failed_steps": run["failed_steps"],
        "zmx_sha256": load_json(design_dir / RECORD_FILE)["zmx_sha256"],
        "zemax_refused": zemax_message(output),
    }
