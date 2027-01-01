"""The transmission probe (RayCrafter #289) against a stand-in for OpticStudio: one that traces
a box, then a bare glass coverslip, and says what each kind of trace gives."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

# The scripts are run as scripts and import their neighbours by name
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluation_tools" / "blackbox"))
import probe_blackbox as probing  # noqa: E402
import transmission_probe as transmission  # noqa: E402

FIELDS = [{"x": 0.0, "y": 0.0}, {"x": 0.0, "y": 3.0}]
SETTINGS = {"fields": FIELDS, "wavelengths_um": [0.91, 0.92, 0.93]}
# Surfaces: 0 object, 1 stop, 2 box, 3 its output plane, 4 coverslip front, 5 coverslip back, 6 image
BOX, IMAGE = 2, 6
GLASS_FRONT_REFLECTION = 0.04  # a bare surface, in the polarised trace only
BULK_PASSED_BY_100_MM = 0.98


class FakeBatch:
    """A batch of rays; each result is the intensity the stand-in's model gives."""

    def __init__(self, world, polarised: bool, surface: int, add_ray_arguments=None) -> None:
        self.world, self.polarised, self.surface = world, polarised, surface
        self.add_ray_arguments = add_ray_arguments  # how many numbers follow wave, hx, hy, px, py
        self.rays: list[tuple] = []
        self.position = 0

    def AddRay(self, wave, *values) -> None:  # noqa: N802  (OpticStudio's name)
        if self.add_ray_arguments is not None and len(values) != 4 + self.add_ray_arguments:
            raise TypeError("No method matches given arguments for AddRay")
        self.rays.append((wave, values))

    def StartReadingResults(self) -> None:  # noqa: N802
        self.position = 0

    def ReadNextResult(self):  # noqa: N802
        wave, values = self.rays[self.position]
        self.position += 1
        intensity = self.world.intensity(self.surface, self.polarised, wave, values)
        header = (True, self.position, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0)
        if self.polarised:  # as documented: ray, error, the field (6 numbers), intensity
            return (True, self.position, 0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, intensity)
        return (*header, 0.0, intensity)  # the OPD, then the intensity


class FakeTool:
    def __init__(self, world) -> None:
        self.world, self.ErrorMessage = world, None

    def CreateNormUnpol(self, count, kind, surface):  # noqa: N802
        return FakeBatch(self.world, False, surface)

    def CreateNormPol(self, count, kind, *rest):  # noqa: N802
        if self.world.polarised_trace_fails:
            raise RuntimeError("no polarised trace in this version")
        if len(rest) != 5:  # Ex, Ey, phaX, phaY, surface (the documented signature)
            raise TypeError("No method matches given arguments for IBatchRayTrace.CreateNormPol")
        return FakeBatch(self.world, True, rest[-1], self.world.add_ray_arguments)

    def RunAndWaitForCompletion(self) -> None:  # noqa: N802
        pass

    def Close(self) -> None:  # noqa: N802
        pass


class FakeAnalysis:
    def __init__(self, kind) -> None:
        self.kind = kind

    def ApplyAndWaitForCompletion(self) -> None:  # noqa: N802
        pass

    def GetResults(self):  # noqa: N802
        return SimpleNamespace(
            GetTextFile=lambda path: Path(path).write_bytes(
                "Total Transmission 0.91".encode("utf-16")
            )
        )

    def Close(self) -> None:  # noqa: N802
        pass


class FakeSurface:
    def __init__(self, material: str = "", thickness: float = 1.0) -> None:
        self.Material, self.Thickness = material, thickness


class FakeWorld:
    """The stand-in for ``oss`` and ``zos``. ``box_passes``: the share of light the box passes
    in the polarised and the unpolarised trace. A bare glass surface loses 4 % in the polarised
    trace only; glass absorbs in both, by the thickness."""

    def __init__(
        self,
        box_polarised=1.0,
        box_unpolarised=1.0,
        polarised_trace_fails=False,
        add_ray_arguments=6,
    ):
        self.add_ray_arguments = add_ray_arguments
        self.box_polarised, self.box_unpolarised = box_polarised, box_unpolarised
        self.polarised_trace_fails = polarised_trace_fails
        self.surfaces = [FakeSurface() for _ in range(IMAGE + 1)]
        self.surfaces[4] = FakeSurface("BK7", 0.17)
        self.LDE = SimpleNamespace(
            NumberOfSurfaces=IMAGE + 1, GetSurfaceAt=lambda number: self.surfaces[number]
        )
        self.Tools = SimpleNamespace(OpenBatchRayTrace=lambda: FakeTool(self))
        self.analysis_fails = False
        self.cut: list[tuple] = []
        trace = SimpleNamespace(
            RaysType=SimpleNamespace(Real="real"),
            OPDMode=SimpleNamespace(CurrentAndChief="chief"),
        )
        ids = SimpleNamespace(Transmission="transmission")
        self.ZOSAPI = SimpleNamespace(
            Tools=SimpleNamespace(RayTrace=trace),
            Analysis=SimpleNamespace(AnalysisIDM=ids),
        )
        self.Analyses = SimpleNamespace(New_Analysis=self.new_analysis)
        self.LDE.RemoveSurfacesAt = lambda first, count: self.cut.append((first, count))

    def new_analysis(self, kind):
        if self.analysis_fails:
            raise RuntimeError("no such analysis")
        return FakeAnalysis(kind)

    def intensity(self, surface: int, polarised: bool, wave: int, values) -> float:
        light = 1.0
        if surface >= 3:
            light *= self.box_polarised if polarised else self.box_unpolarised
        if surface >= 4 and polarised:
            light *= 1.0 - GLASS_FRONT_REFLECTION
        if surface >= 5:
            thickness = self.surfaces[4].Thickness
            light *= BULK_PASSED_BY_100_MM ** (thickness / 100.0)
        return light

    def update_status(self) -> str:
        return "ok"


def probe_of(world: FakeWorld) -> probing.Probe:
    return probing.Probe(world, world)


def test_a_lossless_box_with_a_lossy_control_is_reported_as_lossless_where_zemax_has_loss():
    probe = probe_of(FakeWorld())
    rows = transmission.transmission_rows(probe, BOX, BOX, SETTINGS, [0.91, 0.92])

    assert len(rows) == 2 and rows[0]["um"] == 0.91 and rows[0]["errors"] == {}
    box = rows[0]["box"]
    assert box["unpolarised"]["all_rays"]["min"] == pytest.approx(1.0)
    assert box["polarised"]["all_rays"]["max"] == pytest.approx(1.0)
    assert len(box["polarised"]["chief_ray_by_field"]) == len(FIELDS)
    behind = rows[0]["behind"]
    assert behind["polarised"]["all_rays"]["min"] < 1.0 - GLASS_FRONT_REFLECTION / 2
    assert behind["unpolarised"]["all_rays"]["min"] == pytest.approx(1.0, abs=1e-3)

    control = transmission.thick_glass_control(probe, BOX, 1)
    lines = " ".join(transmission.reading(rows, control))
    assert "no loss at all" in lines and "LOSSLESS where its own bare glass is not" in lines
    assert "0.98" in lines  # the thick glass passed 98 %


def test_a_box_with_loss_is_read_as_having_loss_and_its_numbers_are_kept():
    probe = probe_of(FakeWorld(box_polarised=0.93, box_unpolarised=0.99))
    rows = transmission.transmission_rows(probe, BOX, BOX, SETTINGS, [0.92])
    assert rows[0]["box"]["polarised"]["chief_rays"]["mean"] == pytest.approx(0.93)
    assert rows[0]["box"]["unpolarised"]["chief_rays"]["mean"] == pytest.approx(0.99)

    lines = " ".join(transmission.reading(rows, None))
    assert "loss)" in lines and "can be stored" in lines and "LOSSLESS" not in lines


def test_a_failed_polarised_trace_is_recorded_and_the_unpolarised_one_still_is():
    probe = probe_of(FakeWorld(polarised_trace_fails=True))
    rows = transmission.transmission_rows(probe, BOX, BOX, SETTINGS, [0.92])
    assert any("polarised_x" in key for key in rows[0]["errors"])
    assert "RuntimeError" in next(iter(rows[0]["errors"].values()))
    assert rows[0]["box"]["unpolarised"]["all_rays"]["count"] > 0
    assert "polarised" not in rows[0]["box"]
    assert "no usable rays" in " ".join(transmission.reading(rows, None))


def test_the_thick_glass_control_restores_the_system_and_says_when_there_is_no_glass():
    world = FakeWorld()
    control = transmission.thick_glass_control(probe_of(world), BOX, 1)
    assert control["done"] and control["surface"] == 4 and control["material"] == "BK7"
    assert control["share_passed_by_the_extra_glass"]["unpolarised"] == pytest.approx(
        BULK_PASSED_BY_100_MM ** ((100.0 - 0.17) / 100.0)
    )
    assert world.surfaces[4].Thickness == 0.17  # put back

    world.surfaces[4] = FakeSurface()
    assert transmission.thick_glass_control(probe_of(world), BOX, 1)["done"] is False


def test_the_polarised_trace_gives_the_electric_field_and_the_intensity():
    probe = probe_of(FakeWorld(box_polarised=0.9))
    (result,) = probe.trace_polarised([(0.0, 0.0, 0.0, 0.0)], 3, 1, (1.0, 0.0))
    assert result["intensity"] == pytest.approx(0.9) and result["exr"] == 1.0
    assert result["error"] == 0 and result["vignette"] == 0


def test_the_flag_asks_only_for_the_transmission_and_writes_its_own_file(tmp_path, monkeypatch):
    world = FakeWorld(box_polarised=0.95)
    surfaces = [
        {"surface": i, "type": "Black Box Lens" if i == BOX else "Standard", "material": ""}
        for i in range(IMAGE + 1)
    ]
    steps = []
    monkeypatch.setattr(probing, "read_surfaces", lambda probe: surfaces)
    monkeypatch.setattr(probing, "read_settings", lambda probe: SETTINGS)
    monkeypatch.setattr(probing, "probe_loaded", lambda *a: steps.append("everything"))
    import sample_blackbox

    monkeypatch.setattr(sample_blackbox, "range_wavelengths", lambda name, own: [0.8, 0.9, 1.3])
    monkeypatch.setattr(sample_blackbox, "set_wavelengths", lambda probe, um: steps.append(um))
    probe = probe_of(world)

    probing.probe_wanted(probe, tmp_path, "Cousa", transmission=True)
    assert steps == [[0.8, 0.9, 1.3]]  # not probe_loaded
    assert [row["um"] for row in probe.found["transmission"]] == [0.8, 0.9, 1.3]
    assert probe.found["thick glass control"]["done"]
    assert any("can be stored" in line for line in probe.found["reading"])
    assert probe.failed == {}

    assert probing.write_probe(probe, "Cousa", tmp_path / "Cousa", "transmission.json") == 0
    written = json.loads((tmp_path / "Cousa" / "transmission.json").read_text())
    assert written["found"]["reading"] and not (tmp_path / "Cousa" / "probe.json").exists()

    probing.probe_wanted(probe, tmp_path, "Cousa", transmission=False)
    assert steps[-1] == "everything"


def test_the_polarised_trace_tries_the_ways_of_calling_in_order_and_records_which_worked():
    # A version whose AddRay takes only the ray: the first way fails, the second works
    probe = probe_of(FakeWorld(box_polarised=0.9, add_ray_arguments=0))
    (result,) = probe.trace_polarised([(0.0, 0.0, 0.0, 0.0)], 3, 1, (1.0, 0.0))
    assert result["intensity"] == pytest.approx(0.9)
    first, second, third = probing.POLARISED_CALLS
    assert probe.polarised_choice == second
    assert "TypeError" in probe.found["polarised trace calls"][first]
    assert probe.found["polarised trace calls"][second] == "worked"
    assert third not in probe.found["polarised trace calls"]
    probe.trace_polarised([(0.0, 0.0, 0.0, 0.0)], 3, 1, (0.0, 1.0))  # keeps the choice
    assert probe.polarised_choice == second
    assert "CreateNormPol" in probe.found["method overloads"]


def test_every_way_failing_says_each_error_and_the_overloads_are_still_recorded():
    probe = probe_of(FakeWorld(add_ray_arguments=99))
    with pytest.raises(RuntimeError, match="every way of calling CreateNormPol failed") as error:
        probe.trace_polarised([(0.0, 0.0, 0.0, 0.0)], 3, 1, (1.0, 0.0))
    assert all(name in str(error.value) for name in probing.POLARISED_CALLS)
    assert probe.polarised_choice is None
    assert set(probe.overloads) >= {"CreateNormPol", "AddRay (polarised)"}


def test_the_overloads_of_a_method_are_listed_whatever_the_python_net_version_offers():
    def method():
        pass

    method.Overloads = ["Foo(Int32)", "Foo(Int32, Double)"]
    described = probing.describe_overloads(method)
    assert described["Overloads"] == ["Foo(Int32)", "Foo(Int32, Double)"]
    assert "not available" in described["__overloads__"]


def test_the_polarised_result_layouts():
    nine = probing.polarised_result([1, 0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5])
    assert nine["intensity"] == 0.5 and nine["vignette"] == 0 and nine["exr"] == 1.0
    ten = probing.polarised_result([1, 0, 4, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5])
    assert ten["vignette"] == 4 and ten["intensity"] == 0.5
    full = probing.polarised_result([1, 0, *range(6), 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.25])
    assert full["z"] == 2 and full["intensity"] == 0.25
    with pytest.raises(RuntimeError, match="3 outputs"):
        probing.polarised_result([1, 2, 3])


def test_the_transmission_analysis_is_run_whole_then_cut_after_the_box(tmp_path, monkeypatch):
    world = FakeWorld()
    asked = []

    def zospy_result(oss, **settings):
        asked.append(settings)
        return {"field_transmissions": [{"total_transmission": 0.9}]}

    monkeypatch.setattr(transmission, "zospy_transmission", zospy_result)
    found = transmission.analyses_of_the_box(probe_of(world), tmp_path, BOX)

    assert "Total Transmission 0.91" in found["whole_system"]["text"]
    assert found["whole_system"]["zospy jones_x"]["field_transmissions"]
    assert found["whole_system"]["errors"] == {}
    assert [a.get("unpolarized") for a in asked[:3]] == [True, False, False]
    assert len(asked) == 6  # three variants, whole system and box only
    # the coverslip surfaces 4 and 5 go; the image (6) stays
    assert world.cut == [(BOX + 2, IMAGE - BOX - 2)]
    assert found["box_only"]["surfaces_removed"] == IMAGE - BOX - 2


def test_a_failed_analysis_is_recorded_and_does_not_stop_the_other_route(tmp_path):
    world = FakeWorld()
    world.analysis_fails = True  # and ZOSPy's wrapper is not importable on this machine
    found = transmission.transmission_analysis(probe_of(world), tmp_path, "whole system")
    assert "RuntimeError: no such analysis" in found["errors"]["text"]
    assert set(found["errors"]) == {
        "text",
        *(f"zospy {name}" for name in transmission.ANALYSIS_VARIANTS),
    }
