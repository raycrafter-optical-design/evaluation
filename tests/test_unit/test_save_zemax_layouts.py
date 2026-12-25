"""The Zemax PC's script that saves pictures of the layout: what it leaves behind."""

import json
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from evaluation_tools.from_raycrafter.export_record import fingerprint
from evaluation_tools.from_zemax import save_zemax_layouts
from evaluation_tools.pages import blackbox_page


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


UNFOLDS = {"zar": "vendor/x.zar", "own_fields": {"unfold_before_box": True, "fields_y": [0, 20]}}


class StandInZemax:
    """OpticStudio as far as ``save_box_pictures`` uses it; ``works`` says which picture it can
    save, given the state (the changes made since the file was loaded) and the kind of view."""

    def __init__(self, monkeypatch, works):
        self.state: list[str] = []
        self.Tools = SimpleNamespace(CurrentTool=None)

        def save(kind, path):
            if not works(kind, self.state):
                self.Tools.CurrentTool = SimpleNamespace(ErrorMessage="no 2D", Close=lambda: None)
                raise RuntimeError("The system viewer export tool failed to run.")
            path.write_bytes(b"png")

        script = save_zemax_layouts
        monkeypatch.setattr(script, "save_cross_section", lambda oss, path: save("2D", path))
        monkeypatch.setattr(script, "save_view", lambda oss, angles, path: save("3D", path))
        monkeypatch.setattr(script, "unfold_scanner", lambda *a: self.state.append("unfolded"))
        monkeypatch.setattr(script, "set_own_fields", lambda run: self.state.append("fields"))

    def load(self, source):
        self.state.clear()

    def update_status(self):
        return ""


def pictures(zemax, settings, folder) -> tuple[dict, list[str]]:
    record: dict = {}
    failed = save_zemax_layouts.save_box_pictures(None, zemax, Path("x"), settings, folder, record)
    return record, failed


def test_every_picture_of_a_box_behind_mirrors_is_tried_and_its_outcome_kept(monkeypatch, tmp_path):
    zemax = StandInZemax(monkeypatch, lambda kind, state: "fields" in state or kind == "3D")

    record, failed = pictures(zemax, UNFOLDS, tmp_path)

    saved = ["cross_section_unfolded", "side_view_3d", "side_view_3d_unfolded"]
    assert failed == [] and record["views_saved"] == saved
    assert sorted(path.stem for path in tmp_path.glob("*.png")) == sorted(saved)
    first = record["attempts"][0]
    assert first["name"] == "cross_section" and not first["worked"]
    assert first["zemax_message"] == "no 2D"
    assert len(record["attempts"]) == len(save_zemax_layouts.BOX_ATTEMPTS)


def test_a_box_with_no_mirrors_stops_at_the_first_picture_that_works(monkeypatch, tmp_path):
    record, failed = pictures(StandInZemax(monkeypatch, lambda *a: True), {"zar": "x"}, tmp_path)
    assert failed == [] and record["views_saved"] == ["cross_section"]


def test_a_box_zemax_will_not_draw_at_all_is_a_failure(monkeypatch, tmp_path):
    record, failed = pictures(StandInZemax(monkeypatch, lambda *a: False), UNFOLDS, tmp_path)
    assert failed and record["views_saved"] == [] and not list(tmp_path.glob("*.png"))


def test_the_page_says_when_the_picture_is_of_the_unfolded_file(tmp_path):
    folder = tmp_path / "Zemax_layouts"
    folder.mkdir()
    for name in ("cross_section_unfolded", "side_view_3d"):
        Image.new("RGB", (100, 140), "white").save(folder / f"{name}.png")

    def page(saved: list[str]) -> str:
        (folder / "layouts.json").write_text(json.dumps({"views_saved": saved}))
        return blackbox_page.layouts_html(tmp_path)

    assert "not the file as authored" in page(["cross_section_unfolded", "side_view_3d"])
    side = page(["side_view_3d"])
    assert "not the file as authored" not in side and "3D layout from the side" in side
    assert "not been saved yet" in page([])
