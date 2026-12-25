"""Tests of the chessboard step for Zemax and of its figure (evaluation #176)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from types import SimpleNamespace

import matplotlib
import numpy as np
import pytest

matplotlib.use("Agg")

from evaluation_tools.from_zemax.zemax_image_simulation import (  # noqa: E402
    ANALYSES,
    analysis_values,
    chessboard_rows,
    ima_text,
    image_simulation_plan,
    largest_field,
    nearest_field_number,
    picture_width,
    run_one,
    settings_not_taken,
    write_bmp,
)
from evaluation_tools.from_zemax.zemax_settings import planned_systems  # noqa: E402
from evaluation_tools.image_simulation_figure import (  # noqa: E402
    RECORD,
    image_simulation_figure,
    read_bmp,
    top_row_first,
    zemax_images,
)


def test_picture_width_puts_the_corners_at_the_farthest_field() -> None:
    # As RayCrafter's default_picture_width: tan(half-width) = tan(farthest) / sqrt 2.
    width = picture_width("Angle", 10.0)
    half = math.radians(width / 2)
    assert math.hypot(math.tan(half), math.tan(half)) == pytest.approx(math.tan(math.radians(10)))
    assert picture_width("ObjectHeight", 2.0) == pytest.approx(2 * math.sqrt(2))
    with pytest.raises(ValueError):
        picture_width("Angle", 0.0)


def test_chessboard_is_raycrafters() -> None:
    from raycrafter.core.image_simulation import chessboard

    ours = np.array(chessboard_rows(8, 64))
    np.testing.assert_array_equal(ours, chessboard(8, 64)[:, :, 0] == 1)


def test_ima_has_its_size_then_one_line_a_row() -> None:
    lines = ima_text(squares=2, pixels=4).splitlines()
    assert lines == ["4", "9900", "9900", "0099", "0099"]


def test_bmp_is_written(tmp_path: Path) -> None:
    # Read back with Pillow (not needed to write it). 6 pixels: rows padded by 2 bytes.
    image_module = pytest.importorskip("PIL.Image")
    write_bmp(tmp_path / "board.bmp", squares=2, pixels=6)
    with image_module.open(tmp_path / "board.bmp") as image:
        assert image.size == (6, 6) and image.mode == "RGB"
        shown = np.array(image)[:, :, 0] == 255
    np.testing.assert_array_equal(shown, np.array(chessboard_rows(2, 6)))  # top row first


def test_plan_defaults_and_refusals() -> None:
    plan = image_simulation_plan({"image_simulation": {"reason": "x"}})
    assert plan["analyses"] == list(ANALYSES)
    with pytest.raises(SystemExit):
        image_simulation_plan({"image_simulation": {"analyses": ["image_simulation_huygens"]}})


def test_settings_given_to_zemax() -> None:
    plan = image_simulation_plan(
        {"image_simulation": {"settings": {"image_simulation_diffraction": {"PSFXPoints": 9}}}}
    )
    run = SimpleNamespace(wavelength=1)
    name, values = analysis_values("image_simulation_diffraction", plan, run, 4.0, 1, 2.0)
    assert name == "ImageSimulation"
    assert values["Aberrations"] == "Diffraction" and values["FieldHeight"] == 4.0
    assert values["PSFXPoints"] == 9
    name, values = analysis_values("geometric_image_analysis", plan, run, 4.0, 1, 2.0)
    assert name == "GeometricImageAnalysis"
    assert values["ImageSize"] == pytest.approx(4.4)


def test_nearest_field() -> None:
    system = {"fields": [{"x": 0, "y": 5}, {"x": 0, "y": 0}, {"x": 0, "y": 10}]}
    assert nearest_field_number(system) == 2


def test_it_is_an_added_step_like_pop() -> None:
    settings = {"own_fields": {}, "image_simulation": {}}
    assert planned_systems(settings) == ["own_fields", "image_simulation"]


def write_zemax_output(folder: Path) -> None:
    """A made-up run: a 4 x 4 board from Geometric Image Analysis and one Image Simulation."""
    folder.mkdir(parents=True)
    (folder / RECORD).write_text(
        json.dumps({"field_units": "deg", "picture_width": 4.0}), encoding="utf-8"
    )
    board = np.array(chessboard_rows(2, 4), dtype=float)
    lines = ["# min_x: -0.75", "# min_y: 0.75", "# dx: 0.5", "# dy: 0.5"]
    lines += [",".join(f"{value:g}" for value in row) for row in board]
    (folder / "geometric_image_analysis_grid.csv").write_text("\n".join(lines) + "\n")
    np.savez(
        folder / "image_simulation_geometric_rgb.npz",
        red=board * 255,
        green=board * 255,
        blue=board * 255,
        min_x=-0.75,
        min_y=-0.75,
        dx=0.5,
        dy=0.5,
    )


def test_zemax_images_are_read_in_mm(tmp_path: Path) -> None:
    write_zemax_output(tmp_path / "image_simulation")
    record, images = zemax_images(tmp_path / "image_simulation")
    assert record["picture_width"] == 4.0
    assert set(images) == {"geometric_image_analysis", "image_simulation_geometric"}
    assert images["geometric_image_analysis"][1] == pytest.approx((-1, 1, -1, 1))
    # Zemax's first row is the bottom, whatever the sign of min_y: turned over.
    values = np.array([[1.0], [2.0]])
    for min_y in (0.5, -0.5):
        shown, extent = top_row_first(values, {"min_x": 0, "min_y": min_y, "dx": 1, "dy": 1})
        assert shown[:, 0].tolist() == [2, 1] and extent == (-0.5, 0.5, -1, 1)


def test_zemax_panels_agree_on_the_top_left_square() -> None:
    # An image turns the board half a turn, which keeps the top-left square white; a flip in
    # one axis makes it black. All three of Zemax's panels must agree (Rob's run, 2026-12-14).
    from latest_zemax_output import latest_zemax_output

    design = Path(__file__).resolve().parents[2] / "designs/from_raycrafter/asphere_AL7560"
    folder = latest_zemax_output(design) / "image_simulation"
    record, images = zemax_images(folder)
    half = record["image_half_mm"]  # where the board's corner lands
    x, y = -half * 7 / 8, half * 7 / 8  # the middle of its top-left square
    for name, (values, (left, right, bottom, top)) in images.items():
        row = int((top - y) / (top - bottom) * values.shape[0])
        column = int((x - left) / (right - left) * values.shape[1])
        assert values[row, column] > 0.5 * np.nanmax(values), name


def fake_bench(reason: str = "") -> SimpleNamespace:
    """A stand-in for ``Bench`` with what the figure asks of it."""
    asked = {}

    def image_simulation(**options):
        asked.update(options)
        return SimpleNamespace(
            unavailable_reason=reason,
            image=np.ones((8, 8, 3)),
            half_width_mm=1.0,
            half_height_mm=1.0,
        )

    return SimpleNamespace(
        _state=lambda index: SimpleNamespace(has_finite_object=False),
        fields=[SimpleNamespace(wavelength_nm=555.0)],
        image_simulation=image_simulation,
        asked=asked,
    )


def test_the_figure_gives_raycrafter_zemaxs_width(tmp_path: Path) -> None:
    folder = tmp_path / "image_simulation"
    assert image_simulation_figure(fake_bench(), folder) is None  # no Zemax run yet
    write_zemax_output(folder)
    bench = fake_bench()
    figure = image_simulation_figure(bench, folder)
    assert len(figure.axes) == 3
    assert bench.asked["width"] == 4.0 and bench.asked["wavelengths_nm"] == (555.0,)


def test_the_figure_says_why_raycrafter_has_no_image(tmp_path: Path) -> None:
    folder = tmp_path / "image_simulation"
    write_zemax_output(folder)
    figure = image_simulation_figure(fake_bench("A fold mirror cuts part of the light"), folder)
    texts = [text.get_text() for text in figure.axes[0].texts]
    assert any("fold mirror" in text for text in texts)


def test_a_text_setting_is_set_as_text() -> None:
    # Geometric Image Analysis's File is text; ShowAs is an enumeration (2026-12-14's first run
    # looked the file name up as a member of str).
    from evaluation_tools.from_zemax.zemax_windows import set_setting

    class ShowAs:
        GreyScale = "grey member"

    settings = SimpleNamespace(File="LETTERF.IMA", ShowAs=ShowAs())
    set_setting(settings, "File", "raycrafter_chessboard.IMA")
    set_setting(settings, "ShowAs", "GreyScale")
    assert settings.File == "raycrafter_chessboard.IMA"
    assert settings.ShowAs == "grey member"


def test_a_bitmap_is_read_top_row_first(tmp_path: Path) -> None:
    write_bmp(tmp_path / "board.bmp", squares=2, pixels=6)
    grey = read_bmp(tmp_path / "board.bmp")
    np.testing.assert_array_equal(grey == 255, np.array(chessboard_rows(2, 6)))


def test_zemax_bitmap_is_framed_by_the_corner(tmp_path: Path) -> None:
    folder = tmp_path / "image_simulation"
    folder.mkdir()
    (folder / RECORD).write_text(json.dumps({"image_half_mm": 0.7}), encoding="utf-8")
    write_bmp(folder / "image_simulation_geometric.bmp", squares=2, pixels=6)
    _, images = zemax_images(folder)
    assert images["image_simulation_geometric"][1] == (-0.7, 0.7, -0.7, 0.7)


def test_largest_field() -> None:
    assert largest_field({"fields": [{"x": 0, "y": 0}, {"x": 3, "y": 4}]}) == 5


class FakeEnum:
    """A stand-in for a ZOS-API enumeration member: its ``str`` is its name, as pythonnet's."""

    def __init__(self, name: str) -> None:
        self.name = name

    def __str__(self) -> str:
        return self.name


def enumeration(*names: str) -> type:
    """A class whose members are instances of itself, so ``set_setting`` finds them on the
    type of the current value."""
    kind = type("Enumeration", (FakeEnum,), {})
    for name in names:
        setattr(kind, name, kind(name))
    return kind


SampleSizes = enumeration("S_32x32", "S_512x512", "S_2048x2048")
Aberrations = enumeration("Geometric", "Diffraction")
ShowAs = enumeration("SimulatedImage")


class FakeImageSimulationSettings:
    """Image Simulation's settings as the ZOS-API gives them, with Zemax's defaults; ``clamp``
    stands for an OpticStudio that holds a smaller ImageSampling than it is given."""

    def __init__(self, clamp: bool = False) -> None:
        self._clamp = clamp
        self._wavelength = 0
        self.InputFile = ""
        self.OutputFile = ""
        self.FieldHeight = 0.0
        self.Field = SimpleNamespace(SetFieldNumber=lambda number: None)
        self.Aberrations = Aberrations.Geometric
        self.ShowAs = ShowAs.SimulatedImage
        self.PupilSampling = SampleSizes.S_32x32
        self._image_sampling = SampleSizes.S_32x32
        self.PSFXPoints = 5
        self.PSFYPoints = 5
        self.UseRelativeIllumination = False
        self.ApplyFixedApertures = False
        self.PixelSize = 0.0
        self.XPixels = 0
        self.YPixels = 0

    @property
    def ImageSampling(self) -> FakeEnum:  # noqa: N802 - the ZOS-API's name
        return self._image_sampling

    @ImageSampling.setter
    def ImageSampling(self, value: FakeEnum) -> None:  # noqa: N802
        self._image_sampling = SampleSizes.S_512x512 if self._clamp else value

    def SetWavelengthNumber(self, number: int) -> None:  # noqa: N802
        self._wavelength = number

    def GetWavelengthNumber(self) -> int:  # noqa: N802
        return self._wavelength


def fake_zemax(tmp_path: Path, settings: FakeImageSimulationSettings) -> SimpleNamespace:
    """A ``Run`` with one Image Simulation window that writes its output bitmap."""
    images = tmp_path / "images"
    images.mkdir()

    def apply() -> None:
        write_bmp(images / settings.OutputFile, squares=2, pixels=4)

    analysis = SimpleNamespace(
        GetSettings=lambda: settings,
        ApplyAndWaitForCompletion=apply,
        GetResults=lambda: SimpleNamespace(
            NumberOfMessages=0, NumberOfDataGrids=0, NumberOfDataGridsRgb=0
        ),
        Close=lambda: None,
    )
    output = tmp_path / "output"

    def path(relative: str) -> Path:
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    return SimpleNamespace(
        wavelength=1,
        zos=SimpleNamespace(
            ZOSAPI=SimpleNamespace(
                Analysis=SimpleNamespace(AnalysisIDM=SimpleNamespace(ImageSimulation="IS"))
            )
        ),
        oss=SimpleNamespace(
            Analyses=SimpleNamespace(New_Analysis_SettingsFirst=lambda k: analysis)
        ),
        path=path,
        images=images,
    )


def sampled_plan() -> dict:
    return image_simulation_plan(
        {
            "image_simulation": {
                "settings": {
                    "image_simulation_geometric": {
                        "ImageSampling": "S_2048x2048",
                        "PupilSampling": "S_512x512",
                        "PSFXPoints": 7,
                        "PSFYPoints": 7,
                    }
                }
            }
        }
    )


def test_image_simulation_sampling_is_set_and_read_back(tmp_path: Path) -> None:
    # evaluation #193: the first runs passed no sampling and read back only the pixel size.
    settings = FakeImageSimulationSettings()
    run = fake_zemax(tmp_path, settings)
    name, values = analysis_values("image_simulation_geometric", sampled_plan(), run, 1.4, 1, 0.2)
    entry: dict = {}
    run_one(run, "image_simulation_geometric", name, values, run.images, entry)
    for read in (entry["read_back_as_set"], entry["read_back"]):
        assert read["ImageSampling"] == "S_2048x2048" and read["PupilSampling"] == "S_512x512"
        assert read["PSFXPoints"] == 7 and read["PSFYPoints"] == 7
        assert read["Aberrations"] == "Geometric" and read["WavelengthNumber"] == 1
        assert set(read) >= {"PixelSize", "XPixels", "YPixels", "FieldHeight"}
    assert entry["not_taken"] == {}
    assert run.path("image_simulation/image_simulation_geometric.bmp").exists()


def test_a_sampling_zemax_does_not_hold_fails_the_step_but_keeps_the_image(
    tmp_path: Path,
) -> None:
    settings = FakeImageSimulationSettings(clamp=True)
    run = fake_zemax(tmp_path, settings)
    name, values = analysis_values("image_simulation_geometric", sampled_plan(), run, 1.4, 1, 0.2)
    entry: dict = {}
    with pytest.raises(RuntimeError, match="ImageSampling"):
        run_one(run, "image_simulation_geometric", name, values, run.images, entry)
    assert entry["not_taken"] == {"ImageSampling": ["S_2048x2048", "S_512x512"]}
    assert run.path("image_simulation/image_simulation_geometric.bmp").exists()


def test_settings_not_taken_compares_like_with_like() -> None:
    asked = {"ImageSampling": "S_512x512", "PSFXPoints": 7, "Field": 1, "FieldHeight": 1.5}
    held = {
        "ImageSampling": "ZOSAPI.Analysis.SampleSizes.S_512x512",
        "PSFXPoints": 7,
        "FieldHeight": 1.5,
    }
    assert settings_not_taken(asked, held) == {}
    assert settings_not_taken(
        {"UseRelativeIllumination": True}, {"UseRelativeIllumination": False}
    ) == {"UseRelativeIllumination": [True, False]}


def test_a_setting_zemax_changes_while_it_runs_fails_the_step(tmp_path: Path) -> None:
    settings = FakeImageSimulationSettings()
    run = fake_zemax(tmp_path, settings)
    name, values = analysis_values("image_simulation_geometric", sampled_plan(), run, 1.4, 1, 0.2)
    analysis = run.oss.Analyses.New_Analysis_SettingsFirst("IS")
    write = analysis.ApplyAndWaitForCompletion

    def apply_and_lower_the_grid() -> None:
        write()
        settings.PSFXPoints = 5

    analysis.ApplyAndWaitForCompletion = apply_and_lower_the_grid
    entry: dict = {}
    with pytest.raises(RuntimeError, match="PSFXPoints"):
        run_one(run, "image_simulation_geometric", name, values, run.images, entry)
    assert entry["not_taken"] == {"PSFXPoints": [7, 5]}
    assert run.path("image_simulation/image_simulation_geometric.bmp").exists()


def test_a_keyword_member_is_the_same_with_or_without_its_underscore() -> None:
    assert settings_not_taken({"Oversampling": "None_"}, {"Oversampling": "None"}) == {}


def test_blurred_designs_ask_for_a_psf_window_that_holds_their_blur() -> None:
    # evaluation #193: the window (ImageSampling bitmap pixels) must hold the geometric blur,
    # or Image Simulation shows the board nearly sharp. Checked against Zemax's own largest
    # spot radius: the window must span 1.8 of it (90 % of the spot's diameter; the outermost
    # rays carry little light, and S_2048x2048 holds 99.8 % of the asphere's axial blur).
    from latest_zemax_output import latest_zemax_output

    root = Path(__file__).resolve().parents[2] / "designs/from_raycrafter"
    for design in (
        "asphere_ACL2520U_flipped",
        "asphere_AL7560_flipped",
        "asphere_Edmund67248_flipped",
        "finite_object_distortion_defocused",
    ):
        settings = json.loads((root / design / "zemax_analyses.json").read_text())
        plan = image_simulation_plan(settings)
        geometric = plan["settings"]["image_simulation_geometric"]
        window_pixels = int(geometric["ImageSampling"].split("x")[-1])
        record = json.loads(
            (latest_zemax_output(root / design) / "image_simulation" / RECORD).read_text()
        )
        pixel_mm = 2 * record["image_half_mm"] / record["picture"]["bmp_pixels"]
        largest_spot_mm = 0.0
        for spot in (latest_zemax_output(root / design) / "as_exported").glob("field_*/spot.txt"):
            for line in spot.read_text(encoding="utf-8").splitlines():
                if line.startswith("Max Spot Radius"):
                    largest_spot_mm = max(largest_spot_mm, float(line.split()[-2]) / 1000)
        assert largest_spot_mm > 0, design
        assert window_pixels * pixel_mm >= 1.8 * largest_spot_mm, design
        assert "image_simulation_diffraction" not in plan["settings"], design
