"""Which versions of Optiland and RayCrafter produced a result.

Every ``results`` file records them, so that a published number says what made it. RayCrafter
is pinned to a git commit in ``pyproject.toml``; a local checkout used in its place is
recorded with its commit, and says so if it had uncommitted changes.
"""

from __future__ import annotations

import json
import subprocess
from importlib import metadata
from urllib.parse import unquote, urlparse


def versions() -> dict[str, str]:
    """The versions in use: ``optiland``, ``raycrafter`` and ``raycrafter_commit``."""
    return {
        "optiland": metadata.version("optiland"),
        "raycrafter": metadata.version("raycrafter"),
        "raycrafter_commit": raycrafter_commit(metadata.distribution("raycrafter")),
    }


def raycrafter_commit(distribution: metadata.Distribution) -> str:
    """The git commit of an installed RayCrafter; "unknown" if it was not installed from git
    or from a local checkout.

    Parameters
    ----------
    distribution : importlib.metadata.Distribution
        The installed package. How it was installed is in its ``direct_url.json``.
    """
    text = distribution.read_text("direct_url.json")
    if not text:
        return "unknown"
    origin = json.loads(text)
    if "vcs_info" in origin:
        return origin["vcs_info"]["commit_id"]
    if "dir_info" not in origin:
        return "unknown"
    folder = unquote(urlparse(origin["url"]).path)
    try:
        commit = _git(folder, "rev-parse", "HEAD")
        changed = _git(folder, "status", "--porcelain", "--untracked-files=no")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{commit} with uncommitted changes" if changed else commit


def _git(folder: str, *arguments: str) -> str:
    run = subprocess.run(
        ["git", "-C", folder, *arguments], capture_output=True, text=True, check=True
    )
    return run.stdout.strip()
