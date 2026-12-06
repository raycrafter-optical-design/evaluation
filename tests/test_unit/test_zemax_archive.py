"""Tests of opening a design from a vendor archive (``zemax_archive``), with a stand-in for Zemax."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from evaluation_tools.from_zemax import zemax_archive, zemax_settings

LENS_FILE = "Lens_BB.ZMX"
ARCHIVE_CONTENTS = {LENS_FILE: b"lens", "Lens.ZBB": b"box", "COATING.DAT": b"coatings"}


class FakeRestoreTool:
    """Zemax's archive tool, as OpticStudio 24.1.3 behaved (2026-12-05): the lens file goes to
    the output folder, but the black box and the other data files go to Zemax's own data folders,
    and a file of the same name already there is kept (no overwrite)."""

    def __init__(self, data_folder: Path) -> None:
        self.data_folder = data_folder
        self.NumberOfFilesInArchive = len(ARCHIVE_CONTENTS)
        self.ErrorMessage = None
        self.closed = False

    def SetFileName(self, name: str) -> bool:  # noqa: N802 (Zemax's names)
        return Path(name).exists()

    def GetFileNameInArchive(self, index: int) -> str:  # noqa: N802
        return list(ARCHIVE_CONTENTS)[index]

    def SetOutputFolder(self, folder: str) -> None:  # noqa: N802
        self.folder = Path(folder)

    def SetFilesNoOverwrite(self) -> None:  # noqa: N802
        pass

    def RunAndWaitForCompletion(self) -> None:  # noqa: N802
        for name, content in ARCHIVE_CONTENTS.items():
            if name.endswith(".ZBB"):
                target = self.data_folder / "BlackBoxes" / name
                target.parent.mkdir(parents=True, exist_ok=True)
            elif name.endswith(".DAT"):
                target = self.data_folder / "Coatings" / name
                target.parent.mkdir(parents=True, exist_ok=True)
            else:
                target = self.folder / name
            if not target.exists():
                target.write_bytes(content)

    def Close(self) -> None:  # noqa: N802
        self.closed = True


class FakeSystem:
    """The optical system: its tools, and how often it was emptied."""

    def __init__(self, data_folder: Path) -> None:
        self.tool = FakeRestoreTool(data_folder)
        self.Tools = SimpleNamespace(OpenRestoreZAR=lambda: self.tool)
        self.emptied = 0

    def new(self) -> None:
        self.emptied += 1


def archive_design(tmp_path: Path) -> tuple[Path, dict]:
    """A design folder whose archive is in ``vendor/``."""
    design = tmp_path / "designs" / "blackbox" / "Lens"
    (design / "vendor").mkdir(parents=True)
    (design / "vendor" / "Lens.zar").write_bytes(b"archive")
    settings = {
        "zar": "vendor/Lens.zar",
        "zar_source": "https://example.com/lens",
        "zmx": LENS_FILE,
    }
    return design, settings


def test_a_missing_archive_says_where_to_download_it(tmp_path):
    design, settings = archive_design(tmp_path)
    assert zemax_archive.vendor_file_problem(design, settings) is None
    (design / "vendor" / "Lens.zar").unlink()
    problem = zemax_archive.vendor_file_problem(design, settings)
    assert "https://example.com/lens" in problem and "not kept in git" in problem
    assert zemax_archive.vendor_file_problem(design, {"zmx": LENS_FILE}) is None


def test_a_box_unpacked_beside_the_lens_is_placed_once_and_never_replaced(tmp_path):
    restored, boxes = tmp_path / "restored", tmp_path / "BlackBoxes"
    restored.mkdir()
    (restored / "Lens.ZBB").write_bytes(b"box")
    (restored / LENS_FILE).write_bytes(b"lens")
    listed = [LENS_FILE, "Lens.ZBB"]

    found = zemax_archive.black_boxes_for_zemax(restored, boxes, listed)
    assert found["placed"] == ["Lens.ZBB"]
    assert found["in_zemax"] == [
        {"name": "Lens.ZBB", "bytes": 3, "sha256": zemax_archive.sha256_of(boxes / "Lens.ZBB")}
    ]
    assert zemax_archive.black_boxes_for_zemax(restored, boxes, listed)["placed"] == []

    (boxes / "Lens.ZBB").write_bytes(b"another vendor's box of the same name")
    with pytest.raises(RuntimeError, match="differs"):
        zemax_archive.black_boxes_for_zemax(restored, boxes, listed)
    assert (boxes / "Lens.ZBB").read_bytes() == b"another vendor's box of the same name"


def test_a_box_the_archive_lists_must_be_in_zemax(tmp_path):
    restored, boxes = tmp_path / "restored", tmp_path / "BlackBoxes"
    restored.mkdir()
    with pytest.raises(RuntimeError, match="not in"):
        zemax_archive.black_boxes_for_zemax(restored, boxes, [LENS_FILE, "Lens.ZBB"])
    assert zemax_archive.black_boxes_for_zemax(restored, boxes, [LENS_FILE])["in_zemax"] == []


def test_the_lens_file_is_found_by_name_or_alone(tmp_path):
    (tmp_path / "a.zmx").write_bytes(b"")
    assert zemax_archive.lens_file_in(tmp_path).name == "a.zmx"
    (tmp_path / "b.ZMX").write_bytes(b"")
    assert zemax_archive.lens_file_in(tmp_path, "b.ZMX").name == "b.ZMX"
    with pytest.raises(RuntimeError, match="expected one lens file"):
        zemax_archive.lens_file_in(tmp_path)
    with pytest.raises(RuntimeError, match="c.zmx"):
        zemax_archive.lens_file_in(tmp_path, "c.zmx")


def test_a_design_is_opened_from_its_archive_and_zemax_lets_go(tmp_path):
    design, settings = archive_design(tmp_path)
    data_folder = tmp_path / "Zemax"
    zos = SimpleNamespace(Application=SimpleNamespace(ZemaxDataDir=str(data_folder)))
    oss = FakeSystem(data_folder)

    with zemax_archive.opened_lens_file(zos, oss, design, settings) as (source, record):
        assert source.name == LENS_FILE and source.read_bytes() == b"lens"
        assert oss.emptied == 0

    assert oss.emptied == 1 and oss.tool.closed
    assert record["zar"] == "vendor/Lens.zar"
    assert record["zar_sha256"] == zemax_archive.sha256_of(design / "vendor" / "Lens.zar")
    assert record["files_in_archive"] == list(ARCHIVE_CONTENTS)
    # Zemax installed the box itself; what is recorded is the box it will trace
    assert record["black_boxes"]["placed"] == []
    installed = data_folder / "BlackBoxes" / "Lens.ZBB"
    assert record["black_boxes"]["in_zemax"][0]["sha256"] == zemax_archive.sha256_of(installed)


def test_a_design_without_an_archive_uses_its_own_file(tmp_path):
    with zemax_archive.opened_lens_file(None, None, tmp_path, {"zmx": "x.zmx"}) as opened:
        assert opened == (tmp_path / "x.zmx", None)


def test_settings_of_an_archive_design_load_without_the_vendor_file(tmp_path):
    design, settings = archive_design(tmp_path)
    (design / "vendor" / "Lens.zar").unlink()  # as on a fresh clone or in CI
    (design / zemax_settings.SETTINGS_FILE).write_text(
        '{"zar": "vendor/Lens.zar", "zmx": "Lens_BB.ZMX", "sampling": {}}', encoding="utf-8"
    )
    assert zemax_settings.load_settings(design)["zmx"] == LENS_FILE


# ---- A loose download (Pacific Optica's Cousa): lens file, black box and .ZDA, no archive ----


def loose_design(tmp_path: Path) -> tuple[Path, dict]:
    """A design folder whose lens file, box and .ZDA are loose in ``vendor/``."""
    design = tmp_path / "designs" / "blackbox" / "Loose"
    (design / "vendor").mkdir(parents=True)
    files = {
        "zmx": ("Loose.zmx", b"lens"),
        "zbb": ("Loose.ZBB", b"box"),
        "zda": ("Loose.ZDA", b"d"),
    }
    settings = {"zbb_source": "https://example.com/loose.zip"}
    for key, (name, content) in files.items():
        (design / "vendor" / name).write_bytes(content)
        settings[key] = f"vendor/{name}"
    return design, settings


def stand_in_zemax(tmp_path: Path) -> tuple[SimpleNamespace, FakeSystem]:
    data_folder = tmp_path / "Zemax"
    zos = SimpleNamespace(Application=SimpleNamespace(ZemaxDataDir=str(data_folder)))
    return zos, FakeSystem(data_folder)


def test_a_loose_download_is_a_black_box_design_without_an_archive(tmp_path):
    design, settings = loose_design(tmp_path)
    assert zemax_archive.is_black_box(settings)
    assert zemax_archive.is_black_box({"zar": "vendor/x.zar"})
    assert not zemax_archive.is_black_box({"zmx": "x.zmx"})
    assert zemax_archive.vendor_file_problem(design, settings) is None
    (design / "vendor" / "Loose.ZBB").unlink()
    problem = zemax_archive.vendor_file_problem(design, settings)
    assert "Loose.ZBB" in problem and "https://example.com/loose.zip" in problem


def test_a_loose_file_that_is_not_the_one_the_design_was_made_with_is_refused(tmp_path):
    design, settings = loose_design(tmp_path)
    right = zemax_archive.sha256_of(design / "vendor" / "Loose.ZBB")
    settings["vendor_sha256"] = {"zbb": right}
    assert zemax_archive.vendor_file_problem(design, settings) is None
    (design / "vendor" / "Loose.ZBB").write_bytes(b"a newer box")
    assert "not the file this design was made with" in zemax_archive.vendor_file_problem(
        design, settings
    )
    settings["vendor_sha256"] = {"zip": right}
    assert "no file for" in zemax_archive.vendor_file_problem(design, settings)


def test_loose_files_are_copied_and_the_box_is_placed_and_recorded(tmp_path):
    design, settings = loose_design(tmp_path)
    zos, oss = stand_in_zemax(tmp_path)

    with zemax_archive.opened_lens_file(zos, oss, design, settings) as (source, record):
        assert source.name == "Loose.zmx" and source.read_bytes() == b"lens"
        assert source.parent != design / "vendor"  # Zemax writes beside it: never the vendor's
        assert (source.parent / "Loose.ZDA").read_bytes() == b"d"
        assert oss.emptied == 0

    assert oss.emptied == 1
    assert (design / "vendor" / "Loose.zmx").read_bytes() == b"lens"  # untouched
    installed = tmp_path / "Zemax" / "BlackBoxes" / "Loose.ZBB"
    assert installed.read_bytes() == b"box"
    assert record["black_boxes"]["placed"] == ["Loose.ZBB"]
    assert record["black_boxes"]["in_zemax"] == [
        {"name": "Loose.ZBB", "bytes": 3, "sha256": zemax_archive.sha256_of(installed)}
    ]
    assert set(record["loose_files"]) == {"zmx", "zbb", "zda"}
    assert record["loose_files"]["zmx"]["sha256"] == zemax_archive.sha256_of(
        design / "vendor" / "Loose.zmx"
    )
    assert "zar" not in record


def test_a_different_box_of_the_same_name_in_zemax_stops_a_loose_run(tmp_path):
    design, settings = loose_design(tmp_path)
    zos, oss = stand_in_zemax(tmp_path)
    other = tmp_path / "Zemax" / "BlackBoxes" / "Loose.ZBB"
    other.parent.mkdir(parents=True)
    other.write_bytes(b"another vendor's box")

    with pytest.raises(SystemExit, match="differs"):
        with zemax_archive.opened_lens_file(zos, oss, design, settings):
            raise AssertionError("must not be opened")
    assert other.read_bytes() == b"another vendor's box"
    assert oss.emptied == 1

    other.write_bytes(b"box")  # the same box already there is kept, and recorded
    with zemax_archive.opened_lens_file(zos, oss, design, settings) as (_, record):
        assert record["black_boxes"]["placed"] == []
        assert record["black_boxes"]["in_zemax"][0]["bytes"] == 3


def test_settings_of_a_loose_design_load_without_the_vendor_files(tmp_path):
    design, settings = loose_design(tmp_path)
    for path in (design / "vendor").iterdir():
        path.unlink()  # as on a fresh clone or in CI
    settings["sampling"] = {}
    (design / zemax_settings.SETTINGS_FILE).write_text(
        __import__("json").dumps(settings), encoding="utf-8"
    )
    assert zemax_settings.load_settings(design)["zmx"] == "vendor/Loose.zmx"
