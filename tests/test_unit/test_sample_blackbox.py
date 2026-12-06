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


def test_cousa_has_a_visible_band_and_an_infrared_one():
    assert sampling.band_names("Cousa") == ["infrared", "visible"]
    assert sampling.band_names("SL50-2P2-Forward") == ["infrared"]
    visible = sampling.range_wavelengths("Cousa", COUSA_FILE_UM, "visible")
    assert INTERPOLATION_FEWEST <= len(visible) <= sampling.ZEMAX_MOST_WAVELENGTHS
    assert visible == sorted(visible) and visible[0] == pytest.approx(0.40)
    for required in (0.45, 0.51, 0.65):  # Rob, 2026-12-06
        assert any(abs(um - required) < 1e-9 for um in visible)
    # dense enough that interpolating anywhere from 0.40 to 0.675 um has a neighbour within 0.03
    inside = [um for um in visible if um <= 0.675 + 1e-9]
    assert max(b - a for a, b in zip(inside, inside[1:])) <= 0.03 + 1e-9
    assert visible[-1] < 0.80  # the infrared band starts at 0.80
    with pytest.raises(RuntimeError, match="no band"):
        sampling.range_wavelengths("Cousa", COUSA_FILE_UM, "ultraviolet")


def test_cousas_field_covers_a_point_two_millimetres_off_axis_at_its_focal_length():
    assert sampling.SAMPLED_FIELD_DEG["Cousa"] > math.degrees(math.atan(2.0 / 20.03))  # 5.7 deg


def refusing_probe(
    refused_below_um: float, middle_um: float | None = None, whole_table: bool = False
):
    """A stand-in for OpticStudio whose box refuses every wavelength below a limit (and one
    in the middle, if asked), by the wavelength set in the table. With ``whole_table`` the box
    gives an error at every wavelength while any one in the table is out of its range, as
    Zemax's did for Cousa in the visible."""
    table = []

    def set_table(probe, wavelengths):
        table[:] = wavelengths

    def out_of_range(um):
        return um < refused_below_um - 1e-9 or (
            middle_um is not None and abs(um - middle_um) < 1e-9
        )

    def trace(rays, surface, wave):
        um = table[wave - 1]
        bad = any(out_of_range(other) for other in table) if whole_table else out_of_range(um)
        return [{"error": 6 if bad else 0, "n": 0.0 if bad else 1.0} for _ in rays]

    return SimpleNamespace(trace=trace), set_table


def test_a_box_that_refuses_the_shortest_wavelengths_is_sampled_from_the_shortest_that_works(
    monkeypatch,
):
    probe, set_table = refusing_probe(0.43)
    monkeypatch.setattr(sampling, "set_wavelengths", set_table)
    asked = sampling.range_wavelengths("Cousa", COUSA_FILE_UM, "visible")
    sampling.NOTICES.clear()

    used, done = sampling.fall_back_to_working(probe, 2, asked, 0.80)

    assert used[0] == pytest.approx(0.43) and 0.45 in used and 0.40 not in used
    assert done["asked_shortest_um"] == 0.40 and done["refused_um"] == [0.40, 0.42]
    assert done["dropped_um"] == [0.40, 0.42] and len(sampling.NOTICES) == 1
    assert "Nothing to do by hand" in sampling.NOTICES[0]
    sampling.NOTICES.clear()


def test_a_box_that_fails_every_wavelength_for_one_short_one_names_only_that_one(monkeypatch):
    # Cousa's visible run: refused_um listed all 16 wavelengths, though only 0.40 was out of the
    # box's range and every other one was then traced
    probe, set_table = refusing_probe(0.405, whole_table=True)
    monkeypatch.setattr(sampling, "set_wavelengths", set_table)
    asked = sampling.range_wavelengths("Cousa", COUSA_FILE_UM, "visible")
    sampling.NOTICES.clear()

    used, done = sampling.fall_back_to_working(probe, 2, asked, 0.80)

    assert done["refused_um"] == [0.40] and done["dropped_um"] == [0.40]
    assert used[0] == pytest.approx(0.405) and len(used) == len(asked)
    assert "refuses 0.4 um." in sampling.NOTICES[0]
    sampling.NOTICES.clear()


def test_the_console_says_how_many_rays_were_traced_at_a_wavelength():
    entry = {"fit_rays_traced": 15322, "test_rays_traced": 3158}

    message = sampling.traced_message(0.405, entry, {"fit": 25_000, "test": 5_000})

    assert message.startswith("0.405 um: traced 15322 of 25000 fit rays (61 %) and 3158 of 5000")
    assert "63 %" in message and "outside the box's accepted rays" in message


def test_a_box_that_takes_every_wavelength_is_left_alone(monkeypatch):
    probe, set_table = refusing_probe(0.0)
    monkeypatch.setattr(sampling, "set_wavelengths", set_table)
    asked = sampling.range_wavelengths("Cousa", COUSA_FILE_UM, "visible")

    assert sampling.fall_back_to_working(probe, 2, asked, 0.80) == (asked, None)


def test_a_box_that_works_only_in_the_infrared_or_refuses_one_in_the_middle_stops_the_sampling(
    monkeypatch,
):
    asked = sampling.range_wavelengths("Cousa", COUSA_FILE_UM, "visible")
    probe, set_table = refusing_probe(0.85)
    monkeypatch.setattr(sampling, "set_wavelengths", set_table)
    with pytest.raises(RuntimeError, match="nothing in the visible can be sampled"):
        sampling.fall_back_to_working(probe, 2, asked, 0.80)

    probe, set_table = refusing_probe(0.43, middle_um=0.56)
    monkeypatch.setattr(sampling, "set_wavelengths", set_table)
    with pytest.raises(RuntimeError, match="not only the shortest"):
        sampling.fall_back_to_working(probe, 2, asked, 0.80)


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
    assert domain == {"pupil_radius_mm": 13.0, "largest_field_deg": 7.0}
    assert surfaces[1].SemiDiameter == 13.0
    assert surfaces[1].MechanicalSemiDiameter == 13.0  # widened with it (Cousa's was 10 mm)
    assert surfaces[1].ApertureData.CurrentTypeSettings._S_CircularAperture.MaximumRadius == 13.0
    assert fields[-1].Y == 7.0 and probe.oss.SystemData.Aperture.ApertureValue == 10.0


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


def test_a_fit_names_as_refused_only_the_wavelengths_a_run_dropped():
    from evaluation_tools.blackbox import fit_blackbox

    old_run = {
        "asked_shortest_um": 0.4,
        "used_shortest_um": 0.405,
        "refused_um": [0.4, 0.42, 0.44],
        "dropped_um": [0.4],
    }

    assert fit_blackbox.corrected_fall_back(old_run)["refused_um"] == [0.4]
