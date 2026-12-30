"""Polarised light against Zemax (raycrafter #623): the step on a stand-in for Zemax that traces one
ray's field through the exported file, and the comparison on what it writes.

The stand-in follows the help's rules (fields as cos(w t - k z), a Jones Matrix surface across the
ray, Fresnel's formulas, perfect mirrors); it is no evidence of what Zemax does."""

import json
import math
from types import SimpleNamespace

import numpy as np
import pytest
from raycrafter import Bench

from evaluation_tools.from_raycrafter import polarisation_check as check
from evaluation_tools.from_raycrafter.export_record import record_problems
from evaluation_tools.from_raycrafter.polarisation_designs import DESIGNS, FROM_RAYCRAFTER
from evaluation_tools.from_raycrafter.return_pass_check import frames_of_zmx
from evaluation_tools.from_zemax import make_zemax_reference as reference
from evaluation_tools.from_zemax import zemax_polarisation as step
from evaluation_tools.from_zemax import zemax_settings, zemax_windows


class Surface(SimpleNamespace):
    """A row of the Lens Data Editor."""

    def GetSurfaceTypeSettings(self, kind):
        return kind

    def ChangeType(self, kind):
        self.kind = kind
        return True

    def GetSurfaceCell(self, column):
        return self.cells[column - 1]


def new_surface(material="", rotation=None):
    cells = [SimpleNamespace(DoubleValue=0.0) for _ in range(8)]
    rotation = np.eye(3) if rotation is None else rotation
    return Surface(Material=material, Coating="", kind="", rotation=rotation, cells=cells)


class StandIn:
    """Zemax's editor and polarised ray trace, for one ray along the axis."""

    def __init__(self, zmx, in_global_axes=False):
        self.in_global_axes = in_global_axes
        frames = frames_of_zmx(zmx.read_text(encoding="utf-8"))
        glasses, number = {}, None
        for line in zmx.read_text(encoding="utf-8").splitlines():
            words = line.split()
            if words[:1] == ["SURF"]:
                number = int(words[1])
            elif words[:1] == ["GLAS"]:
                glasses[number] = words[1]
        self.surfaces = [
            new_surface(glasses.get(n, ""), np.array(frames[n].axes) if n in frames else None)
            for n in range(number + 1)
        ]

    # The editor
    NumberOfSurfaces = property(lambda self: len(self.surfaces))

    def GetSurfaceAt(self, number):
        return self.surfaces[number]

    def InsertNewSurfaceAt(self, number):
        self.surfaces.insert(number, new_surface())
        return self.surfaces[number]

    def GetGlobalMatrix(self, number):
        return (True, *self.surfaces[number].rotation.ravel(), 0.0, 0.0, 0.0)

    # The ray trace
    def CreateNormPol(self, _rays, _kind, jx, jy, _phase_x, _phase_y, surface):
        self.field, self.direction = np.array([jx, jy, 0], complex), np.array([0.0, 0.0, 1.0])
        self.to = surface % len(self.surfaces)
        return self

    def AddRay(self, _wave, *numbers):
        assert numbers == (0.0,) * 10

    def RunAndWaitForCompletion(self):
        index = 1.0
        for number, surface in enumerate(self.surfaces[: self.to + 1]):
            normal = surface.rotation[:, 2]
            if surface.kind == "jones":
                a, b, c, d = (
                    complex(surface.cells[i].DoubleValue, surface.cells[i + 1].DoubleValue)
                    for i in (0, 2, 4, 6)
                )
                x, y, _ = self.field
                self.field = np.array([a * x + b * y, c * x + d * y, 0])
            elif surface.Material == "MIRROR":
                mirror = np.eye(3) - 2 * np.outer(normal, normal)
                loss = 1.0 if surface.Coating else 0.9
                self.field, self.direction = -loss * mirror @ self.field, mirror @ self.direction
            elif number:
                behind = {"N-BK7": 1.5150885, "": 1.0}.get(surface.Material, 1.6)
                if behind != index:
                    self.refract(normal, index, behind)
                index = behind

    def refract(self, normal, before, behind):
        cosine = self.direction @ normal
        if cosine < 0:
            normal, cosine = -normal, -cosine
        ratio = before / behind
        cos_in = math.sqrt(1 - ratio**2 * (1 - cosine**2))
        direction = ratio * self.direction + (cos_in - ratio * cosine) * normal
        s = np.cross(normal, self.direction)
        s = s / np.linalg.norm(s) if np.linalg.norm(s) > 1e-12 else np.array([1.0, 0, 0])
        p_before, p_behind = np.cross(self.direction, s), np.cross(direction, s)
        t_s = 2 * before * cosine / (before * cosine + behind * cos_in)
        t_p = 2 * before * cosine / (behind * cosine + before * cos_in)
        self.field = t_s * (self.field @ s) * s + t_p * (self.field @ p_before) * p_behind
        self.direction = direction

    def StartReadingResults(self):
        return True

    def ReadNextResultFull(self):
        turn = np.eye(3) if self.in_global_axes else self.surfaces[self.to].rotation.T
        field, direction = turn @ self.field, turn @ self.direction
        parts = [part for value in field for part in (value.real, value.imag)]
        power = float(np.linalg.norm(field) ** 2)
        return (True, 1, 0, 0.0, 0.0, 0.0, *direction, *parts, power)

    def Close(self):
        pass


class Written(SimpleNamespace):
    """The part of ``make_zemax_reference.Run`` the step uses."""

    def attempt(self, _name, function):
        return function()

    def write_json(self, _relative, content):
        self.written = json.loads(json.dumps(content))


def run_step(name, monkeypatch, in_global_axes=False):
    monkeypatch.setattr(zemax_windows, "run_analysis", lambda *_: None)
    folder = FROM_RAYCRAFTER / name
    settings = zemax_settings.load_settings(folder)
    zemax = StandIn(folder / settings["zmx"], in_global_axes)
    columns = SimpleNamespace(**{f"Par{i}": i for i in range(1, 9)})
    api = SimpleNamespace(
        Editors=SimpleNamespace(
            LDE=SimpleNamespace(
                SurfaceType=SimpleNamespace(JonesMatrix="jones"), SurfaceColumn=columns
            )
        ),
        SystemData=SimpleNamespace(PolarizationMethod=SimpleNamespace(XAxisMethod=0)),
        Tools=SimpleNamespace(RayTrace=SimpleNamespace(RaysType=SimpleNamespace(Real=0))),
    )
    oss = SimpleNamespace(
        LDE=zemax,
        Tools=SimpleNamespace(OpenBatchRayTrace=lambda: zemax),
        SystemData=SimpleNamespace(Polarization=SimpleNamespace()),
        update_status=lambda: None,
    )
    run = Written(zos=SimpleNamespace(ZOSAPI=api), oss=oss, wavelength=1, failed=[], warnings=[])
    step.do_polarisation(run, step.polarisation_plan(settings))
    return run.written


def rows_of(name, written):
    bench = Bench(empty=True)
    bench.load_project(str(FROM_RAYCRAFTER / name / f"{name}.raycrafter"))
    return check.compare_design(name, bench, written)


@pytest.mark.parametrize("in_global_axes", [False, True])
@pytest.mark.parametrize("name", DESIGNS)
def test_the_step_and_the_comparison_agree_on_a_stand_in(name, in_global_axes, monkeypatch):
    rows = rows_of(name, run_step(name, monkeypatch, in_global_axes))
    judged = [row for row in rows if row.judged]
    assert judged
    for row in judged:
        assert row.passed, (row, row.differences)


def test_a_plate_with_its_axis_the_other_way_fails(monkeypatch):
    right = step.jones_matrix
    monkeypatch.setattr(
        step,
        "jones_matrix",
        lambda jones: right({**jones, "fast_axis_deg": -jones["fast_axis_deg"]}),
    )
    rows = rows_of(
        "polarisation_half_wave_plate", run_step("polarisation_half_wave_plate", monkeypatch)
    )
    assert not any(row.passed for row in rows)


def test_a_mirror_that_delays_s_by_half_a_wave_fails(monkeypatch):
    name = "polarisation_two_folds"
    written = run_step(name, monkeypatch)
    for row in written["systems"]["coated"]:
        if row["surface"] == 5:
            row["exr"], row["exi"] = -row["exr"], -row["exi"]  # x is s at the first mirror
    failed = [row.what for row in rows_of(name, written) if row.judged and not row.passed]
    assert failed == ["coated, light at 30 deg, after 5"]


def test_a_window_zemax_does_not_write_is_no_failed_step(caplog):
    # On 2026-12-30 it was reported as a failure, though every number had been written
    def refuses(run, *_):
        run.warnings.append("the text was not written")
        raise FileNotFoundError("ray_trace.txt")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(zemax_windows, "run_analysis", refuses)
        run = SimpleNamespace(warnings=["one from before"])
        step.write_window(run, "jones")
    assert run.warnings == ["one from before"]
    assert "FAILED" not in caplog.text


@pytest.mark.parametrize("name", DESIGNS)
def test_zemaxs_run_agrees_with_raycrafter(name):
    path = FROM_RAYCRAFTER / name / check.RESULT
    written = check.with_right_names(json.loads(path.read_text(encoding="utf-8")))
    judged = [row for row in rows_of(name, written) if row.judged]
    assert judged
    assert all(row.passed for row in judged)


def test_the_tilted_plate_shows_what_raycrafter_leaves_out(monkeypatch):
    rows = rows_of("polarisation_tilted_plate", run_step("polarisation_tilted_plate", monkeypatch))
    (shown,) = [row for row in rows if not row.judged and "at 45" in row.what]
    assert shown.expected.angle_deg == pytest.approx(45.0)
    assert 47.0 < shown.zemax.angle_deg < 49.0


@pytest.mark.parametrize("name", DESIGNS)
def test_each_design_is_as_exported_and_its_step_is_known(name):
    folder = FROM_RAYCRAFTER / name
    assert record_problems(folder) == []
    assert zemax_settings.POLARISATION in zemax_settings.planned_systems(
        zemax_settings.load_settings(folder)
    )
    assert zemax_settings.POLARISATION in reference.ADDED_STEP_FUNCTIONS
