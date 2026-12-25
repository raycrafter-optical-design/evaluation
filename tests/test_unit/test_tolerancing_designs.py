"""RayCrafter's tolerance builds one error at a time (raycrafter #257, stage A): the files that
carry each error, read by Optiland, against RayCrafter's builds; the Zemax step and the
comparison with Zemax faked."""

import csv
import json
import shutil
import warnings
from pathlib import Path

import numpy as np
import pytest
from optiland.fileio import load_zemax_file
from raycrafter.core.perturbation import ElementErrors, perturbed

from evaluation_tools.from_raycrafter import perturbed_designs as P
from evaluation_tools.from_raycrafter import tolerancing_designs as T
from evaluation_tools.from_zemax import zemax_settings, zemax_tolerancing
from evaluation_tools.from_zemax.zemax_text import split_surfaces
from evaluation_tools.pages.tolerancing_section import tolerancing_rows

ACHROMAT, SCAN_LENS = T.DESIGNS
ACHROMAT_FOLDER = ACHROMAT.folder  # the committed design, before a test points elsewhere
PUPIL_X = np.linspace(-0.9, 0.9, 7)
PUPIL_Y = np.linspace(0.7, -0.7, 7)


def _text(design: T.ToleranceDesign) -> str:
    return (design.folder / f"{design.name}.zmx").read_text(encoding="utf-8")


def _number(block: str, name: str) -> float:
    return float(next(line.split()[1] for line in block.splitlines() if line.split()[:1] == [name]))


def test_each_error_changes_the_surfaces_raycrafter_changes() -> None:
    text = _text(ACHROMAT)  # surfaces 1 to 3: the doublet, its front the stop
    _, blocks, _ = split_surfaces(text)

    _, gap, _ = split_surfaces(P.with_errors(text, 1, 3, {"gap_mm": 0.05}))
    assert _number(gap[3], "DISZ") == pytest.approx(_number(blocks[3], "DISZ") + 0.05)
    _, thicker, _ = split_surfaces(P.with_errors(text, 1, 3, {"centre_thickness_mm": -0.2}))
    assert _number(thicker[1], "DISZ") == pytest.approx(_number(blocks[1], "DISZ") - 0.2)
    assert _number(thicker[2], "DISZ") == _number(blocks[2], "DISZ")  # the first glass only
    _, longer, _ = split_surfaces(P.with_errors(text, 1, 3, {"focal_length_percent": 1.0}))
    for number in (1, 2, 3):
        assert _number(longer[number], "CURV") == pytest.approx(
            _number(blocks[number], "CURV") / 1.01, rel=1e-15
        )
    _, wedged, _ = split_surfaces(P.with_errors(text, 1, 3, {"wedge_x_deg": 0.05}))
    assert "TYPE COORDBRK" in wedged[3] and "TYPE COORDBRK" in wedged[5]
    assert _number(wedged[3], "DISZ") == 0.0 and _number(wedged[4], "DISZ") == 0.0
    assert _number(wedged[5], "DISZ") == _number(blocks[3], "DISZ")  # the gap, after it


def test_a_lens_holding_the_stop_leaves_it_in_place() -> None:
    # The achromat's front is the stop: the 40 mm beam must not move with the lens.
    _, blocks, _ = split_surfaces(P.with_errors(_text(ACHROMAT), 1, 3, {"decentre_y_mm": 0.05}))

    assert "STOP" in blocks[1] and "TYPE COORDBRK" in blocks[2]
    assert sum("  STOP" in block for block in blocks) == 1


@pytest.mark.parametrize(
    "errors, message",
    [
        ({"wedge_x_deg": 0.05, "decentre_y_mm": 0.05}, "together"),
        ({"wedge_x_deg": 0.05, "wedge_y_deg": 0.05}, "different order"),
        ({"astigmatism": 1.0}, "not written"),
    ],
)
def test_what_cannot_be_written_is_refused(errors, message) -> None:
    with pytest.raises(ValueError, match=message):
        P.with_errors(_text(ACHROMAT), 1, 3, errors)


@pytest.mark.parametrize("design", T.DESIGNS, ids=lambda each: each.name)
def test_the_committed_files_and_settings_are_those_written_now(design) -> None:
    state = T.design_state(design)
    entries, texts = T.file_texts(design, state)
    settings = json.loads((design.folder / T.SETTINGS_FILE).read_text(encoding="utf-8"))

    assert json.loads((design.folder / T.ERRORS_FILE).read_text(encoding="utf-8")) == entries
    for relative, text in texts.items():
        assert (design.folder / relative).read_text(encoding="utf-8") == text
    assert settings[T.FOLDER]["files"] == [entry["file"] for entry in entries]
    assert settings[T.FOLDER]["fields"] == T.zemax_fields(state, _text(design))
    predictions = json.loads((design.folder / T.PREDICTIONS_FILE).read_text(encoding="utf-8"))
    assert [entry["file"] for entry in predictions] == settings[T.FOLDER]["files"]


def test_zemax_field_points_are_raycrafters_grid_angles() -> None:
    fields = T.zemax_fields(T.design_state(SCAN_LENS), _text(SCAN_LENS))
    diagonal = np.degrees(np.arctan(np.tan(np.radians(11.0)) / np.sqrt(2.0))) / 11.0

    assert len(fields) == 13 and fields[0] == [0.0, 0.0] and [0.0, 1.0] in fields
    assert [diagonal, diagonal] == pytest.approx(fields[9], abs=1e-12)  # 1.0063 from the axis
    zemax_tolerancing.tolerancing_plan({"tolerancing": {**_plan(SCAN_LENS)}})  # within reach


def _plan(design) -> dict:
    return json.loads((design.folder / T.SETTINGS_FILE).read_text(encoding="utf-8"))[T.FOLDER]


def _rays(design, entry, field_index: int, field_y: float) -> tuple[np.ndarray, np.ndarray]:
    """RayCrafter's build and Optiland's reading of the file, rays at the image."""
    state = T.design_state(design)
    errors = (
        {} if entry["element"] is None else {entry["element"]: ElementErrors(**entry["errors"])}
    )
    ours = P.raycrafter_rays(perturbed(state, errors), field_index, PUPIL_X, PUPIL_Y)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # what Optiland's reader says it leaves out
        optic = load_zemax_file(str(design.folder / entry["file"]))
    wavelength_um = state.fields[0].wavelength_nm / 1000
    optic.trace_generic(Hx=0.0, Hy=field_y, Px=PUPIL_X, Py=PUPIL_Y, wavelength=wavelength_um)
    theirs = np.column_stack([np.asarray(optic.surfaces.x[-1]), np.asarray(optic.surfaces.y[-1])])
    return ours, theirs


def _entries(design) -> list[dict]:
    return json.loads((design.folder / T.ERRORS_FILE).read_text(encoding="utf-8"))


@pytest.mark.parametrize("entry", _entries(ACHROMAT), ids=lambda each: each["file"])
def test_optiland_reading_each_achromat_file_traces_raycrafters_build(entry) -> None:
    # The achromat's glasses are in Optiland's catalogue: the same rays, to rounding, at 2 deg
    ours, theirs = _rays(ACHROMAT, entry, 3, 1.0)

    assert np.abs(ours - theirs).max() < 1e-9


@pytest.mark.parametrize(
    "entry",
    [entry for entry in _entries(SCAN_LENS) if entry["file"].startswith("tolerancing/lens3_")],
    ids=lambda each: each["file"],
)
def test_optiland_reading_scan_lens_files_moves_the_rays_as_raycrafter_does(entry) -> None:
    # Optiland reads two of the scan lens's glasses (CDGM's, and calcium fluoride) as model
    # glasses, 9e-4 mm off on the axis, so the error's own effect is compared: how far it moves
    # each ray at 11 degrees. A sign or a pivot wrong moves them by the effect itself.
    design_ours, design_theirs = _rays(SCAN_LENS, _entries(SCAN_LENS)[0], 2, 1.0)
    ours, theirs = _rays(SCAN_LENS, entry, 2, 1.0)
    effect = np.abs(ours - design_ours).max()

    assert effect > 1e-3
    assert np.abs((ours - design_ours) - (theirs - design_theirs)).max() < 1e-3 * effect


def test_neither_design_is_pending_for_the_step_alone() -> None:
    assert zemax_settings.TOLERANCING in zemax_settings.ADDED_STEPS
    assert zemax_settings.pending_reason(ACHROMAT.folder) is None


class FakeRun:
    """Enough of ``make_zemax_reference.Run`` for the step, with Zemax faked: Quick Focus moves
    the image 0.25 mm, and the RMS wavefront of field (hx, hy) is least 0.1 mm short of that."""

    wavelength = 1

    def __init__(self) -> None:
        self.written: dict[str, list] = {}
        self.thickness = 10.0
        self.failed: list[str] = []
        run = self

        class Surface:
            @property
            def Thickness(self):  # noqa: N802 (ZOS-API's name)
                return run.thickness

            @Thickness.setter
            def Thickness(self, value):  # noqa: N802
                run.thickness = value

        class Tool:
            def RunAndWaitForCompletion(self):  # noqa: N802
                run.thickness += 0.25

            def Close(self):  # noqa: N802
                pass

        self.oss = type("OSS", (), {})()
        self.oss.LDE = type(
            "LDE", (), {"NumberOfSurfaces": 8, "GetSurfaceAt": lambda _self, number: Surface()}
        )()
        self.oss.Tools = type("Tools", (), {"OpenQuickFocus": lambda _self: Tool()})()
        criteria = type("Criteria", (), {"RMSWavefront": "the wavefront"})
        general = type("General", (), {"QuickFocusCriterion": criteria})
        tools = type("Tools", (), {"General": general})
        self.zos = type("ZOS", (), {"ZOSAPI": type("API", (), {"Tools": tools})})()

    def operand(self, name, rings, wave, hx, hy):
        assert name == "RWCE"
        return 0.1 + hy + (self.thickness - 10.15) ** 2

    def attempt(self, step, function):
        try:
            return function()
        except RuntimeError:
            self.failed.append(step)

    def write_csv(self, relative, rows):
        self.written[relative] = rows


def test_the_step_checks_the_status_after_each_change_and_scans_every_field(monkeypatch) -> None:
    checked: list[str] = []

    def require_okay(run, step):
        checked.append(step)
        if "bad.zmx" in step:
            raise RuntimeError(f"{step}: Zemax says the system is not valid: no glass")

    monkeypatch.setattr(zemax_tolerancing, "require_okay", require_okay)
    run, opened = FakeRun(), []
    settings = {
        "tolerancing": {
            "files": ["a.zmx", "bad.zmx"],
            "fields": [[0.0, 0.0], [0.0, 1.0], [0.5, 0.0]],
            "scan_reach_mm": 0.2,
            "scan_step_mm": 0.05,
        }
    }

    zemax_tolerancing.do_tolerancing(run, settings, Path("design"), opened.append)

    assert opened == [Path("design/a.zmx"), Path("design/bad.zmx")]
    assert run.failed == ["tolerancing bad.zmx"]  # the other file is still done
    assert checked[:2] == ["tolerancing a.zmx, as loaded", "tolerancing a.zmx, after Quick Focus"]
    assert len([step for step in checked if "a.zmx, image at" in step]) == 9
    (focus,) = run.written["tolerancing/quick_focus.csv"]
    assert focus["thickness_after_mm"] - focus["thickness_before_mm"] == pytest.approx(0.25)
    scan = run.written["tolerancing/wavefront_through_focus.csv"]
    assert len(scan) == 9 * 3 and {row["field"] for row in scan} == {1, 2, 3}
    assert run.thickness == pytest.approx(10.25)  # left where Quick Focus put it
    moved = [row["moved_mm"] for row in scan if row["field"] == 2]
    assert moved[0] == pytest.approx(0.05) and moved[-1] == pytest.approx(0.45)


@pytest.mark.parametrize(
    "plan, message",
    [
        (
            {
                "files": ["a.zmx"],
                "fields": [[0.0, 1.1]],
                "scan_reach_mm": 0.1,
                "scan_step_mm": 0.01,
            },
            "beyond",
        ),
        (
            {
                "files": ["a.zmx"],
                "fields": [[0.0, 1.0]],
                "scan_reach_mm": 0.1,
                "scan_step_mm": 0.03,
            },
            "steps of",
        ),
        ({"files": ["a.zmx"], "fields": [[0.0, 1.0]], "scan_reach_mm": 0.1}, "no scan_step_mm"),
    ],
)
def test_a_plan_that_cannot_be_run_is_refused(plan, message) -> None:
    with pytest.raises(SystemExit, match=message):
        zemax_tolerancing.tolerancing_plan({"tolerancing": plan})


def test_the_minimax_focus_is_where_two_curves_cross() -> None:
    moved = np.linspace(-0.2, 0.2, 41)
    # Variances 1 + 100 (t - 0.05)^2 and 2 + 100 (t + 0.05)^2 are equal at t = -0.05, between
    # the two fields' own best foci: there the larger of them is least.
    first = np.sqrt(1 + 100 * (moved - 0.05) ** 2)
    second = np.sqrt(2 + 100 * (moved + 0.05) ** 2)

    assert T.minimax_focus_mm([(moved, first), (moved, second)]) == pytest.approx(-0.05, abs=1e-4)
    assert T.rms_at(moved, first, 0.033) == pytest.approx(np.sqrt(1 + 100 * 0.017**2), rel=1e-9)
    assert np.isnan(T.rms_at(moved, first, 0.3))  # outside the scan
    # Least beyond the scan's end: no focus
    assert np.isnan(T.minimax_focus_mm([(moved, np.sqrt(1 + 100 * (moved - 0.5) ** 2))]))
    # A curve that is not a parabola far out: the least is still found from the steps about it
    bent = np.sqrt(1 + 100 * (moved - 0.05) ** 2 + 300 * (moved - 0.05) ** 4)
    assert T.minimax_focus_mm([(moved, bent)]) == pytest.approx(0.05, abs=1e-4)


def _faked_zemax(folder: Path, shift_mm: float = 0.0, extra_waves: float = 0.0) -> None:
    """Zemax's scan made from RayCrafter's own builds: each field's variance a parabola whose
    least is RayCrafter's RMS at its refocused plane (moved by ``shift_mm``)."""
    predictions = json.loads((folder / T.PREDICTIONS_FILE).read_text(encoding="utf-8"))
    rows = []
    for build in predictions:
        for field, rms in enumerate(build["rms_wavefront_waves"], start=1):
            for moved in np.linspace(-0.15, 0.15, 31) + build["refocus_mm"]:
                variance = (rms + extra_waves) ** 2 + 30.0 * (
                    moved - build["refocus_mm"] - shift_mm
                ) ** 2
                rows.append(
                    {
                        "file": build["file"],
                        "field": field,
                        "moved_mm": moved,
                        "rms_wavefront_centroid_waves": np.sqrt(variance),
                    }
                )
    (folder / T.OUTPUT).mkdir(parents=True)
    with (folder / T.OUTPUT / "wavefront_through_focus.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _copy(source: Path, destination: Path) -> None:
    (destination / T.FOLDER).mkdir(parents=True)
    shutil.copy(source / f"{source.name}.raycrafter", destination)
    for name in (T.ERRORS_FILE, T.PREDICTIONS_FILE):
        shutil.copy(source / name, destination / name)


def test_the_comparison_passes_raycrafters_own_numbers_and_fails_a_shift(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(T, "FROM_RAYCRAFTER", tmp_path)
    folder = tmp_path / ACHROMAT.name
    _copy(ACHROMAT_FOLDER, folder)
    assert "not_run" in T.compare(ACHROMAT)

    _faked_zemax(folder)
    rows = tolerancing_rows(T.compare(ACHROMAT))
    assert len(rows) == 7  # the design, five kinds of error, the refocus
    assert all(row["result"] == "match" for row in rows)

    shutil.rmtree(folder / T.OUTPUT)
    _faked_zemax(folder, shift_mm=0.01, extra_waves=0.02)
    rows = tolerancing_rows(T.compare(ACHROMAT))
    assert all(row["result"] != "match" for row in rows)
