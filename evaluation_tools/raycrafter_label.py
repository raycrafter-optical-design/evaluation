"""How a page names the RayCrafter that made a result: a release, or a commit of ``dev``.

The name follows the recorded version (setuptools-scm): a clean tag gives ``0.0.10``, a
build after a tag gives ``0.0.11.dev3+gabc1234``. No network is needed.
"""

from __future__ import annotations

import re

RAYCRAFTER = "https://github.com/raycrafter-optical-design/raycrafter"


def release_tag(versions: dict[str, str]) -> str | None:
    """The release tag (``v0.0.10``) if the recorded version is a clean release, else None
    (also when no version was recorded)."""
    version = versions.get("raycrafter", "")
    return f"v{version}" if re.fullmatch(r"\d+(\.\d+)*", version) else None


def raycrafter_label(versions: dict[str, str]) -> str:
    """HTML naming RayCrafter: ``RayCrafter v0.0.10 (the release on PyPI)`` linked to the
    release, or ``RayCrafter dev <commit>`` linked to the commit."""
    tag = release_tag(versions)
    if tag:
        return (
            f'RayCrafter <a href="{RAYCRAFTER}/releases/tag/{tag}">{tag}</a> (the release on PyPI)'
        )
    commit = versions["raycrafter_commit"]
    return f'RayCrafter dev <a href="{RAYCRAFTER}/commit/{commit}">{commit[:8]}</a>'


def branch_text(versions: dict[str, str]) -> str:
    """Plain text recorded in a result's ``raycrafter_branch``: which RayCrafter made it."""
    tag = release_tag(versions)
    return f"release {tag} (on PyPI)" if tag else "dev (not the release on PyPI)"


def tools_label(versions: dict[str, str]) -> str:
    """Plain text for the page header: ``RayCrafter v0.0.10`` or ``RayCrafter (dev)``."""
    return f"RayCrafter {release_tag(versions)}" if release_tag(versions) else "RayCrafter (dev)"


def version_callout(versions: dict[str, str]) -> str:
    """The box at the top of a RayCrafter-against-Zemax section: which RayCrafter was tested."""
    if release_tag(versions):
        return (
            '<div class="callout info"><strong class="h">Tested on a RayCrafter release</strong>\n'
            f"  <p>{raycrafter_label(versions)}.</p></div>"
        )
    commit = versions["raycrafter_commit"]
    return (
        '<div class="callout warn"><strong class="h">This is RayCrafter\'s development branch</strong>\n'
        f'  <p>Commit <a href="{RAYCRAFTER}/commit/{commit}">{commit[:8]}</a> of <code>dev</code>, '
        "not the release on PyPI.</p></div>"
    )
