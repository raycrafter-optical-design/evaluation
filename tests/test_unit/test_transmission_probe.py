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

    def __init__(self, world, polarised: bool, surface: int) -> None:
        self.world, self.polarised, self.surface = world, polarised, surface
        self.rays: list[tuple] = []
        self.position = 0

    def AddRay(self, wave, *values) -> None:  # noqa: N802  (OpticStudio's name)
        self.rays.append((wave, values))

    def StartReadingResults(self) -> None:  # noqa: N802
        self.position = 0

    def ReadNextResult(self):  # noqa: N802
        wave, values = self.rays[self.position]
        self.position += 1
        intensity = self.world.intensity(self.surface, self.polarised, wave, values)
        header = (True, self.position, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0)
        if self.polarised:
            return (*header, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, intensity)
        return (*header, 0.0, intensity)  # the OPD, then the intensity


class FakeTool:
    def __init__(self, world) -> None:
        self.world, self.ErrorMessage = world, None

    def CreateNormUnpol(self, count, kind, surface):  # noqa: N802
        return FakeBatch(self.world, False, surface)

    def CreateNormPol(self, count, kind, surface):  # noqa: N802
        if self.world.polarised_trace_fails:
            raise RuntimeError("no polarised trace in this version")
        return FakeBatch(self.world, True, surface)

    def RunAndWaitForCompletion(self) -> None:  # noqa: N802
        pass

    def Close(self) -> None:  # noqa: N802
        pass


class FakeSurface:
    def __init__(self, material: str = "", thickness: float = 1.0) -> None:
        self.Material, self.Thickness = material, thickness


class FakeWorld:
    """The stand-in for ``oss`` and ``zos``. ``box_passes``: the share of light the box passes
    in the polarised and the unpolarised trace. A bare glass surface loses 4 % in the polarised
    trace only; glass absorbs in both, by the thickness."""

    def __init__(self, box_polarised=1.0, box_unpolarised=1.0, polarised_trace_fails=False):
        self.box_polarised, self.box_unpolarised = box_polarised, box_unpolarised
        self.polarised_trace_fails = polarised_trace_fails
        self.surfaces = [FakeSurface() for _ in range(IMAGE + 1)]
        self.surfaces[4] = FakeSurface("BK7", 0.17)
        self.LDE = SimpleNamespace(
            NumberOfSurfaces=IMAGE + 1, GetSurfaceAt=lambda number: self.surfaces[number]
        )
        self.Tools = SimpleNamespace(OpenBatchRayTrace=lambda: FakeTool(self))
        trace = SimpleNamespace(
            RaysType=SimpleNamespace(Real="real"),
            OPDMode=SimpleNamespace(CurrentAndChief="chief"),
        )
        self.ZOSAPI = SimpleNamespace(Tools=SimpleNamespace(RayTrace=trace))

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
    rows = transmission.transmission_rows(probe, BOX, SETTINGS, [0.91, 0.92])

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
    rows = transmission.transmission_rows(probe, BOX, SETTINGS, [0.92])
    assert rows[0]["box"]["polarised"]["chief_rays"]["mean"] == pytest.approx(0.93)
    assert rows[0]["box"]["unpolarised"]["chief_rays"]["mean"] == pytest.approx(0.99)

    lines = " ".join(transmission.reading(rows, None))
    assert "loss)" in lines and "can be stored" in lines and "LOSSLESS" not in lines


def test_a_failed_polarised_trace_is_recorded_and_the_unpolarised_one_still_is():
    probe = probe_of(FakeWorld(polarised_trace_fails=True))
    rows = transmission.transmission_rows(probe, BOX, SETTINGS, [0.92])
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
