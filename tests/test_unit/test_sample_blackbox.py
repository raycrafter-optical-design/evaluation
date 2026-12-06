"""The sampling script's choices for a design that is not a Thorlabs box (Cousa), against a
stand-in for OpticStudio."""

from __future__ import annotations

import math
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from evaluation_tools.blackbox.surrogate_file import INTERPOLATION_FEWEST

# The script is run as one and imports its neighbour by name
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluation_tools" / "blackbox"))
import sample_blackbox as sampling  # noqa: E402

COUSA_FILE_UM = [0.91, 0.92, 0.93]


def test_cousa_is_sampled_across_its_own_range_and_at_its_own_wavelengths():
    wavelengths = sampling.range_wavelengths("Cousa", COUSA_FILE_UM)
    assert len(wavelengths) >= INTERPOLATION_FEWEST
    assert len(wavelengths) <= sampling.ZEMAX_MOST_WAVELENGTHS
    assert wavelengths == sorted(wavelengths)
    assert wavelengths[0] == pytest.approx(0.80) and wavelengths[-1] == pytest.approx(1.30)
    for needed in (*COUSA_FILE_UM, 1.09, 1.10, 1.12):
        assert any(abs(um - needed) < 1e-9 for um in wavelengths)
    assert not any(um < 0.8 - 1e-9 for um in wavelengths)  # Rob's 0.78 is outside its box's range


def test_the_thorlabs_lists_are_unchanged():
    wavelengths = sampling.range_wavelengths("SL50-2P2-Forward", [0.68, 0.8, 1.0, 1.3, 1.6])
    assert all(any(abs(um - r) < 1e-9 for um in wavelengths) for r in sampling.REQUIRED_UM)
    with pytest.raises(RuntimeError, match="no wavelength range"):
        sampling.range_wavelengths("Unknown", [1.0])


class Surface:
    def __init__(self, semi_diameter: float = 0.0, stop: bool = False) -> None:
        self.TypeName, self.Comment, self.Radius, self.Thickness = "Standard", "", math.inf, 0.0
        self.Material, self.SemiDiameter, self.IsStop = "", semi_diameter, stop
        self.apertures = []
        self.SemiDiameterCell = SimpleNamespace(MakeSolveFixed=lambda: None)
        self.MechanicalSemiDiameter = semi_diameter
        self.MechanicalSemiDiameterCell = SimpleNamespace(MakeSolveFixed=lambda: None)
        settings = SimpleNamespace(_S_CircularAperture=SimpleNamespace(MaximumRadius=0.0))
        self.ApertureData = SimpleNamespace(
            CurrentType="CircularAperture",
            CurrentTypeSettings=settings,
            CreateApertureTypeSettings=lambda kind: SimpleNamespace(
                _S_CircularAperture=SimpleNamespace(MaximumRadius=0.0)
            ),
            ChangeApertureTypeSettings=lambda new: setattr(
                self.ApertureData, "CurrentTypeSettings", new
            ),
        )


def stand_in_probe(aperture_type: str, value: float):
    surfaces = [Surface(), Surface(10.0, stop=True), Surface()]
    fields = [SimpleNamespace(X=0.0, Y=y) for y in (0.0, 3.0, -3.0)]
    data = SimpleNamespace(
        Aperture=SimpleNamespace(ApertureType=aperture_type, ApertureValue=value),
        Fields=SimpleNamespace(NumberOfFields=3, GetField=lambda number: fields[number - 1]),
    )
    lde = SimpleNamespace(NumberOfSurfaces=3, GetSurfaceAt=lambda number: surfaces[number])
    oss = SimpleNamespace(LDE=lde, SystemData=data, update_status=lambda: None)
    zos = SimpleNamespace(
        ZOSAPI=SimpleNamespace(
            Editors=SimpleNamespace(
                LDE=SimpleNamespace(SurfaceApertureTypes=SimpleNamespace(CircularAperture="C"))
            )
        )
    )
    return SimpleNamespace(oss=oss, zos=zos), surfaces, fields


SETTINGS = {
    "field_type": "Angle",
    "fields": [{"x": 0.0, "y": 0.0}, {"x": 0.0, "y": 3.0}, {"x": 0.0, "y": -3.0}],
}


def test_a_float_by_stop_size_file_is_widened_at_the_stop_and_the_vendors_usable_scan():
    probe, surfaces, fields = stand_in_probe("FloatByStopSize", 10.0)
    domain = sampling.widen(
        probe, SETTINGS | {"aperture_type": "FloatByStopSize", "aperture_value": 10.0}, "Cousa"
    )
    assert domain == {"pupil_radius_mm": 13.0, "largest_field_deg": 5.5}
    assert surfaces[1].SemiDiameter == 13.0
    assert surfaces[1].MechanicalSemiDiameter == 13.0  # widened with it (Cousa's was 10 mm)
    assert surfaces[1].ApertureData.CurrentTypeSettings._S_CircularAperture.MaximumRadius == 13.0
    assert fields[-1].Y == 5.5 and probe.oss.SystemData.Aperture.ApertureValue == 10.0


def test_an_entrance_pupil_file_is_widened_as_before_and_a_field_by_the_usual_factor():
    probe, surfaces, fields = stand_in_probe("EntrancePupilDiameter", 4.0)
    settings = SETTINGS | {"aperture_type": "EntrancePupilDiameter", "aperture_value": 4.0}
    domain = sampling.widen(probe, settings, "SL50-2P2")
    assert domain == {"pupil_radius_mm": 5.0, "largest_field_deg": pytest.approx(3.6)}
    assert probe.oss.SystemData.Aperture.ApertureValue == 10.0
    assert surfaces[1].SemiDiameter == 10.0  # the stop is left alone


def test_a_domain_zemax_does_not_launch_stops_the_sampling():
    domain = {"pupil_radius_mm": 13.0, "largest_field_deg": 5.5}
    tangent = math.tan(math.radians(5.5))

    def trace(rays, surface, wave, radius=13.0):
        out = []
        for hx, hy, px, py in rays:
            n = 1 / math.sqrt(1 + (hy * tangent) ** 2)
            out.append(
                {"x": px * radius, "y": py * radius, "l": 0.0, "m": hy * tangent * n, "n": n}
            )
        return out

    sampling.check_domain(SimpleNamespace(trace=trace), domain)
    with pytest.raises(RuntimeError, match="launches x"):
        sampling.check_domain(SimpleNamespace(trace=lambda *a: trace(*a, radius=10.0)), domain)


def test_a_ray_zemax_does_not_trace_is_reported_with_its_codes_and_wavelength():
    domain = {"pupil_radius_mm": 13.0, "largest_field_deg": 5.5}
    tangent = math.tan(math.radians(5.5))

    def trace(rays, surface, wave):
        out = []
        for hx, hy, px, py in rays:
            if wave == 2 and hy == 1.0:
                out.append(
                    {"error": 2, "vignette": 0, "x": 0.0, "y": 0.0, "l": 0.0, "m": 0.0, "n": 0.0}
                )
                continue
            n = 1 / math.sqrt(1 + (hy * tangent) ** 2)
            out.append(
                {
                    "error": 0,
                    "vignette": 0,
                    "x": px * 13.0,
                    "y": py * 13.0,
                    "l": 0.0,
                    "m": hy * tangent * n,
                    "n": n,
                }
            )
        return out

    sampling.check_domain(SimpleNamespace(trace=trace), domain)  # wavelength 1 only
    with pytest.raises(RuntimeError, match=r"wavelength 2, .*'error': 2"):
        sampling.check_domain(SimpleNamespace(trace=trace, status=lambda: ""), domain, waves=3)


def test_a_system_zemax_cannot_trace_is_reported_with_the_stage_and_status():
    def trace(rays, surface, wave):
        raise RuntimeError("Zemax's batch ray trace gave no result; system status: bad box")

    with pytest.raises(RuntimeError, match=r"after widening: .*bad box"):
        sampling.check_traceable(SimpleNamespace(trace=trace), "after widening")
    good = SimpleNamespace(trace=lambda *a: [{"n": 1.0}, {"n": 0.99}], status=lambda: "")
    sampling.check_traceable(good, "as loaded")
    empty = SimpleNamespace(
        trace=lambda *a: [{"n": 1.0}, {"error": 0, "n": 0.0}], status=lambda: ""
    )
    with pytest.raises(RuntimeError, match=r"as loaded: .*no direction.*'n': 0.0"):
        sampling.check_traceable(empty, "as loaded")


def test_a_stop_zemax_will_not_take_is_reported_with_its_status():
    probe, surfaces, fields = stand_in_probe("FloatByStopSize", 10.0)
    probe.oss.update_status = lambda: "Okay"
    sampling.set_stop_radius(probe.zos, probe, 13.0)
    probe.oss.update_status = lambda: "Invalid mechanical semi-diameter value 10 on surface 1!"
    with pytest.raises(RuntimeError, match="Invalid mechanical semi-diameter"):
        sampling.set_stop_radius(probe.zos, probe, 14.0)


# ---------------------------------------------- probing a design (review round 14)


def test_probing_a_design_loads_replaces_the_glass_and_probes(monkeypatch, tmp_path):
    """ZOSPy's ``load`` returns None, which ``Probe.attempt`` reads as a failure: the design's
    probe then probed nothing and reported no failed step."""
    import contextlib

    import probe_blackbox as probing

    calls = []
    lde = SimpleNamespace(NumberOfSurfaces=8)
    oss = SimpleNamespace(LDE=lde, load=lambda path: calls.append(("load", path)))
    settings = {"zmx": "vendor/Lens.zmx", "replaced_glass": {"surfaces": [5]}}

    @contextlib.contextmanager
    def opened(_zos, _oss, _design_dir, _settings):
        yield tmp_path / "Lens.zmx", {"loose_files": {}}

    monkeypatch.setattr(probing, "load_settings", lambda _design_dir: settings)
    monkeypatch.setattr(probing, "opened_lens_file", opened)
    monkeypatch.setattr(
        probing.zemax_replaced_glass, "replace_glass", lambda _zos, _oss, plan: plan["surfaces"]
    )
    monkeypatch.setattr(probing, "probe_loaded", lambda probe, _scratch: calls.append("probed"))
    failures = probing.probe_design(SimpleNamespace(), oss, tmp_path / "Lens", tmp_path / "out")
    assert failures == 0
    assert calls == [("load", tmp_path / "Lens.zmx"), "probed"]


def test_a_lens_file_zemax_did_not_load_is_a_failure():
    import probe_blackbox as probing

    probe = probing.Probe(None, SimpleNamespace(LDE=SimpleNamespace(NumberOfSurfaces=1)))
    probe.oss.load = lambda _path: None
    assert probe.attempt("load", lambda: probing.load_lens_file(probe, Path("x.zmx"))) is None
    assert "did not load" in probe.failed["load"]
