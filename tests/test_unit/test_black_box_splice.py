"""Tests of a bench's black box in a ``.zmx``: the placeholder RayCrafter's export gets, and the
vendor's surfaces put in its place before Zemax loads the file (``black_box_splice``,
``from_raycrafter/black_box_export``, ``zemax_archive.opened_lens_file``)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from evaluation_tools.from_zemax import black_box_splice as splice
from evaluation_tools.from_zemax import zemax_archive

PART = "Maker Box"
LENS_SURFACES = [
    "SURF 0",
    "  TYPE STANDARD",
    "  DISZ INFINITY",
    "SURF 1",
    "  TYPE STANDARD",
    "  STOP",
    "  DISZ 50.0",
    "SURF 2",
    "  TYPE PARAXIAL",
    "  DISZ 150.0",
    "  PARM 1 50.0",
]
IMAGE = ["SURF {n}", "  TYPE STANDARD", "  DISZ 0.0"]


def exported_text(gap_after_box_mm: float = 20.0) -> str:
    """A file as ``black_box_export`` writes it: a lens, the box's placeholder, the image."""
    blocks = splice.split_surfaces("\n".join(LENS_SURFACES) + "\n")[1]
    blocks = [*blocks, *splice.placeholder_blocks(PART, 3, (-1.0, 65.0, gap_after_box_mm))]
    blocks.append([line.format(n=6) for line in IMAGE])
    return splice.joined(["VERS 240000", "ENPD 5.0"], blocks, [])


VENDOR = """VERS 220726 2908 129307 L129307
MODE SEQ
SURF 0
  SSID 0
  TYPE STANDARD
  DISZ INFINITY
SURF 1
  SSID 1
  COMM Back Aperture plane
  STOP
  TYPE STANDARD
  SLAB 3
  DISZ -1
  CLAP 0 10.0 0
SURF 2
  SSID 2
  COMM Box.ZBB
  TYPE BLACKBOX
  DISZ 65
  CLAP 0 21.6 0
SURF 3
  SSID 12
  TYPE STANDARD
  SLAB 46
  DISZ 20.0
SURF 4
  SSID 13
  TYPE STANDARD
  DISZ 0
RANG 6 2 0 0 0 1 0 0 0 0
"""


def test_the_placeholder_is_three_flat_surfaces_in_front_of_the_image():
    text = exported_text()
    assert splice.placeholder_parts(text) == [PART]
    assert splice.has_placeholder(text)
    assert not splice.has_placeholder("\n".join(LENS_SURFACES) + "\n")
    blocks = splice.split_surfaces(text)[1]
    assert [splice.thickness_of(block) for block in blocks[3:6]] == [-1.0, 65.0, 20.0]
    assert [block[0] for block in blocks] == [f"SURF {n}" for n in range(7)]


def test_the_vendors_surfaces_replace_the_placeholder_and_the_stop_stays_where_it_was():
    merged = splice.spliced(exported_text(gap_after_box_mm=18.5), VENDOR, PART)
    header, blocks, trailer = splice.split_surfaces(merged)
    assert header == ["VERS 240000", "ENPD 5.0"] and trailer == []
    assert [block[0] for block in blocks] == [f"SURF {n}" for n in range(7)]
    assert [splice.value_of(block, "TYPE") for block in blocks][2:] == [
        "PARAXIAL",
        "STANDARD",
        "BLACKBOX",
        "STANDARD",
        "STANDARD",
    ]
    assert splice.comment_of(blocks[4]) == "Box.ZBB"
    assert splice.thickness_of(blocks[5]) == 18.5  # the placeholder's gap, not the vendor's 20
    assert merged.count("\n  STOP") == 1 and "STOP" in "".join(blocks[1])  # the bench's own
    assert "SSID" not in merged and "SLAB 3" not in merged and "RANG" not in merged
    assert "CLAP 0 10.0 0" in merged  # the vendor's aperture stays
    assert not splice.has_placeholder(merged)


def test_a_vendor_file_with_other_geometry_than_raycrafters_box_is_refused():
    with pytest.raises(ValueError, match="box.*65.0 mm.*RayCrafter's box 64"):
        splice.spliced(exported_text().replace("DISZ 65.0", "DISZ 64.0"), VENDOR, PART)
    with pytest.raises(ValueError, match="back aperture plane.*-1"):
        splice.spliced(exported_text().replace("DISZ -1.0", "DISZ -2.0"), VENDOR, PART)


def test_a_file_without_the_placeholder_or_a_vendor_file_without_a_box_is_refused():
    with pytest.raises(ValueError, match="no placeholder for Other"):
        splice.spliced(exported_text(), VENDOR, "Other")
    with pytest.raises(ValueError, match="one black-box surface"):
        splice.spliced(exported_text(), VENDOR.replace("TYPE BLACKBOX", "TYPE STANDARD"), PART)


def test_a_utf16_vendor_file_is_read_as_text(tmp_path):
    path = tmp_path / "vendor.zmx"
    path.write_bytes(VENDOR.replace("\n", "\r\n").encode("utf-16"))
    assert splice.read_zmx_text(path) == VENDOR
    plain = tmp_path / "plain.zmx"
    plain.write_bytes(b"VERS 1\r\nMODE SEQ\r\n")
    assert splice.read_zmx_text(plain) == "VERS 1\nMODE SEQ\n"


# ---- what make_zemax_reference gives Zemax


def stand_in_zemax(tmp_path: Path) -> tuple[SimpleNamespace, SimpleNamespace]:
    data_folder = tmp_path / "Zemax"
    zos = SimpleNamespace(Application=SimpleNamespace(ZemaxDataDir=str(data_folder)))
    emptied = SimpleNamespace(count=0)

    def new() -> None:
        emptied.count += 1

    return zos, SimpleNamespace(new=new, emptied=emptied)


def bench_design(tmp_path: Path) -> tuple[Path, dict]:
    """A design made in RayCrafter with a placeholder, and the black-box design its vendor files
    are in, as ``designs/from_raycrafter/<name>`` and ``designs/blackbox/Box`` are."""
    vendor = tmp_path / "designs" / "blackbox" / "Box"
    (vendor / "vendor").mkdir(parents=True)
    (vendor / "vendor" / "Box.zmx").write_bytes(VENDOR.encode("utf-16"))
    (vendor / "vendor" / "Box.ZBB").write_bytes(b"box")
    (vendor / "zemax_analyses.json").write_text(
        json.dumps({"zmx": "vendor/Box.zmx", "zbb": "vendor/Box.ZBB"}), encoding="utf-8"
    )
    design = tmp_path / "designs" / "from_raycrafter" / "bench"
    design.mkdir(parents=True)
    (design / "bench.zmx").write_text(exported_text(), encoding="utf-8")
    return design, {"zmx": "bench.zmx", zemax_archive.BOX_FILES_KEY: {PART: "../../blackbox/Box"}}


def test_zemax_is_given_the_exported_file_with_the_vendors_box_in_it(tmp_path):
    design, settings = bench_design(tmp_path)
    zos, oss = stand_in_zemax(tmp_path)
    assert zemax_archive.vendor_file_problem(design, settings) is None

    with zemax_archive.opened_lens_file(zos, oss, design, settings) as (source, record):
        merged = source.read_text(encoding="utf-8")
        assert source.parent != design and source.name == "bench.zmx"
        assert "TYPE BLACKBOX" in merged and not splice.has_placeholder(merged)
        assert record["spliced"]["sha256"] == zemax_archive.sha256_of(source)
        assert record["black_box_files"][PART]["vendor_design"] == "../../blackbox/Box"
        assert record["black_box_files"][PART]["black_boxes"]["placed"] == ["Box.ZBB"]
    assert (tmp_path / "Zemax" / "BlackBoxes" / "Box.ZBB").read_bytes() == b"box"
    assert oss.emptied.count == 1
    assert "BLACKBOX" not in (design / "bench.zmx").read_text(encoding="utf-8")  # untouched


def test_a_missing_or_changed_vendor_file_stops_the_bench_run(tmp_path):
    design, settings = bench_design(tmp_path)
    (tmp_path / "designs" / "blackbox" / "Box" / "vendor" / "Box.ZBB").unlink()
    assert "Box.ZBB" in zemax_archive.vendor_file_problem(design, settings)
    zos, oss = stand_in_zemax(tmp_path)
    with pytest.raises(SystemExit, match="Box.ZBB"):
        with zemax_archive.opened_lens_file(zos, oss, design, settings):
            raise AssertionError("must not be opened")


def test_a_placeholder_the_settings_do_not_account_for_stops_the_run(tmp_path):
    design, settings = bench_design(tmp_path)
    zos, oss = stand_in_zemax(tmp_path)
    plain = {"zmx": settings["zmx"]}
    with pytest.raises(SystemExit, match="placeholder"):
        with zemax_archive.opened_lens_file(zos, oss, design, plain):
            raise AssertionError("Zemax would trace a plain gap")
    other = {**settings, zemax_archive.BOX_FILES_KEY: {"Another": "../../blackbox/Box"}}
    with pytest.raises(SystemExit, match="placeholders for"):
        with zemax_archive.opened_lens_file(zos, oss, design, other):
            raise AssertionError("must not be opened")


def test_a_vendor_file_that_puts_the_box_elsewhere_stops_the_run_and_frees_zemax(tmp_path):
    design, settings = bench_design(tmp_path)
    (design / "bench.zmx").write_text(
        exported_text().replace("DISZ 65.0", "DISZ 60.0"), encoding="utf-8"
    )
    zos, oss = stand_in_zemax(tmp_path)
    with pytest.raises(SystemExit, match="vendor's file has 65.0 mm"):
        with zemax_archive.opened_lens_file(zos, oss, design, settings):
            raise AssertionError("must not be opened")
    assert oss.emptied.count == 1
