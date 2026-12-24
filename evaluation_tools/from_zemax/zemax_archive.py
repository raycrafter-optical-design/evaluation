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

Some vendors (Pacific Optica's Cousa) give no archive but a loose lens file, its black box and
its ``.ZDA``. The design then names them in ``zemax_analyses.json``: ``zmx`` (relative to the
design folder, in ``vendor/``), ``zbb``, optionally ``zda``, ``zbb_source`` (the download page)
and ``vendor_sha256`` (the SHA-256 of each file, by key, checked before a run). The lens file and
``.ZDA`` are copied to a temporary folder (Zemax writes beside the file it loads, and the vendor's
copy is never touched) and the ``.ZBB`` is given to Zemax by the same rule as an archive's: placed
in ``BlackBoxes`` if absent, never replacing one of the same name, and refused if that differs.

A bench made in RayCrafter with a vendor's black box on it (``cousa_with_*_scan_engine``) has no
vendor files of its own: its settings' ``black_box_files`` name, for each box, the black-box design
(``../../blackbox/Cousa``) whose ``vendor/`` holds them. Its exported ``.zmx`` has a placeholder in
the box's place, and ``opened_lens_file`` gives Zemax that file with the vendor's surfaces spliced
in (``black_box_splice.py``), the box given to Zemax by the same rule, and records both. A
bench may have several boxes (``scan_system_SL50_TL200_Cousa``), and may use a lens's other file
(its "Forward" archive) for one turned round: ``vendor_designs`` says how.

Nothing here reads or alters the contents of a black box.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from evaluation_tools.from_zemax import black_box_splice

BLACK_BOX_SUFFIX = ".zbb"
LENS_FILE_SUFFIXES = (".zmx", ".zos")
LOOSE_FILE_KEYS = ("zmx", "zbb", "zda")  # a loose vendor download's files, by settings key
# A design made in RayCrafter with a black box on its bench: {part number: the black-box design
# that holds the vendor's files}. Its exported ``.zmx`` has a placeholder for each box.
BOX_FILES_KEY = "black_box_files"


def is_black_box(settings: dict[str, Any]) -> bool:
    """Whether a design's settings are of a vendor's black-box lens: an archive or loose files."""
    return "zar" in settings or "zbb" in settings


def loose_file_paths(design_dir: Path, settings: dict[str, Any]) -> dict[str, Path]:
    """The vendor's loose files a design names (``zmx``, ``zbb``, ``zda``), by settings key."""
    return {key: design_dir / settings[key] for key in LOOSE_FILE_KEYS if key in settings}


def sha256_of(path: Path) -> str:
    """The SHA-256 of a file, as hex: which archive made a run."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def vendor_file_problem(design_dir: Path, settings: dict[str, Any]) -> str | None:
    """Why a design's vendor files cannot be used, or None if they can (or the design has none).

    Parameters
    ----------
    design_dir : pathlib.Path
        The design folder.
    settings : dict
        Its ``zemax_analyses.json``.

    Returns
    -------
    str or None
        A message that says where to download a missing file, or which file is not the one the
        design was made with (``vendor_sha256``).
    """
    if BOX_FILES_KEY in settings:
        return box_files_problem(design_dir, settings)
    if "zar" in settings:
        archive = design_dir / settings["zar"]
        if archive.exists():
            return None
        source = settings.get("zar_source", "the vendor")
        return (
            f"{archive} is missing. Vendor files are not kept in git: download the archive from "
            f"{source} and save it there."
        )
    if "zbb" not in settings:
        return None
    paths = loose_file_paths(design_dir, settings)
    missing = [path for path in paths.values() if not path.is_file()]
    if missing:
        source = settings.get("zbb_source", "the vendor")
        return (
            f"{', '.join(str(path) for path in missing)} missing. Vendor files are not kept in "
            f"git: download them from {source} and save them there."
        )
    for key, expected in settings.get("vendor_sha256", {}).items():
        if key not in paths:
            return f"vendor_sha256 names {key!r}, which the settings have no file for"
        found = sha256_of(paths[key])
        if found != expected:
            return (
                f"{paths[key]} is not the file this design was made with (SHA-256 {found}, "
                f"expected {expected}). Nothing was analysed: the vendor may have changed it."
            )
    return None


def has_spliced_box(settings: dict[str, Any]) -> bool:
    """Whether Zemax is given the design's export with a vendor's black box spliced in. A lens
    file Zemax saves of it holds the vendor's surfaces, so the run does not keep one."""
    return BOX_FILES_KEY in settings


def vendor_designs(design_dir: Path, settings: dict[str, Any]) -> dict[str, tuple[Path, dict]]:
    """The black-box designs a bench's boxes come from: part number -> (folder, its settings).

    A part's entry is the black-box design's folder, relative to the bench's. Where the bench
    uses the vendor's other file of the same lens (a tube lens turned round, whose placeholder is
    named for the part with ``black_box_splice.TURNED_ROUND_SUFFIX``), the entry is instead
    ``{"design": folder, "zar": ..., "zmx": ...}``: the archive and the lens file inside it, in
    that design's ``vendor/``, are used in place of the ones its own settings name.

    Raises
    ------
    SystemExit
        If a named design has no ``zemax_analyses.json`` or is not a black-box design.
    """
    found = {}
    for part, entry in settings[BOX_FILES_KEY].items():
        relative = entry["design"] if isinstance(entry, dict) else entry
        folder = Path(os.path.normpath(design_dir / relative))
        path = folder / "zemax_analyses.json"
        if not path.is_file():
            raise SystemExit(f"{BOX_FILES_KEY}: {part} is from {folder}, which has no {path.name}")
        vendor_settings = json.loads(path.read_text(encoding="utf-8"))
        if not is_black_box(vendor_settings):
            raise SystemExit(f"{BOX_FILES_KEY}: {folder.name} names no vendor files for {part}")
        if isinstance(entry, dict):
            vendor_settings = vendor_settings | {
                key: value for key, value in entry.items() if key != "design"
            }
        found[part] = (folder, vendor_settings)
    return found


def box_files_problem(design_dir: Path, settings: dict[str, Any]) -> str | None:
    """Why the vendor files of a bench's black boxes cannot be used, or None if they can."""
    for part, (folder, vendor_settings) in vendor_designs(design_dir, settings).items():
        problem = vendor_file_problem(folder, vendor_settings)
        if problem:
            return f"{part}: {problem}"
    return None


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


def file_record(path: Path) -> dict[str, Any]:
    """A file's name, size and SHA-256, for ``run.json``."""
    return {"name": path.name, "bytes": path.stat().st_size, "sha256": sha256_of(path)}


def stage_loose_files(
    design_dir: Path, settings: dict[str, Any], folder: Path
) -> tuple[Path, Path, dict[str, Any]]:
    """Copy a loose vendor download to ``folder`` and say what Zemax is given.

    The lens file and the ``.ZDA`` are copied into ``folder / "lens"``, the ``.ZBB`` into
    ``folder / "box"`` (the staging place ``black_boxes_for_zemax`` takes it from).

    Returns
    -------
    tuple
        The lens folder, the box folder, and the record of the three files copied (name, size
        and SHA-256 of each, by settings key, as found in the design's ``vendor/``).
    """
    lens_folder, box_folder = folder / "lens", folder / "box"
    lens_folder.mkdir(parents=True)
    box_folder.mkdir()
    record = {}
    for key, path in loose_file_paths(design_dir, settings).items():
        shutil.copyfile(path, (box_folder if key == "zbb" else lens_folder) / path.name)
        record[key] = file_record(path)
    return lens_folder, box_folder, record


def stage_vendor_lens_file(
    zos: Any, oss: Any, design_dir: Path, settings: dict[str, Any], folder: Path
) -> tuple[Path, dict[str, Any]]:
    """The vendor's lens file of a black-box design, unpacked or copied into ``folder``, with its
    black box given to Zemax, and the record of what was done.

    Raises
    ------
    SystemExit
        If the archive cannot be unpacked, or a black box is not in Zemax's folder or differs
        from the vendor's of the same name. Zemax is then given a new, empty system.
    """
    name = Path(settings["zar"] if "zar" in settings else settings["zbb"]).name
    try:
        if "zar" in settings:
            archive = design_dir / settings["zar"]
            restored = folder / "restored"
            restored.mkdir()
            record = {"zar": settings["zar"], "zar_sha256": sha256_of(archive)}
            record.update(restore_archive(oss, archive, restored))
            listed = record["files_in_archive"]
            box_source = restored
        else:
            restored, box_source, loose = stage_loose_files(design_dir, settings, folder)
            record = {"loose_files": loose}
            listed = [Path(settings["zbb"]).name]
        record["black_boxes"] = black_boxes_for_zemax(box_source, black_box_folder(zos), listed)
        return lens_file_in(restored, Path(settings["zmx"]).name), record
    except RuntimeError as error:
        oss.new()
        raise SystemExit(f"{name}: {error}") from error


def spliced_lens_file(
    zos: Any, oss: Any, design_dir: Path, settings: dict[str, Any], folder: Path
) -> tuple[Path, dict[str, Any]]:
    """The design's exported file with the vendor's surfaces in place of each box's placeholder,
    written to ``folder``, and the record of the vendor files used and of the file made."""
    exported = design_dir / settings["zmx"]
    text = black_box_splice.read_zmx_text(exported)
    wanted = settings[BOX_FILES_KEY]
    if sorted(black_box_splice.placeholder_parts(text)) != sorted(wanted):
        raise SystemExit(
            f"{exported.name} has placeholders for {black_box_splice.placeholder_parts(text)}, "
            f"the settings' {BOX_FILES_KEY} name {sorted(wanted)}"
        )
    records = {}
    for number, (part, (vendor_dir, vendor_settings)) in enumerate(
        vendor_designs(design_dir, settings).items()
    ):
        staging = folder / f"box_{number}"
        staging.mkdir()
        source, record = stage_vendor_lens_file(zos, oss, vendor_dir, vendor_settings, staging)
        try:
            text = black_box_splice.spliced(text, black_box_splice.read_zmx_text(source), part)
        except ValueError as error:
            oss.new()
            raise SystemExit(f"{exported.name}: {error}") from error
        records[part] = {"vendor_design": wanted[part], **record}
    merged = folder / exported.name
    merged.write_text(text, encoding="utf-8", newline="\n")
    return merged, {"black_box_files": records, "spliced": file_record(merged)}


@contextlib.contextmanager
def opened_lens_file(
    zos: Any, oss: Any, design_dir: Path, settings: dict[str, Any]
) -> Iterator[tuple[Path, dict[str, Any] | None]]:
    """The lens file of a design, unpacked from its archive (or copied from its loose vendor
    files) first if it has one, or with its black boxes' vendor surfaces spliced in.

    Used as ``with opened_lens_file(...) as (source, archive):``. For a design without ``zar``
    or ``zbb``, ``source`` is ``design_dir / settings["zmx"]`` and ``archive`` is None. For an
    archive it is unpacked into a temporary folder, its black boxes are checked, and ``archive``
    records what was done (with the archive's SHA-256). For loose files (``zbb``), ``archive``
    has ``loose_files`` (name, size and SHA-256 of each file) instead of ``zar``. Either way
    ``black_boxes`` records the box Zemax will trace. For a bench with black boxes
    (``black_box_files``) ``source`` is the exported file with the vendor's surfaces spliced in
    (a temporary file), and ``archive`` has one such record for each box and ``spliced``, the
    name, size and SHA-256 of the file Zemax is given. Zemax is given a new, empty system on the
    way out, so that it lets go of the files before they are removed.

    Raises
    ------
    SystemExit
        If a vendor file is missing or not the one the design names (``vendor_file_problem``),
        the archive cannot be unpacked, a black box is not in Zemax's folder or differs from
        the vendor's of the same name, or an exported file has a placeholder the settings do not
        account for (or the settings name one it has not).
    """
    if BOX_FILES_KEY not in settings and not is_black_box(settings):
        exported = design_dir / settings["zmx"]
        if exported.is_file() and black_box_splice.has_placeholder(
            black_box_splice.read_zmx_text(exported)
        ):
            raise SystemExit(
                f"{exported.name} has a black box's placeholder, and the settings have no "
                f"{BOX_FILES_KEY}: Zemax would trace a plain gap."
            )
        yield exported, None
        return
    problem = vendor_file_problem(design_dir, settings)
    if problem:
        raise SystemExit(problem)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary)
        if BOX_FILES_KEY in settings:
            source, record = spliced_lens_file(zos, oss, design_dir, settings, folder)
        else:
            source, record = stage_vendor_lens_file(zos, oss, design_dir, settings, folder)
        try:
            yield source, record
        finally:
            oss.new()
