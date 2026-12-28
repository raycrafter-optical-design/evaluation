"""RayCrafter's tolerance builds one error at a time (raycrafter #257, stage A): the files that
carry each error, read by Optiland, against RayCrafter's builds; the Zemax step and the
comparison with Zemax faked."""

import csv
import functools
import json
import shutil
import warnings
from pathlib import Path

import numpy as np
import pytest
from optiland.fileio import load_zemax_file
from raycrafter import Bench
from raycrafter.core.perturbation import ElementErrors, perturbed

from evaluation_tools.from_raycrafter import perturbed_designs as P
from evaluation_tools.from_raycrafter import tolerancing_designs as T
from evaluation_tools.from_zemax import zemax_settings, zemax_tolerancing
from evaluation_tools.from_zemax.zemax_text import split_surfaces
from evaluation_tools.pages.tolerancing_section import FIELD_CHECK_LIMIT, REFOCUS, tolerancing_rows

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
    # Angles differ in their last digit between macOS and Linux.
    fields_deg = np.array(T.zemax_fields(state, _text(design)))
    assert np.array(settings[T.FOLDER]["fields_deg"]) == pytest.approx(fields_deg, abs=1e-9)
    predictions = json.loads((design.folder / T.PREDICTIONS_FILE).read_text(encoding="utf-8"))
    assert [entry["file"] for entry in predictions] == settings[T.FOLDER]["files"]


def test_zemax_field_points_are_raycrafters_grid_angles() -> None:
    fields = T.zemax_fields(T.design_state(SCAN_LENS), _text(SCAN_LENS))
    diagonal_deg = np.degrees(np.arctan(np.tan(np.radians(11.0)) / np.sqrt(2.0)))

    assert len(fields) == 13 and fields[0] == [0.0, 0.0] and [0.0, 11.0] in fields
    assert [diagonal_deg, diagonal_deg] == pytest.approx(fields[9], abs=1e-12)
    # 11 degrees from the axis, as the edges of x and y, but 1.0062 of 11 degrees in x and y angle
    assert T.off_axis_deg(*fields[9]) == pytest.approx(11.0, abs=1e-12)
    assert np.hypot(*fields[9]) / 11.0 == pytest.approx(1.0062, abs=1e-4)
    zemax_tolerancing.tolerancing_plan({"tolerancing": {**_plan(SCAN_LENS)}})


@pytest.mark.parametrize("design", T.DESIGNS, ids=lambda each: each.name)
def test_the_sign_of_x_cannot_change_a_result(design) -> None:
    # Zemax's +x field has been shown to be RayCrafter's only for y. Every error here is
    # symmetric under x -> -x (a decentre in y, turns about x: the breaks have no x decentre and
    # no turn about y or z), and so is the set of points; so a field and its mirror image have
    # the same RMS, and Zemax's sign of x cannot change a row.
    points = [tuple(point) for point in _plan(design)["fields_deg"]]
    assert sorted(points) == sorted((-x + 0.0, y) for x, y in points)
    for entry in _entries(design)[1:]:
        assert set(entry["errors"]) <= {
            "decentre_y_mm",
            "tilt_x_deg",
            "wedge_x_deg",
            "gap_mm",
            "centre_thickness_mm",
            "focal_length_percent",
        }
        _header, blocks, _tail = split_surfaces(
            (design.folder / entry["file"]).read_text(encoding="utf-8")
        )
        for block in blocks:
            if "TYPE COORDBRK" in block:
                parameters = {
                    int(line.split()[1]): float(line.split()[2])
                    for line in block.splitlines()
                    if line.split()[:1] == ["PARM"]
                }
                assert [parameters[n] for n in (1, 4, 5)] == [0.0, 0.0, 0.0]
    predictions = json.loads((design.folder / T.PREDICTIONS_FILE).read_text(encoding="utf-8"))
    mirror = [points.index((-x + 0.0, y)) for x, y in points]
    for build in predictions:
        rms = np.array(build["rms_wavefront_waves"])
        assert np.abs(rms - rms[mirror]).max() < 1e-9 * max(rms.max(), 1.0)


def test_raycrafters_refocus_compared_is_run_past_its_stop() -> None:
    # RayCrafter stops refocusing at 1e-3 mm; on the achromat the match limit is 0.87 um, so
    # the refocus compared is the same refocus run on to 1e-5 mm, and the stop is put back.
    from raycrafter.core import tolerancing

    kept = tolerancing.REFOCUS_TOLERANCE_MM
    predictions = json.loads((ACHROMAT.folder / T.PREDICTIONS_FILE).read_text(encoding="utf-8"))
    moved_mm = [abs(each["refocus_fine_mm"] - each["refocus_mm"]) for each in predictions]

    assert all(each["refocus_fine_converged"] for each in predictions)
    assert max(moved_mm) < kept and max(moved_mm) > 1e-4  # it matters at 0.87 um
    with T._refocus_stopped_at(1e-5):
        assert tolerancing.REFOCUS_TOLERANCE_MM == 1e-5
    assert tolerancing.REFOCUS_TOLERANCE_MM == kept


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
    """Enough of ``make_zemax_reference.Run`` for the step, with Zemax faked: the file has fields
    at 0 and 10 degrees in y, Quick Focus moves the image 0.25 mm, and the RMS wavefront of field
    (hx, hy) is least 0.1 mm short of that. The chief ray's height is 10 mm per degree."""

    wavelength = 1

    def __init__(self) -> None:
        self.written: dict[str, list] = {}
        self.thickness = 10.0
        self.failed: list[str] = []
        self.fields_deg = [(0.0, 0.0), (0.0, 10.0)]
        self.read: list[tuple] = []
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
                assert len(run.fields_deg) == 2  # with the file's own fields
                run.thickness += 0.25

            def Close(self):  # noqa: N802
                pass

        class Field:
            def __init__(self, x_deg, y_deg):
                self.X, self.Y = x_deg, y_deg

        class Fields:
            Normalization = "Radial"

            @property
            def NumberOfFields(self):  # noqa: N802
                return len(run.fields_deg)

            def GetFieldType(self):  # noqa: N802
                return "Angle"

            def GetField(self, number):  # noqa: N802
                return Field(*run.fields_deg[number - 1])

            def AddField(self, x_deg, y_deg, weight):  # noqa: N802
                run.fields_deg.append((x_deg, y_deg))

        self.oss = type("OSS", (), {})()
        self.oss.LDE = type(
            "LDE", (), {"NumberOfSurfaces": 8, "GetSurfaceAt": lambda _self, number: Surface()}
        )()
        self.oss.Tools = type("Tools", (), {"OpenQuickFocus": lambda _self: Tool()})()
        self.oss.SystemData = type("SystemData", (), {"Fields": Fields()})()
        criteria = type("Criteria", (), {"RMSWavefront": "the wavefront"})
        general = type("General", (), {"QuickFocusCriterion": criteria})
        tools = type("Tools", (), {"General": general})
        self.zos = type("ZOS", (), {"ZOSAPI": type("API", (), {"Tools": tools})})()

    def largest_deg(self) -> float:
        return max(np.hypot(x, y) for x, y in self.fields_deg)

    def operand(self, name, number, wave, hx, hy, *_pupil):
        self.read.append((name, hx, hy))
        if name in ("REAX", "REAY"):
            assert number == 7  # the image
            return 10.0 * (hx if name == "REAX" else hy) * self.largest_deg()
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
    diagonal = float(np.degrees(np.arctan(np.tan(np.radians(10.0)) / np.sqrt(2.0))))
    settings = {
        "tolerancing": {
            "files": ["a.zmx", "bad.zmx"],
            "fields_deg": [[0.0, 0.0], [0.0, 10.0], [5.0, 0.0], [diagonal, -diagonal]],
            "scan_reach_mm": 0.2,
            "scan_step_mm": 0.05,
        }
    }

    zemax_tolerancing.do_tolerancing(run, settings, Path("design"), opened.append)

    assert opened == [Path("design/a.zmx"), Path("design/bad.zmx")]
    assert run.failed == ["tolerancing bad.zmx"]  # the other file is still done
    assert checked[:3] == [
        "tolerancing a.zmx, as loaded",
        "tolerancing a.zmx, after Quick Focus",
        f"tolerancing a.zmx, a field added at ({diagonal:.6f}, {-diagonal:.6f}) deg",
    ]
    assert len([step for step in checked if "a.zmx, image at" in step]) == 9
    (focus,) = run.written["tolerancing/quick_focus.csv"]
    assert focus["thickness_after_mm"] - focus["thickness_before_mm"] == pytest.approx(0.25)
    assert focus["field_added"] and focus["largest_field_deg"] == pytest.approx(
        np.hypot(*[diagonal] * 2)
    )
    # The file's own largest field, read before the field was added, at Hy = 1
    assert focus["largest_own_field_chief_y_mm"] == pytest.approx(100.0)
    chiefs = run.written["tolerancing/chief_rays.csv"]
    assert [row["chief_y_mm"] for row in chiefs][:2] == pytest.approx([0.0, 100.0])
    # Every point within Zemax's unit circle, the diagonal on it
    radii = [np.hypot(row["hx"], row["hy"]) for row in chiefs]
    assert max(radii) == pytest.approx(1.0, abs=1e-12) and radii[1] < 1.0
    scan = run.written["tolerancing/wavefront_through_focus.csv"]
    assert len(scan) == 9 * 4 and {row["field"] for row in scan} == {1, 2, 3, 4}
    assert all(np.hypot(hx, hy) <= 1.0 + 1e-12 for name, hx, hy in run.read if name == "RWCE")
    assert run.thickness == pytest.approx(10.25)  # left where Quick Focus put it
    moved = [row["moved_mm"] for row in scan if row["field"] == 2]
    assert moved[0] == pytest.approx(0.05) and moved[-1] == pytest.approx(0.45)


def test_no_field_is_added_where_every_point_is_within_the_files(monkeypatch) -> None:
    monkeypatch.setattr(zemax_tolerancing, "require_okay", lambda run, step: None)
    run = FakeRun()
    plan = {"files": ["a.zmx"], "fields_deg": [[0.0, 10.0], [6.0, 0.0]], "scan_reach_mm": 0.05}

    zemax_tolerancing.do_tolerancing(
        run, {"tolerancing": {**plan, "scan_step_mm": 0.05}}, Path("d"), lambda path: None
    )

    assert run.fields_deg == [(0.0, 0.0), (0.0, 10.0)]
    assert not run.written["tolerancing/quick_focus.csv"][0]["field_added"]


def test_a_file_whose_fields_are_not_radial_angles_is_stopped(monkeypatch) -> None:
    monkeypatch.setattr(zemax_tolerancing, "require_okay", lambda run, step: None)
    run = FakeRun()
    run.oss.SystemData.Fields.Normalization = "Rectangular"
    plan = {"files": ["a.zmx"], "fields_deg": [[0.0, 10.0]], "scan_reach_mm": 0.05}

    zemax_tolerancing.do_tolerancing(
        run, {"tolerancing": {**plan, "scan_step_mm": 0.05}}, Path("d"), lambda path: None
    )

    assert run.failed == ["tolerancing a.zmx"]


@pytest.mark.parametrize(
    "plan, message",
    [
        (
            {
                "files": ["a.zmx"],
                "fields_deg": [[0.0, 90.0]],
                "scan_reach_mm": 0.1,
                "scan_step_mm": 0.01,
            },
            "not an angle",
        ),
        (
            {
                "files": ["a.zmx"],
                "fields_deg": [[0.0, 1.0]],
                "scan_reach_mm": 0.1,
                "scan_step_mm": 0.03,
            },
            "steps of",
        ),
        ({"files": ["a.zmx"], "fields_deg": [[0.0, 1.0]], "scan_reach_mm": 0.1}, "no scan_step_mm"),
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


@functools.cache
def _builds_now() -> list[dict]:
    """The achromat's builds as the pinned RayCrafter gives them. The committed predictions stay as
    they were written before Zemax's run, by a RayCrafter that stopped its refocus up to 0.7 um
    sooner."""
    entries = json.loads((ACHROMAT_FOLDER / T.ERRORS_FILE).read_text(encoding="utf-8"))
    bench = Bench(empty=True)
    bench.load_project(ACHROMAT_FOLDER / f"{ACHROMAT_FOLDER.name}.raycrafter")
    state = bench.state()
    return [T.raycrafter_build(state, entry) for entry in entries]


def test_the_builds_are_zemaxs_and_those_predicted_before_its_run() -> None:
    """The faked runs below are made from ``_builds_now``, so they pass whatever RayCrafter gives.
    Here its builds meet numbers that are not its own: Zemax's committed run, read at the plane
    RayCrafter picks, and the predictions. Only the refocus run past its stop is compared with the
    predictions: where RayCrafter stops, and so its RMS there, has changed since."""
    result = T.compare(ACHROMAT)
    assert result["field_check"]["largest_relative_difference"] < FIELD_CHECK_LIMIT
    zemax_rms = np.array([each["zemax_rms_wavefront_waves"] for each in result["files"]])
    refocus_mm = [each["refocus_fine_mm"] for each in result["files"]]
    predictions = json.loads((ACHROMAT_FOLDER / T.PREDICTIONS_FILE).read_text(encoding="utf-8"))

    # Zemax's numbers were within 4.2e-7 waves and 1.03e-4 mm on 28 Dec 2026
    rms = np.array([each["rms_wavefront_waves"] for each in result["files"]])
    assert zemax_rms.shape == (11, 13) and zemax_rms.min() > 0.1
    assert rms == pytest.approx(zemax_rms, abs=5e-6)
    assert refocus_mm == pytest.approx([e["zemax_refocus_mm"] for e in result["files"]], abs=2e-4)
    assert refocus_mm == pytest.approx([each["refocus_fine_mm"] for each in predictions], abs=2e-5)


def _faked_zemax(
    folder: Path, shift_mm: float = 0.0, extra_waves: float = 0.0, diagonal_off: float = 0.0
) -> None:
    """Zemax's scan made from RayCrafter's own builds: each field's variance a parabola whose
    least is RayCrafter's RMS at its refocused plane, run past its stop (moved by ``shift_mm``). The chief rays of
    a round design: the height f tan(angle to the axis), the diagonals' times ``1 +
    diagonal_off``."""
    points = json.loads((folder / T.SETTINGS_FILE).read_text(encoding="utf-8"))[T.FOLDER][
        "fields_deg"
    ]
    rows, foci, chiefs = [], [], []
    for build in _builds_now():
        for field, rms in enumerate(build["rms_wavefront_waves"], start=1):
            for moved in np.linspace(-0.15, 0.15, 31) + build["refocus_fine_mm"]:
                variance = (rms + extra_waves) ** 2 + 30.0 * (
                    moved - build["refocus_fine_mm"] - shift_mm
                ) ** 2
                rows.append(
                    {
                        "file": build["file"],
                        "field": field,
                        "moved_mm": moved,
                        "rms_wavefront_centroid_waves": np.sqrt(variance),
                    }
                )
        largest_deg = max(abs(y) for _x, y in points)
        own_mm = 250.0 * np.tan(np.radians(largest_deg))
        foci.append(
            {
                "file": build["file"],
                "largest_own_field_chief_x_mm": 0.0,
                "largest_own_field_chief_y_mm": -own_mm,
            }
        )
        for field, (x_deg, y_deg) in enumerate(points, start=1):
            scale = -250.0 * (1.0 + (diagonal_off if x_deg and y_deg else 0.0))
            chiefs.append(
                {
                    "file": build["file"],
                    "field": field,
                    "chief_x_mm": scale * np.tan(np.radians(x_deg)),
                    "chief_y_mm": scale * np.tan(np.radians(y_deg)),
                }
            )
    (folder / T.OUTPUT).mkdir(parents=True)
    for name, table in (
        ("wavefront_through_focus.csv", rows),
        ("quick_focus.csv", foci),
        ("chief_rays.csv", chiefs),
    ):
        with (folder / T.OUTPUT / name).open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(table[0]))
            writer.writeheader()
            writer.writerows(table)


def _copy(source: Path, destination: Path) -> None:
    (destination / T.FOLDER).mkdir(parents=True)
    shutil.copy(source / f"{source.name}.raycrafter", destination)
    for name in (T.ERRORS_FILE, T.PREDICTIONS_FILE, T.SETTINGS_FILE):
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


def test_a_build_whose_error_zemax_never_had_does_not_pass_unnoticed(tmp_path, monkeypatch) -> None:
    # Zemax's numbers of the design as built, given for every build
    monkeypatch.setattr(T, "FROM_RAYCRAFTER", tmp_path)
    folder = tmp_path / ACHROMAT.name
    _copy(ACHROMAT_FOLDER, folder)
    _faked_zemax(folder)
    result = T.compare(ACHROMAT)
    design = result["files"][0]
    for each in result["files"]:
        each["zemax_rms_wavefront_waves"] = design["zemax_rms_wavefront_waves"]
        each["zemax_refocus_mm"] = design["zemax_refocus_mm"]
    rows = {row["label"]: row for row in tolerancing_rows(result)}
    refocus = rows.pop(REFOCUS)
    assert refocus["result"] == "fail"
    for label, row in rows.items():
        if "design as built" in label:
            continue
        # an RMS row that cannot see its error says so, and points to the refocus row
        assert row["result"] != "match" or "the refocus row is what tests it" in row["note"]


def test_field_points_not_at_raycrafters_angle_are_a_fail(tmp_path, monkeypatch) -> None:
    # Zemax's diagonals 0.1 % further out than RayCrafter's (another convention of field angle)
    monkeypatch.setattr(T, "FROM_RAYCRAFTER", tmp_path)
    folder = tmp_path / ACHROMAT.name
    _copy(ACHROMAT_FOLDER, folder)
    _faked_zemax(folder)
    assert T.compare(ACHROMAT)["field_check"]["largest_relative_difference"] < 1e-12

    shutil.rmtree(folder / T.OUTPUT)
    _faked_zemax(folder, diagonal_off=1e-3)
    result = T.compare(ACHROMAT)
    assert result["field_check"]["points"] == 8  # the edges of x and y, and the diagonals
    (row,) = tolerancing_rows(result)
    assert row["result"] == "fail" and "not shown to be RayCrafter's" in row["note"]
