"""Where the designs are, and the two kinds of design.

A design is a folder holding a ``design.json``. Which of the two folders it is in says what it
is evidence for:

``from_zemax``
    The design was made in Zemax. Evidence that Optiland, and RayCrafter where it can load the
    file, read the ``.ZMX`` and give what Zemax gives.
``from_raycrafter``
    The design was made in RayCrafter (a ``.raycrafter`` project). Evidence that RayCrafter
    exports it as a ``.zmx`` that Zemax traces to the numbers RayCrafter gives.
"""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DESIGNS_FOLDER = "designs"
FROM_ZEMAX = "from_zemax"
FROM_RAYCRAFTER = "from_raycrafter"
DESIGN_KINDS = (FROM_ZEMAX, FROM_RAYCRAFTER)


def design_folders(kind: str, root: Path = REPO_ROOT) -> list[Path]:
    """The design folders of one kind, in name order.

    Parameters
    ----------
    kind : str
        ``FROM_ZEMAX`` or ``FROM_RAYCRAFTER``.
    root : pathlib.Path
        The repository root.

    Returns
    -------
    list of pathlib.Path
        Each subfolder of ``designs/<kind>/`` that holds a ``design.json``.
    """
    if kind not in DESIGN_KINDS:
        raise ValueError(f"unknown kind of design {kind!r}; use one of {DESIGN_KINDS}")
    kind_folder = root / DESIGNS_FOLDER / kind
    if not kind_folder.is_dir():
        return []
    return sorted(path for path in kind_folder.iterdir() if (path / "design.json").exists())


def single_file(design_dir: Path, suffix: str) -> Path:
    """The one file of a design folder with this extension (case ignored).

    Parameters
    ----------
    design_dir : pathlib.Path
        A design folder.
    suffix : str
        The extension, with its dot: ``".zmx"`` or ``".raycrafter"``.

    Raises
    ------
    SystemExit
        If the folder holds none or several, as nothing can then say which is the design.
    """
    matches = sorted(path for path in design_dir.iterdir() if path.suffix.lower() == suffix)
    if len(matches) != 1:
        raise SystemExit(f"expected exactly one {suffix} in {design_dir}, found {len(matches)}")
    return matches[0]


def load_json(path: Path) -> dict:
    """Read a JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))
