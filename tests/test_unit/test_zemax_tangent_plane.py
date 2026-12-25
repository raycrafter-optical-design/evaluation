"""The tangent-plane step of evaluation #264 (``zemax_tangent_plane.py``), without Zemax: the
coordinate breaks it asks for, worked out from the design and Zemax's own committed output, and
the step run against a small model of Zemax's Lens Data Editor."""

import csv
import json
import math
from types import SimpleNamespace

import numpy as np
import pytest

from evaluation_tools.from_zemax import make_zemax_reference as reference
from evaluation_tools.from_zemax import zemax_settings, zemax_tangent_plane, zemax_variants
from evaluation_tools.from_zemax.zemax_settings import TANGENT_PLANE_IMAGE, find_design
from evaluation_tools.from_zemax.zemax_tangent_plane import (
    normal,
    plane_analyses,
    plane_folder,
    tangent_plane_plan,
)

DESIGN = "conic_image_paraboloid_r4"


def settings_of(name):
    return json.loads((find_design(name) / "zemax_analyses.json").read_text(encoding="utf-8"))


def image_surface_of_zmx(path):
    """CURV, CONI and the r^4 term (PARM 2) of the last surface of a .zmx."""
    blocks = path.read_text(encoding="utf-8").split("SURF ")
    values = {"CURV": 0.0, "CONI": 0.0, "PARM 2": 0.0}
    for line in blocks[-1].splitlines():
        words = line.split()
        if words[:1] == ["CURV"] or words[:1] == ["CONI"]:
            values[words[0]] = float(words[1])
        if words[:2] == ["PARM", "2"]:
            values["PARM 2"] = float(words[2])
    return values["CURV"], values["CONI"], values["PARM 2"]


def sag_and_slope(curvature, conic, r4, y):
    """An even asphere's sag and dz/dy at height y (x = 0)."""
    root = math.sqrt(1 - (1 + conic) * curvature**2 * y**2)
    sag = curvature * y**2 / (1 + root) + r4 * y**4
    slope = curvature * y / root + 4 * r4 * y**3
    return sag, slope


def zemax_rows(design, relative):
    path = find_design(design) / "Zemax_reference_output" / relative
    with path.open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


# ---------------------------------------------------------- the breaks, from the design ---
def test_each_plane_is_at_zemaxs_chief_ray_on_the_designs_image_surface():
    plan = tangent_plane_plan(settings_of(DESIGN))
    curvature, conic, r4 = image_surface_of_zmx(find_design(DESIGN) / f"{DESIGN}.zmx")
    assert (curvature, conic, r4) == (-0.025, -1.0, pytest.approx(-2e-6, rel=1e-12))
    fields = {
        float(row["field_y_deg"]): row for row in zemax_rows(DESIGN, "as_exported/fields.csv")
    }
    comparison = json.loads(
        (find_design(DESIGN) / "raycrafter_analysis" / "zemax_comparison.json").read_text()
    )
    raycrafter = {f["field"]: f["chief_ray_mm"]["raycrafter"] for f in comparison["fields"]}
    assert [p["field_y_deg"] for p in plan["planes"]] == [5.0, 10.0]
    for plane in plan["planes"]:
        row = fields[plane["field_y_deg"]]
        assert int(row["field"]) == plane["field"]
        # Zemax's own chief ray on the paraboloid (its local y and z) is P ...
        assert plane["chief_y_mm"] == float(row["chief_y_mm"])
        assert plane["sag_mm"] == float(row["chief_z_mm"])
        assert float(row["chief_x_mm"]) == 0.0
        # ... RayCrafter's chief ray lands there too, and P is on the surface of the file
        assert raycrafter[plane["field_y_deg"]] == pytest.approx(plane["chief_y_mm"], abs=1e-9)
        sag, slope = sag_and_slope(curvature, conic, r4, plane["chief_y_mm"])
        assert sag == pytest.approx(plane["sag_mm"], abs=1e-12)
        assert slope == pytest.approx(plane["slope"], abs=1e-12)
        assert plane["tilt_about_x_deg"] == pytest.approx(math.degrees(math.atan(slope)), abs=1e-12)
    decentres = [round(p["chief_y_mm"], 3) for p in plan["planes"]]
    tilts = [round(p["tilt_about_x_deg"], 2) for p in plan["planes"]]
    assert decentres == [8.657, 16.946] and tilts == [-12.50, -24.83]
    assert plan["image_surface"] == 4 and plan["control_fields"] == [1]


def test_the_chief_ray_meets_the_plane_as_far_off_its_normal_as_it_meets_the_paraboloid():
    # 7.6 and 15 deg, the angles of evaluation #264: the plane keeps the tilt, loses the curve.
    plan = tangent_plane_plan(settings_of(DESIGN))
    fields = {
        float(row["field_y_deg"]): row for row in zemax_rows(DESIGN, "as_exported/fields.csv")
    }
    angles = []
    for plane in plan["planes"]:
        row = fields[plane["field_y_deg"]]
        direction = np.array([float(row[f"chief_{c}"]) for c in "lmn"])
        angles.append(math.degrees(math.acos(direction @ np.array(normal(plane["slope"])))))
    assert angles == [pytest.approx(7.56, abs=0.01), pytest.approx(14.95, abs=0.01)]


def global_matrix(design, relative, surface):
    """Zemax's global matrix of a surface (local to global, by rows) and its vertex."""
    row = next(r for r in zemax_rows(design, relative) if int(r["surface"]) == surface)
    rotation = np.array([[float(row[f"global_r{i}{j}"]) for j in (1, 2, 3)] for i in (1, 2, 3)])
    return rotation, np.array([float(row[f"global_{c}_mm"]) for c in "xyz"])


def test_zemaxs_own_output_shows_the_signs_the_step_uses():
    # A tilt about x of +45 deg (fold_one_up's first break, surface 4) turns the local z axis to
    # (0, -sin 45, cos 45): so a normal (0, -slope, 1) / |.| needs the tilt atan(slope).
    rotation, _ = global_matrix("fold_one_up", "as_exported/surfaces.csv", 4)
    half = math.sqrt(0.5)
    assert rotation[:, 2] == pytest.approx([0.0, -half, half], abs=1e-12)
    assert rotation == pytest.approx(rotation_about_x(45.0), abs=1e-12)
    for plane in tangent_plane_plan(settings_of(DESIGN))["planes"]:
        turned = rotation_about_x(plane["tilt_about_x_deg"])[:, 2]
        assert turned == pytest.approx(normal(plane["slope"]), abs=1e-12)
    # A decentre y of +50.8 mm (oap_built_90deg's surface 2) puts the next surface at y = +50.8.
    _, vertex = global_matrix("oap_built_90deg", "as_exported/surfaces.csv", 3)
    assert vertex == pytest.approx([0.0, 50.8, 25.4], abs=1e-9)


def rotation_about_x(angle_deg):
    """Zemax's turn of a coordinate break tilted about x, local to global (from fold_one_up)."""
    c, s = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


# --------------------------------------------------------------------- the plan ---
def test_the_plan_is_checked():
    good = settings_of(DESIGN)
    plane = good[TANGENT_PLANE_IMAGE]["planes"][0]
    for bad in (
        {**good, TANGENT_PLANE_IMAGE: {**good[TANGENT_PLANE_IMAGE], "image_surface": 0}},
        {**good, TANGENT_PLANE_IMAGE: {**good[TANGENT_PLANE_IMAGE], "planes": []}},
        {
            **good,
            TANGENT_PLANE_IMAGE: {
                **good[TANGENT_PLANE_IMAGE],
                "planes": [{**plane, "tilt_about_x_deg": -plane["tilt_about_x_deg"]}],
            },
        },
        {
            **good,
            TANGENT_PLANE_IMAGE: {
                **good[TANGENT_PLANE_IMAGE],
                "planes": [{k: v for k, v in plane.items() if k != "slope"}],
            },
        },
        {k: v for k, v in good.items() if k != "as_exported"},
    ):
        with pytest.raises(SystemExit, match=TANGENT_PLANE_IMAGE):
            tangent_plane_plan(bad)


def test_the_analyses_on_the_plane_are_the_reference_runs_own():
    sampling = settings_of(DESIGN)["sampling"]
    analyses = {name: (kind, values) for name, kind, values in plane_analyses(sampling, 3)}
    assert set(analyses) == {"fft_mtf", "huygens_mtf", "huygens_psf"}
    assert analyses["huygens_mtf"][1]["PupilSampleSize"] == "S_512x512"
    assert analyses["huygens_mtf"][1]["ImageSampleSize"] == "S_512x512"
    assert analyses["huygens_mtf"][1]["ImageDelta"] == 2.5
    assert analyses["fft_mtf"][1] == {
        "Field": 3,
        "Wavelength": 1,
        "SampleSize": "S_256x256",
        "MaximumFrequency": 180.0,
    }
    reference_run = {name: values for name, _, values in zemax_settings.beam_analyses(sampling, 3)}
    for name, (_, values) in analyses.items():
        assert values == reference_run[name]


def test_the_step_is_added_to_a_run_and_makes_no_design_pending():
    settings = settings_of(DESIGN)
    assert TANGENT_PLANE_IMAGE in zemax_settings.ADDED_STEPS
    assert TANGENT_PLANE_IMAGE in reference.ADDED_STEP_FUNCTIONS
    assert zemax_settings.planned_systems(settings) == ["as_exported", TANGENT_PLANE_IMAGE]
    # the reference run of the design stays as it is: its output is in a folder of its own
    assert zemax_settings.pending_reason(find_design(DESIGN)) is None
    assert DESIGN not in zemax_settings.pending_designs()
    assert plane_folder({"field_y_deg": 5.0}) == "tangent_plane_image/field_+5_deg"


# ------------------------------------------------- the step against a model of Zemax ---
class Enumeration:
    """Stands for a .NET enumeration: each member is its name."""

    def __getattr__(self, name):
        return name


TYPE_NAMES = {"CoordinateBreak": "Coordinate Break", "Standard": "Standard"}


class Cell:
    """An editor cell; ``refuse`` makes its ``DoubleValue`` setter raise (a Zemax that will not
    take a coordinate break's parameter as a double)."""

    refuse = False

    def __init__(self):
        self.held = 0.0

    @property
    def DoubleValue(self):  # noqa: N802  (Zemax's names)
        return self.held

    @DoubleValue.setter
    def DoubleValue(self, value):  # noqa: N802
        if Cell.refuse:
            raise ValueError("Expected Integer, got 'Double'")
        self.held = value


class CoordinateBreakData:
    """``SurfaceData`` of a coordinate break, as ZOSPy casts it: properties over the cells."""

    def __init__(self, row):
        self.row = row

    @property
    def Decenter_Y(self):  # noqa: N802
        return self.row.GetSurfaceCell("Par2").held

    @Decenter_Y.setter
    def Decenter_Y(self, value):  # noqa: N802
        self.row.GetSurfaceCell("Par2").held = value

    @property
    def TiltAbout_X(self):  # noqa: N802
        return self.row.GetSurfaceCell("Par3").held

    @TiltAbout_X.setter
    def TiltAbout_X(self, value):  # noqa: N802
        self.row.GetSurfaceCell("Par3").held = value


class Row:
    def __init__(self, type_name="Standard", thickness=0.0, radius=math.inf):
        self.TypeName, self.Thickness, self.Radius, self.Comment = type_name, thickness, radius, ""
        self.cells = {}

    @property
    def SurfaceData(self):  # noqa: N802
        return CoordinateBreakData(self)

    def GetSurfaceTypeSettings(self, member):  # noqa: N802  (Zemax's names)
        return member

    def ChangeType(self, member):  # noqa: N802
        self.TypeName = TYPE_NAMES[member]
        self.cells = {}
        return True

    def GetSurfaceCell(self, column):  # noqa: N802
        return self.cells.setdefault(column, Cell())


class Lde:
    """The conic design's surfaces, placed as Zemax places them: a coordinate break decentres,
    then turns (``rotation_about_x``), and each thickness runs along the local z axis."""

    def __init__(self, tilt_sign=1.0):
        self.tilt_sign = tilt_sign  # -1 is a Zemax that turned the other way
        self.load()

    def load(self):
        """The file afresh."""
        self.rows = [
            Row(thickness=math.inf),
            Row(thickness=4.0),
            Row(thickness=2.5),
            Row(thickness=97.0),
            Row("Even Asphere", radius=-40.0),
        ]

    @property
    def NumberOfSurfaces(self):  # noqa: N802
        return len(self.rows)

    def GetSurfaceAt(self, number):  # noqa: N802
        return self.rows[number]

    def InsertNewSurfaceAt(self, number):  # noqa: N802
        self.rows.insert(number, Row())
        return self.rows[number]

    def frame(self, surface):
        rotation, vertex = np.eye(3), np.zeros(3)
        for number in range(1, surface + 1):
            row = self.rows[number]
            if row.TypeName == "Coordinate Break":
                vertex = vertex + rotation @ [0.0, row.GetSurfaceCell("Par2").DoubleValue, 0.0]
                tilt = self.tilt_sign * row.GetSurfaceCell("Par3").DoubleValue
                rotation = rotation @ rotation_about_x(tilt)
            if number < surface:
                vertex = vertex + rotation @ [0.0, 0.0, row.Thickness]
        return rotation, vertex

    def GetGlobalMatrix(self, surface):  # noqa: N802
        rotation, vertex = self.frame(surface)
        return (True, *rotation.ravel(), *vertex)


class Oss:
    def __init__(self, lde, status=""):
        self.LDE, self.status, self.saved = lde, status, []

    def update_status(self):
        return self.status

    def save_as(self, path):
        self.saved.append(path)


def fake_run(tmp_path, oss, settings):
    written = {}

    class Run:
        def __init__(self):
            self.oss, self.settings, self.failed, self.written = oss, settings, [], written
            columns = SimpleNamespace(SurfaceType=Enumeration(), SurfaceColumn=Enumeration())
            self.zos = SimpleNamespace(ZOSAPI=SimpleNamespace(Editors=SimpleNamespace(LDE=columns)))

        def attempt(self, step, function):
            try:
                return function()
            except Exception as error:  # noqa: BLE001
                self.failed.append((step, str(error)))
                return None

        def path(self, relative):
            path = tmp_path / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            return path

        def write_json(self, relative, content):
            written[relative] = content

    return Run()


CHIEF = {  # Zemax's chief rays of the design on the paraboloid (as_exported/fields.csv)
    0.5: ((0.0, 8.656908518587056, -0.9480084399824751), (0.0, 0.08603978288299785)),
    1.0: ((0.0, 16.946449040094215, -3.7547238457613936), (0.0, 0.17139711820232467)),
}


PARABOLOID_VERTEX_MM = np.array([0.0, 0.0, 4.0 + 2.5 + 97.0])  # surface 1 is at the origin


def traced_by_the_model(oss):
    """A ray trace of the model: the chief ray of field hy, straight to the image, in the
    image's own axes (the paraboloid's chief point as Zemax gives it)."""

    def trace(run, hx, hy, surface, wavelength=None, pupil=None, opd_mode=None):
        assert surface == "Image" and pupil == zemax_variants.CHECK_PUPIL
        point, (cosine_l, cosine_m) = CHIEF.get(hy, ((0.0, 0.0, 0.0), (0.0, 0.0)))
        direction = np.array([cosine_l, cosine_m, math.sqrt(1 - cosine_l**2 - cosine_m**2)])
        image = oss.LDE.NumberOfSurfaces - 1
        if oss.LDE.rows[image].TypeName == "Even Asphere":
            local, local_direction = np.array(point), direction
        else:  # the plane: where the same ray (through the paraboloid's chief point) meets it
            rotation, vertex = oss.LDE.frame(image)
            hit_on_paraboloid = PARABOLOID_VERTEX_MM + point
            axis = rotation[:, 2]
            along = (vertex - hit_on_paraboloid) @ axis / (direction @ axis)
            local = rotation.T @ (hit_on_paraboloid + along * direction - vertex)
            local_direction = rotation.T @ direction
        ray = dict(zip("XYZ", local, strict=True)) | dict(zip("LMN", local_direction, strict=True))
        return [{"px": 0.0, "py": 0.0, "ErrorCode": 0, **ray}] + [
            {"px": px, "py": py, "ErrorCode": 0, **ray} for px, py in zip(*pupil, strict=True)
        ][1:]

    return trace


def run_step(tmp_path, monkeypatch, oss):
    settings = settings_of(DESIGN)
    run = fake_run(tmp_path, oss, settings)
    monkeypatch.setattr(zemax_tangent_plane, "trace_pupil", traced_by_the_model(oss))
    monkeypatch.setattr(zemax_variants, "trace_pupil", traced_by_the_model(oss))
    analysed = []
    monkeypatch.setattr(
        zemax_tangent_plane,
        "write_analyses",
        lambda run, folder, analyses: analysed.append((folder, [a[0] for a in analyses])),
    )
    fields = [{"x": 0.0, "y": y} for y in (0.0, 5.0, 10.0)]

    def load():
        oss.LDE.load()
        return {"fields": fields}

    zemax_tangent_plane.do_tangent_plane_image(run, load, lambda run: {"surfaces": "read back"})
    return run, analysed


def test_the_step_puts_the_image_on_the_tangent_plane_and_says_where(tmp_path, monkeypatch):
    oss = Oss(Lde())
    run, analysed = run_step(tmp_path, monkeypatch, oss)
    assert run.failed == []
    assert analysed == [
        ("tangent_plane_image/paraboloid_field_+0_deg", ["fft_mtf", "huygens_psf", "huygens_mtf"]),
        ("tangent_plane_image/field_+5_deg", ["fft_mtf", "huygens_psf", "huygens_mtf"]),
        ("tangent_plane_image/field_+10_deg", ["fft_mtf", "huygens_psf", "huygens_mtf"]),
    ]
    assert [path.parent.name for path in oss.saved] == ["field_+5_deg", "field_+10_deg"]
    record = run.written["tangent_plane_image/field_+10_deg/tangent_plane.json"]
    assert record["vertex_mm"] == pytest.approx(
        [0.0, 16.946449040094215, 103.5 - 3.7547238457613936]
    )
    assert record["gap_before_mm"] == 97.0
    assert record["gap_mm"] == pytest.approx(97.0 - 3.7547238457613936)
    assert record["chief_ray_on_plane"]["Y"] == pytest.approx(0.0, abs=1e-9)
    assert record["chief_ray_to_normal_deg"] == pytest.approx(14.95, abs=0.01)
    assert run.written["tangent_plane_image/field_+5_deg/system.json"] == {"surfaces": "read back"}
    # the system the analyses were made on: a coordinate break in front of a flat Standard image
    rows = oss.LDE.rows
    assert [row.TypeName for row in rows[3:]] == ["Standard", "Coordinate Break", "Standard"]
    assert rows[4].GetSurfaceCell("Par3").DoubleValue == pytest.approx(-24.825023490753544)
    assert math.isinf(rows[5].Radius) and rows[4].Thickness == 0.0


def test_a_tilt_that_turns_the_plane_the_other_way_stops_the_step(tmp_path, monkeypatch):
    run, analysed = run_step(tmp_path, monkeypatch, Oss(Lde(tilt_sign=-1.0)))
    assert [step for step, _ in run.failed] == [
        "tangent_plane_image field 2",
        "tangent_plane_image field 3",
    ]
    assert all("not the normal" in message for _, message in run.failed)
    assert [folder for folder, _ in analysed] == ["tangent_plane_image/paraboloid_field_+0_deg"]


def test_a_system_zemax_calls_invalid_stops_each_part_and_nothing_is_analysed(
    tmp_path, monkeypatch
):
    run, analysed = run_step(tmp_path, monkeypatch, Oss(Lde(), status="Surface 4: bad"))
    assert len(run.failed) == 3 and all("Surface 4: bad" in m for _, m in run.failed)
    assert analysed == []


def test_a_cell_that_refuses_a_double_is_set_through_the_surfaces_own_data(tmp_path, monkeypatch):
    monkeypatch.setattr(Cell, "refuse", True)
    oss = Oss(Lde())
    run, analysed = run_step(tmp_path, monkeypatch, oss)
    assert run.failed == []
    assert [folder for folder, _ in analysed][1:] == [
        "tangent_plane_image/field_+5_deg",
        "tangent_plane_image/field_+10_deg",
    ]
    assert oss.LDE.rows[4].GetSurfaceCell("Par2").held == pytest.approx(16.946449040094215)


def test_a_plane_that_fails_its_check_is_still_saved(tmp_path, monkeypatch):
    oss = Oss(Lde(tilt_sign=-1.0))
    run, _ = run_step(tmp_path, monkeypatch, oss)
    assert [path.parent.name for path in oss.saved] == ["field_+5_deg", "field_+10_deg"]
    assert "tangent_plane_image/field_+5_deg/system.json" in run.written
    assert "tangent_plane_image/field_+5_deg/tangent_plane.json" not in run.written
