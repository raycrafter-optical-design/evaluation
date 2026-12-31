"""The steps added for evaluation #288, #269, #275, #294 and raycrafter #572: what they ask of
Zemax, and that each reads Zemax's own status after it changes a system."""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from evaluation_tools.from_zemax import zemax_pop, zemax_settings, zemax_variants
from evaluation_tools.from_zemax.zemax_settings import (
    FINITE_OBJECT,
    STOP_ON_GALVO,
    find_design,
    finite_object_plan,
    finite_object_system_name,
    huygens_integral_member,
    planned_systems,
    rms_settings,
    status_problem,
    stop_on_galvo_plan,
)


# ----------------------------------------------------------------- the pure settings ---
def test_the_huygens_integral_is_asked_for_only_where_the_settings_say_so():
    assert huygens_integral_member({}) is None
    assert huygens_integral_member({"huygens_integral": "Auto"}) == "Auto"
    assert huygens_integral_member({"huygens_integral": "ForcePlanar"}) == "Planar"
    assert huygens_integral_member({"huygens_integral": "ForceSpherical"}) == "Spherical"
    with pytest.raises(SystemExit, match="huygens_integral"):
        huygens_integral_member({"huygens_integral": "Planar"})


@pytest.mark.parametrize("status", [None, "", "  ", "Okay", "okay"])
def test_zemax_says_a_valid_system_is_okay_with_an_empty_status_or_okay(status):
    assert status_problem(status) is None


def test_any_other_status_is_a_problem_with_zemaxs_own_words():
    assert status_problem("Surface 4: the stop is not valid") == "Surface 4: the stop is not valid"


def test_finite_object_plan_is_checked_and_names_its_systems():
    settings = {
        FINITE_OBJECT: {"distance_mm": 300, "ray_aiming": ["off", "real"]},
        "own_fields": {},
    }
    plan = finite_object_plan(settings)
    assert plan == {"distance_mm": 300.0, "ray_aiming": ["off", "real"]}
    assert finite_object_system_name(plan, "off") == "finite_object/object_300mm_aiming_off"
    for bad in (
        {"distance_mm": 0, "ray_aiming": ["off"]},
        {"distance_mm": 300, "ray_aiming": []},
        {"distance_mm": 300, "ray_aiming": ["robust"]},
        {"ray_aiming": ["off"]},
    ):
        with pytest.raises(SystemExit, match="finite_object"):
            finite_object_plan({FINITE_OBJECT: bad, "own_fields": {}})
    with pytest.raises(SystemExit, match="own_fields"):
        finite_object_plan({FINITE_OBJECT: {"distance_mm": 300, "ray_aiming": ["off"]}})


def test_stop_on_galvo_plan_is_checked():
    assert stop_on_galvo_plan({STOP_ON_GALVO: {"stop_surface": 4}, "as_authored": {}}) == {
        "stop_surface": 4
    }
    with pytest.raises(SystemExit, match="stop_surface"):
        stop_on_galvo_plan({STOP_ON_GALVO: {"stop_surface": 0}, "as_authored": {}})
    with pytest.raises(SystemExit, match="as_authored"):
        stop_on_galvo_plan({STOP_ON_GALVO: {"stop_surface": 4}})


def test_the_added_steps_are_systems_of_their_own_and_never_make_a_design_pending(tmp_path):
    settings = {"as_authored": {}, STOP_ON_GALVO: {"stop_surface": 4}}
    assert planned_systems(settings) == ["as_authored", STOP_ON_GALVO]
    assert FINITE_OBJECT in zemax_settings.ADDED_STEPS
    assert STOP_ON_GALVO in zemax_settings.ADDED_STEPS


def test_the_rms_method_is_gaussian_quadrature_unless_the_settings_say_otherwise():
    base = {"fft_pupil": "S_256x256"}
    assert rms_settings(base)["Method"] == "GaussQuad"
    assert rms_settings({**base, "rms_method": "RectArray"})["Method"] == "RectArray"
    with pytest.raises(SystemExit, match="rms_method"):
        rms_settings({**base, "rms_method": "Rect"})
    # every RMS analysis of the design gets it (RMSField and RMSFocus)
    sampling = {**zemax_settings_sampling(), "rms_method": "RectArray"}
    methods = {
        values["Method"]
        for _, kind, values in zemax_settings.field_analyses(sampling)
        if kind in ("RMSField", "RMSFocus")
    }
    assert methods == {"RectArray"}


def zemax_settings_sampling():
    return {
        "ray_rings": 10,
        "fft_pupil": "S_256x256",
        "wavefront_map": "S_64x64",
        "huygens_pupil": "S_128x128",
        "huygens_image": "S_128x128",
        "huygens_image_delta_um": 0.0,
        "mtf_max_per_mm": 10.0,
        "focus_range_mm": 1.0,
    }


# ------------------------------------------------------------------ a fake OpticStudio ---
class FakeEnumeration:
    """Stands for a .NET enumeration: ``Spherical`` is an object that prints its name."""

    def __getattr__(self, name):
        return name


class FakeOss:
    def __init__(self, status="", stop=16, thickness=1e10):
        self.status = status
        self.advanced = SimpleNamespace(HuygensIntegralMethod="Auto")
        self.SystemData = SimpleNamespace(
            Advanced=self.advanced, RayAiming=SimpleNamespace(RayAiming="Real")
        )
        self.surfaces = {
            0: SimpleNamespace(Thickness=thickness, IsStop=False),
            4: SimpleNamespace(Thickness=0.0, IsStop=False),
        }
        self.LDE = SimpleNamespace(
            StopSurface=stop, GetSurfaceAt=lambda number: self.surfaces[number]
        )
        self.saved = []

    def update_status(self):
        return self.status

    def save_as(self, path):
        self.saved.append(path)


def fake_run(tmp_path, oss, sampling=None, settings=None):
    written = {}

    class Run:
        def __init__(self):
            self.oss = oss
            self.zos = SimpleNamespace(
                ZOSAPI=SimpleNamespace(
                    SystemData=SimpleNamespace(
                        HuygensIntegralSettings=FakeEnumeration(),
                        RayAimingMethod=FakeEnumeration(),
                    )
                )
            )
            self.settings = settings or {"sampling": sampling or {}}
            self.failed = []
            self.written = written

        def attempt(self, step, function):
            try:
                return function()
            except Exception:  # noqa: BLE001
                self.failed.append(step)
                return None

        def path(self, relative):
            path = tmp_path / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            return path

        def write_json(self, relative, content):
            written[relative] = content

    return Run()


def trace_returning(error_codes, monkeypatch):
    def fake_trace(run, hx, hy, surface, wavelength=None, pupil=None, opd_mode=None):
        assert surface == "Image" and pupil == zemax_variants.CHECK_PUPIL
        return [
            {"px": px, "py": py, "ErrorCode": code}
            for px, py, code in zip(*pupil, error_codes, strict=True)
        ]

    monkeypatch.setattr(zemax_variants, "trace_pupil", fake_trace)


def test_require_okay_stops_on_a_status_message(tmp_path, monkeypatch):
    trace_returning([0] * 5, monkeypatch)
    run = fake_run(tmp_path, FakeOss(status="Surface 4: the stop is not valid"))
    with pytest.raises(RuntimeError, match="the stop is not valid"):
        zemax_variants.require_okay(run, "a step")


def test_require_okay_stops_on_a_ray_that_does_not_reach_the_image(tmp_path, monkeypatch):
    trace_returning([0, 0, 2, 0, 0], monkeypatch)
    run = fake_run(tmp_path, FakeOss())
    with pytest.raises(RuntimeError, match="did not reach the image"):
        zemax_variants.require_okay(run, "a step")


def test_the_huygens_integral_is_set_read_back_and_checked(tmp_path, monkeypatch):
    trace_returning([0] * 5, monkeypatch)
    oss = FakeOss()
    run = fake_run(tmp_path, oss, {"huygens_integral": "ForceSpherical"})
    zemax_variants.set_huygens_integral(run)
    assert oss.advanced.HuygensIntegralMethod == "Spherical"


def test_the_huygens_integral_is_left_alone_where_not_asked_for(tmp_path):
    oss = FakeOss()
    zemax_variants.set_huygens_integral(fake_run(tmp_path, oss, {}))
    assert oss.advanced.HuygensIntegralMethod == "Auto"


def test_a_huygens_integral_zemax_did_not_take_stops_the_step(tmp_path, monkeypatch):
    trace_returning([0] * 5, monkeypatch)

    class Stubborn:
        value = "Auto"

        @property
        def HuygensIntegralMethod(self):
            return self.value

        @HuygensIntegralMethod.setter
        def HuygensIntegralMethod(self, new):
            pass  # keeps its own

    oss = FakeOss()
    oss.SystemData.Advanced = Stubborn()
    run = fake_run(tmp_path, oss, {"huygens_integral": "ForcePlanar"})
    with pytest.raises(RuntimeError, match="Auto, not Planar"):
        zemax_variants.set_huygens_integral(run)


def test_a_huygens_integral_that_leaves_the_system_invalid_stops_the_step(tmp_path, monkeypatch):
    trace_returning([0] * 5, monkeypatch)
    run = fake_run(tmp_path, FakeOss(status="not valid"), {"huygens_integral": "ForcePlanar"})
    with pytest.raises(RuntimeError, match="not valid"):
        zemax_variants.set_huygens_integral(run)


def test_the_stop_is_moved_read_back_and_checked(tmp_path, monkeypatch):
    trace_returning([0] * 5, monkeypatch)
    oss = FakeOss(stop=16)
    original = oss.LDE.GetSurfaceAt

    def moves_the_stop(number):
        surface = original(number)

        class Surface:
            Thickness = surface.Thickness

            @property
            def IsStop(self):
                return surface.IsStop

            @IsStop.setter
            def IsStop(self, value):
                surface.IsStop = value
                oss.LDE.StopSurface = number

        return Surface()

    oss.LDE.GetSurfaceAt = moves_the_stop
    run = fake_run(tmp_path, oss)
    assert zemax_variants.move_stop(run, 4) == {"stop_surface_before": 16, "stop_surface": 4}


def test_a_stop_zemax_will_not_move_stops_the_step(tmp_path, monkeypatch):
    trace_returning([0] * 5, monkeypatch)
    run = fake_run(tmp_path, FakeOss(stop=16))  # IsStop is set, but StopSurface stays 16
    with pytest.raises(RuntimeError, match="the stop is at surface 16, not 4"):
        zemax_variants.move_stop(run, 4)


def test_the_object_distance_is_set_and_read_back(tmp_path):
    oss = FakeOss()
    run = fake_run(tmp_path, oss)
    assert zemax_variants.set_object_distance(run, 300.0) == 1e10
    assert oss.surfaces[0].Thickness == 300.0


def test_each_ray_aiming_of_the_finite_object_plan_is_its_own_system(tmp_path, monkeypatch):
    trace_returning([0] * 5, monkeypatch)
    oss = FakeOss()
    settings = {
        "sampling": {},
        "own_fields": {},
        FINITE_OBJECT: {"distance_mm": 300.0, "ray_aiming": ["off", "real"]},
    }
    run = fake_run(tmp_path, oss, settings=settings)
    loaded, analysed, aiming = [], [], []

    def load():
        loaded.append(1)
        oss.surfaces[0].Thickness = 1e10
        return {}

    class Aiming:
        @property
        def RayAiming(self):
            return aiming[-1]

        @RayAiming.setter
        def RayAiming(self, value):
            aiming.append(value)

    oss.SystemData.RayAiming = Aiming()
    zemax_variants.do_finite_object(run, load, analysed.append)
    assert len(loaded) == 2 and run.failed == []
    assert aiming == ["Off", "Real"]
    assert analysed == [
        "finite_object/object_300mm_aiming_off",
        "finite_object/object_300mm_aiming_real",
    ]
    record = run.written["finite_object/object_300mm_aiming_off/finite_object.json"]
    assert record["object_distance_mm"] == 300.0 and record["object_distance_before_mm"] == 1e10


def test_a_finite_object_system_that_zemax_calls_invalid_is_recorded_and_the_other_still_runs(
    tmp_path, monkeypatch
):
    trace_returning([0] * 5, monkeypatch)
    oss = FakeOss(status="the object is inside the first surface")
    settings = {
        "sampling": {},
        "own_fields": {},
        FINITE_OBJECT: {"distance_mm": 300.0, "ray_aiming": ["off", "real"]},
    }
    run = fake_run(tmp_path, oss, settings=settings)
    analysed = []
    zemax_variants.do_finite_object(run, lambda: {}, analysed.append)
    assert analysed == [] and len(run.failed) == 2


# ---------------------------------------------------------------------------------- POP ---
def test_the_pop_plan_checks_the_array_width():
    plan = zemax_pop.pop_plan(
        {"pop": {"fields": [1], "sampling": 2048, "array_width_pupil_diameters": 14}}
    )
    assert plan == {"fields": [1], "sampling": 2048, "array_width_pupil_diameters": 14}
    assert zemax_pop.pop_plan({"pop": {"fields": [1]}})["array_width_pupil_diameters"] is None
    for bad in (0.5, True, "14"):
        with pytest.raises(SystemExit):
            zemax_pop.pop_plan({"pop": {"fields": [1], "array_width_pupil_diameters": bad}})


def test_a_pop_grid_is_written_whole_as_zemax_gives_it(tmp_path):
    """Never binned: averaging blocks of pixels would lower the MTF worked out from the grid."""
    from evaluation_tools import pop_mtf

    grid = SimpleNamespace(
        Description="x",
        ValueLabel="None",
        Dx=0.5,
        Dy=0.5,
        MinX=-1.0,
        MinY=-1.0,
        Nx=4,
        Ny=4,
        Values=np.arange(16, dtype=float).reshape(4, 4).tolist(),
    )
    results = SimpleNamespace(NumberOfDataGrids=1, GetDataGrid=lambda index: grid)
    run = SimpleNamespace(wavelength=1, path=lambda relative: tmp_path / relative)
    zemax_pop.write_irradiance(run, "field_1_irradiance.csv.gz", results, 1)
    values, header = pop_mtf.read_irradiance(tmp_path / "field_1_irradiance.csv.gz")
    assert values.tolist() == np.arange(16, dtype=float).reshape(4, 4).tolist()
    assert (header["dx_mm"], header["nx"], header["min_x_mm"]) == ("0.5", "4", "-1.0")


def test_the_array_width_asked_in_pupil_diameters_is_set_in_mm(monkeypatch):
    class Settings:
        """Records what POP is told; every other setting is a harmless object."""

        XWidth = YWidth = 0.0
        NumberOfParameters = 4
        names = ["Waist X", "Waist Y", "Decenter X", "Decenter Y"]

        def __init__(self):
            self.StartSurface = SimpleNamespace(SetSurfaceNumber=lambda number: None)
            self.EndSurface = SimpleNamespace(UseImageSurface=lambda: None)
            self.Wavelength = SimpleNamespace(SetWavelengthNumber=lambda number: None)
            self.Field = SimpleNamespace(SetFieldNumber=lambda number: None)
            self.values = [5.0, 5.0, 0.0, 0.0]

        def GetParameterName(self, index):
            return self.names[index]

        def GetParameterValue(self, index):
            return self.values[index]

        def SetParameterValue(self, index, value):
            self.values[index] = value

        def AutoCalculateBeamSampling(self):
            self.XWidth = self.YWidth = 510.0  # OpticStudio's own, about 28 pupil diameters

    settings = Settings()
    analysis = SimpleNamespace(
        GetSettings=lambda: settings,
        ApplyAndWaitForCompletion=lambda: None,
        GetResults=lambda: SimpleNamespace(NumberOfMessages=0),
        Close=lambda: None,
    )
    enumerations = SimpleNamespace(
        Analysis=SimpleNamespace(
            AnalysisIDM=FakeEnumeration(),
            SampleSizes=FakeEnumeration(),
            PhysicalOptics=SimpleNamespace(POPDataTypes=FakeEnumeration()),
        )
    )
    run = SimpleNamespace(
        zos=SimpleNamespace(ZOSAPI=enumerations),
        oss=SimpleNamespace(
            Analyses=SimpleNamespace(New_Analysis_SettingsFirst=lambda kind: analysis)
        ),
        wavelength=1,
        warn=lambda message: None,
    )
    monkeypatch.setattr(zemax_pop, "uniform_beam_type", lambda run: ("TopHat", []))
    written = []
    monkeypatch.setattr(
        zemax_pop,
        "write_irradiance",
        lambda run, relative, results, field: written.append(field),
    )
    plan = {"sampling": 2048, "array_width_pupil_diameters": 14}
    record: dict = {}
    zemax_pop.run_pop_field(run, 2, plan, 6.0, record)
    assert (settings.XWidth, settings.YWidth) == (168.0, 168.0)  # 14 x 12 mm
    assert record["array_width_auto_mm"] == [510.0, 510.0]
    assert record["array_width_mm"] == [168.0, 168.0]
    assert settings.values[:2] == [6.0, 6.0] and written == [2]


# --------------------------------------------------------------------- the designs ---
def settings_of(name):
    return json.loads((find_design(name) / "zemax_analyses.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "design, member",
    [
        ("immersion_collimated_from_water", "Spherical"),
        ("mtf_far_from_focus_f50", "Planar"),
        ("immersion_object_under_coverslip", "Planar"),
    ],
)
def test_the_designs_of_evaluation_288_keep_auto_and_their_forced_test_runs(design, member):
    # The forced-integral runs of 2026-12-24 were tests for #288, not references: the reference
    # is Zemax's Auto run again (no ``huygens_integral``), and the test is kept in superseded/.
    assert huygens_integral_member(settings_of(design)["sampling"]) is None
    test_run = find_design(design) / "superseded" / "2026-12-24_huygens_integral_test"
    used = json.loads(
        (test_run / "Zemax_reference_output" / "run.json").read_text(encoding="utf-8")
    )
    assert huygens_integral_member(used["settings"]["sampling"]) == member


@pytest.mark.parametrize(
    ("design", "method"),
    [
        ("objective_olympus_xlumplfln20xw", "GaussQuad"),
        ("objective_olympus_lumplfln40xw", "RectArray"),
    ],
)
def test_the_olympus_objectives_skip_zemaxs_rms_against_field(design, method):
    # Zemax's Gaussian quadrature aborts the sweep on these files, and RectArray takes hours a
    # step (#294), so a later run skips it. The 40x's run was made with RectArray, and its
    # settings must say so, or the run would be redone.
    sampling = settings_of(design)["sampling"]
    assert {"rms_spot_vs_field", "rms_wavefront_vs_field", "strehl_vs_field"} <= set(
        sampling["skip"]
    )
    assert rms_settings(sampling)["Method"] == method


def test_the_added_steps_of_the_designs_are_valid_plans():
    us = settings_of("US02158507-1")
    assert finite_object_plan(us)["distance_mm"] == 300.0
    assert finite_object_plan(us)["ray_aiming"] == ["off", "real"]
    assert stop_on_galvo_plan(settings_of("twinkle_scan_lens")) == {"stop_surface": 4}
    pop = zemax_pop.pop_plan(settings_of("evaluation_plane_stop_behind"))
    assert pop["fields"] == [1, 2] and pop["sampling"] == 2048
    assert pop["array_width_pupil_diameters"] == 14


def test_the_geometric_mtf_is_asked_for_on_the_curved_image():
    plan = settings_of("conic_image_paraboloid_r4")["sampling"]["geometric_mtf"]
    assert plan["multiply_by_diffraction_limit"] is True
    names = [name for name, _, _ in zemax_settings.field_analyses(zemax_settings_sampling())]
    assert "geometric_mtf" not in names  # a field-scan analysis it is not; it is a beam one
    beam = zemax_settings.beam_analyses({**zemax_settings_sampling(), "geometric_mtf": plan}, 1)
    assert "geometric_mtf" in [name for name, _, _ in beam]


def test_the_added_steps_and_a_longer_skip_list_make_no_design_pending():
    # Which designs wait for a full run changes as runs are committed; what must hold is that
    # the --only steps and a grown skip list (the Olympus objectives, #294) supersede no run.
    pending = zemax_settings.pending_designs()
    for design in (
        "US02158507-1",
        "twinkle_scan_lens",
        "evaluation_plane_stop_behind",
        "objective_olympus_xlumplfln20xw",
        "objective_olympus_lumplfln40xw",
    ):
        assert design not in pending  # run with --only, or only steps skipped
