"""The Zemax PC's script that saves pictures of the layout: what it leaves behind."""

from evaluation_tools.from_raycrafter.export_record import fingerprint
from evaluation_tools.from_zemax import save_zemax_layouts


def test_the_recorded_hash_is_the_one_the_page_checks_whatever_the_line_endings(tmp_path) -> None:
    windows = tmp_path / "a.zmx"
    windows.write_bytes(b"VERS\r\nNAME\r\n")
    plain = tmp_path / "b.zmx"
    plain.write_bytes(b"VERS\nNAME\n")

    assert save_zemax_layouts.fingerprint(windows) == fingerprint(plain)


def test_pictures_of_an_earlier_run_do_not_remain(tmp_path) -> None:
    destination = tmp_path / "Zemax_layouts"
    destination.mkdir()
    (destination / "view_oblique.png").write_bytes(b"old")
    (destination / "layouts.json").write_text("old", encoding="utf-8")
    output = tmp_path / "output"
    output.mkdir()
    (output / "view_x0_y0.png").write_bytes(b"new")
    (output / "layouts.json").write_text("new", encoding="utf-8")

    save_zemax_layouts.replace_output(output, destination)

    assert sorted(path.name for path in destination.iterdir()) == ["layouts.json", "view_x0_y0.png"]
    assert (destination / "layouts.json").read_text(encoding="utf-8") == "new"
