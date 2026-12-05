"""Open a design that comes as a Zemax archive (``.zar``), such as a vendor's black-box lens.

A black-box lens is a ``.ZBB`` file that Zemax traces through without showing what is inside.
Vendors ship it in an archive with the lens file (``.zmx``) that uses it. Zemax finds a ``.ZBB``
only in the ``BlackBoxes`` folder of its data folder. Zemax's own archive tool unpacks the lens
file into the folder it is given, but sends the ``.ZBB`` (and the glass and coating files)
straight to its data folders, and with "no overwrite" leaves a file of the same name already there
alone (first runs on OpticStudio 24.1.3, 2026-12-05). So opening such a design is: unpack the
archive, check that each box it lists is in ``BlackBoxes`` (copying any that was unpacked beside
the lens file instead) and record a fingerprint of the box Zemax will trace, then load the lens
file.

Which box was traced can be recorded, not proved to be the archive's: that would need unpacking
the archive over the box already installed. A box of the same name from another archive would be
traced silently; ``run.json`` keeps each box's SHA-256 so that runs can be compared.

Vendor files are not kept in git (``designs/blackbox/<lens>/vendor/`` is ignored). A design names
its archive in ``zemax_analyses.json`` (``zar``, relative to the design folder) with the page it
is downloaded from (``zar_source``), and ``zmx`` is then the lens file inside the archive.

Nothing here reads or alters the contents of a black box.
"""

from __future__ import annotations

import contextlib
import hashlib
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

BLACK_BOX_SUFFIX = ".zbb"
LENS_FILE_SUFFIXES = (".zmx", ".zos")


def sha256_of(path: Path) -> str:
    """The SHA-256 of a file, as hex: which archive made a run."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def vendor_file_problem(design_dir: Path, settings: dict[str, Any]) -> str | None:
    """Why a design's archive cannot be used, or None if it can (or the design has none).

    Parameters
    ----------
    design_dir : pathlib.Path
        The design folder.
    settings : dict
        Its ``zemax_analyses.json``.

    Returns
    -------
    str or None
        A message that says where to download a missing archive.
    """
    if "zar" not in settings:
        return None
    archive = design_dir / settings["zar"]
    if archive.exists():
        return None
    source = settings.get("zar_source", "the vendor")
    return (
        f"{archive} is missing. Vendor files are not kept in git: download the archive from "
        f"{source} and save it there."
    )


def restore_archive(oss: Any, archive: Path, folder: Path) -> dict[str, Any]:
    """Unpack ``archive`` into ``folder`` with Zemax's own tool, overwriting nothing.

    Parameters
    ----------
    oss : ZOSPy optical system
        Gives Zemax's tools.
    archive : pathlib.Path
        The ``.zar`` file.
    folder : pathlib.Path
        An existing, empty folder.

    Returns
    -------
    dict
        Zemax's status, the files the archive lists, its error message and the files restored.
    """
    tool = oss.Tools.OpenRestoreZAR()
    try:
        status = str(tool.SetFileName(str(archive)))
        names = [str(tool.GetFileNameInArchive(i)) for i in range(tool.NumberOfFilesInArchive)]
        tool.SetOutputFolder(str(folder))
        tool.SetFilesNoOverwrite()
        tool.RunAndWaitForCompletion()
        error = tool.ErrorMessage
        return {
            "status": status,
            "files_in_archive": names,
            "error": None if error is None else str(error),
            "restored": sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*")),
        }
    finally:
        tool.Close()


def black_box_folder(zos: Any) -> Path:
    """The folder where Zemax looks for ``.ZBB`` files: ``BlackBoxes`` in its data folder."""
    return Path(str(zos.Application.ZemaxDataDir)) / "BlackBoxes"


def black_boxes_for_zemax(
    restored: Path, boxes: Path, files_in_archive: list[str]
) -> dict[str, list[Any]]:
    """Make sure Zemax has every black box an archive lists, and record which ones it will trace.

    Zemax's archive tool normally installs a box in ``boxes`` itself. A ``.ZBB`` unpacked beside
    the lens file instead is copied there; one of the same name and other contents already there
    is never replaced, and stops this.

    Parameters
    ----------
    restored : pathlib.Path
        The folder the archive was unpacked into.
    boxes : pathlib.Path
        Zemax's ``BlackBoxes`` folder (``black_box_folder``).
    files_in_archive : list of str
        The names the archive lists (``restore_archive``'s ``files_in_archive``).

    Returns
    -------
    dict
        ``placed``: names copied by this function; ``in_zemax``: for each box the archive lists,
        its ``name``, ``bytes`` and ``sha256`` as found in ``boxes``.

    Raises
    ------
    RuntimeError
        If a box unpacked beside the lens file differs from the one of that name in ``boxes``, or
        a box the archive lists is not in ``boxes``.
    """
    placed = []
    for source in sorted(restored.rglob("*")):
        if source.suffix.lower() != BLACK_BOX_SUFFIX:
            continue
        target = boxes / source.name
        if not target.exists():
            boxes.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            placed.append(source.name)
        elif target.read_bytes() != source.read_bytes():
            raise RuntimeError(
                f"{target} differs from the {source.name} in the archive. Zemax would trace "
                "the one already there: move it aside, then run again."
            )

    in_zemax = []
    for name in files_in_archive:
        if Path(name).suffix.lower() != BLACK_BOX_SUFFIX:
            continue
        installed = boxes / Path(name).name
        if not installed.exists():
            raise RuntimeError(f"the archive lists {name}, but it is not in {boxes}")
        in_zemax.append(
            {
                "name": installed.name,
                "bytes": installed.stat().st_size,
                "sha256": sha256_of(installed),
            }
        )
    return {"placed": placed, "in_zemax": in_zemax}


def lens_file_in(restored: Path, name: str | None = None) -> Path:
    """The lens file unpacked from an archive.

    Parameters
    ----------
    restored : pathlib.Path
        The folder the archive was unpacked into.
    name : str, optional
        The file's name (``zmx`` in the settings). Without it, the archive must hold one lens file.

    Raises
    ------
    RuntimeError
        If there is not exactly one such file.
    """
    files = [path for path in restored.rglob("*") if path.suffix.lower() in LENS_FILE_SUFFIXES]
    if name is not None:
        files = [path for path in files if path.name == name]
    if len(files) != 1:
        found = sorted(path.name for path in restored.rglob("*"))
        wanted = name or "one lens file"
        raise RuntimeError(f"expected {wanted} in the archive; it holds {found}")
    return files[0]


@contextlib.contextmanager
def opened_lens_file(
    zos: Any, oss: Any, design_dir: Path, settings: dict[str, Any]
) -> Iterator[tuple[Path, dict[str, Any] | None]]:
    """The lens file of a design, unpacked from its archive first if it has one.

    Used as ``with opened_lens_file(...) as (source, archive):``. For a design without ``zar``,
    ``source`` is ``design_dir / settings["zmx"]`` and ``archive`` is None. Otherwise the archive
    is unpacked into a temporary folder, its black boxes are checked, and ``archive`` records
    what was done (with the archive's SHA-256). Zemax is given a new, empty system on the way
    out, so that it lets go of the unpacked files before they are removed.

    Raises
    ------
    SystemExit
        If the archive is missing (``vendor_file_problem``), cannot be unpacked, or a black box
        it lists is not in Zemax's folder.
    """
    if "zar" not in settings:
        yield design_dir / settings["zmx"], None
        return
    problem = vendor_file_problem(design_dir, settings)
    if problem:
        raise SystemExit(problem)
    archive = design_dir / settings["zar"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        restored = Path(temporary) / "restored"
        restored.mkdir()
        try:
            record = {"zar": settings["zar"], "zar_sha256": sha256_of(archive)}
            record.update(restore_archive(oss, archive, restored))
            record["black_boxes"] = black_boxes_for_zemax(
                restored, black_box_folder(zos), record["files_in_archive"]
            )
            source = lens_file_in(restored, settings["zmx"])
            # A copy beside the archive (git-ignored), for Optiland to be tried on the file as
            # authored (``blackbox/compare_zemax.py``): it cannot be read out of the archive
            # without Zemax.
            kept = design_dir / "vendor" / source.name
            if not kept.exists():
                shutil.copyfile(source, kept)
                record["lens_file_kept"] = f"vendor/{source.name}"
        except RuntimeError as error:
            oss.new()
            raise SystemExit(f"{archive.name}: {error}") from error
        try:
            yield source, record
        finally:
            oss.new()
