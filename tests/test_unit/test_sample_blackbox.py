"""The sampling script's choices for a design that is not a Thorlabs box (Cousa), against a
stand-in for OpticStudio."""

from __future__ import annotations

import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from evaluation_tools.blackbox.sampling_domain import SAMPLED_FIELD_DEG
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
    assert SAMPLED_FIELD_DEG["Cousa"] > math.degrees(math.atan(2.0 / 20.03))  # 5.7 deg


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


@pytest.mark.parametrize(
    ("name", "file_um", "longest_um"),
    [("LSM54-850", [0.75, 0.85, 0.95], 1.07), ("LSM54-1050", [0.95, 1.05, 1.15], 1.20)],
)
def test_the_two_lsm54_lenses_each_have_their_own_range(name, file_um, longest_um):
    wavelengths = sampling.range_wavelengths(f"{name}-Zemax-ZAR---Forward-Black-Box", file_um)
    assert set(file_um + sampling.REQUIRED_UM) <= set(wavelengths)
    assert (wavelengths[0], wavelengths[-1]) == (0.75, longest_um)
    assert max(b - a for a, b in zip(wavelengths, wavelengths[1:])) < 0.08  # um


def test_a_float_by_stop_size_file_is_widened_at_the_stop_and_the_vendors_usable_scan():
    probe, surfaces, fields = stand_in_probe("FloatByStopSize", 10.0)
    domain = sampling.widen(
        probe, SETTINGS | {"aperture_type": "FloatByStopSize", "aperture_value": 10.0}, "Cousa"
    )
    assert domain == {"pupil_radius_mm": 13.0, "largest_field_deg": 8.5}
    assert surfaces[1].SemiDiameter == 13.0
    assert surfaces[1].MechanicalSemiDiameter == 13.0  # widened with it (Cousa's was 10 mm)
    assert surfaces[1].ApertureData.CurrentTypeSettings._S_CircularAperture.MaximumRadius == 13.0
    assert fields[-1].Y == 8.5 and probe.oss.SystemData.Aperture.ApertureValue == 10.0


def test_an_entrance_pupil_file_is_widened_as_before_and_a_field_by_the_usual_factor():
    probe, surfaces, fields = stand_in_probe("EntrancePupilDiameter", 4.0)
    settings = SETTINGS | {"aperture_type": "EntrancePupilDiameter", "aperture_value": 4.0}
    domain = sampling.widen(probe, settings, "FTH100-1064")
    assert domain == {"pupil_radius_mm": 5.0, "largest_field_deg": pytest.approx(3.6)}
    assert probe.oss.SystemData.Aperture.ApertureValue == 10.0
    assert surfaces[1].SemiDiameter == 10.0  # the stop is left alone


@pytest.mark.parametrize(
    ("name", "own_radius_mm", "own_field_deg", "radius_mm", "field_deg"),
    [
        ("SL50-2P2", 2.0, 11.5, 6.0, 16.5),
        ("TL200-2P2", 10.0, 3.156, 16.0, 5.0),
        ("LSM04-BB", 2.0, 10.6, 5.0, 16.0),
        ("LSM54-850", 3.0, 14.5, 6.0, 21.0),
        ("LSM54-1050", 3.0, 14.5, 6.0, 24.0),
        ("GBE02-B_input", 4.25, 3.0, 6.6, 6.0),
        ("GBE02-B_output", 8.0, 8.0, 11.5, 18.0),
        ("FTH100-1064", 6.0, 20.0, 9.0, 24.0),  # not widened: as it was sampled
    ],
)
def test_each_box_is_sampled_as_far_as_was_decided(
    name, own_radius_mm, own_field_deg, radius_mm, field_deg
):
    probe, _surfaces, _fields = stand_in_probe("EntrancePupilDiameter", 2 * own_radius_mm)
    settings = {
        "field_type": "Angle",
        "fields": [{"x": 0.0, "y": own_field_deg}],
        "aperture_type": "EntrancePupilDiameter",
        "aperture_value": 2 * own_radius_mm,
    }
    domain = sampling.widen(probe, settings, name)
    assert domain["pupil_radius_mm"] == pytest.approx(radius_mm)
    assert domain["largest_field_deg"] == pytest.approx(field_deg)


def test_the_codes_of_the_blocked_rays_are_kept_apart():
    def trace(rays, surface, wave):
        errors = [0, 6, 0, 3] if surface > 1 else [0, 0, 0, 3]
        vignettes = [0, 0, 3, 0] if surface > 1 else [0] * 4
        numbers = dict.fromkeys(("x", "y", "z", "l", "m", "n", "opd"), 1.0)
        return [{**numbers, "error": e, "vignette": v} for e, v in zip(errors, vignettes)]

    sampled = sampling.trace_samples(SimpleNamespace(trace=trace), np.zeros((4, 4)), 3, 1)

    assert sampled["error"].tolist() == [0, 6, 0, 3]
    assert sampling.blocked_by_code(sampled) == {
        "error 6, vignetting 0": 1,
        "error 0, vignetting 3": 1,
        "error 3, vignetting 0": 1,
        "of these, not launched": 1,
    }


def test_a_wide_field_is_read_as_the_angle_zemax_launches_it_at():
    def trace(rays, surface, wave, scale=1.0):
        out = []
        for hx, hy, _px, _py in rays:
            x, y = (math.tan(math.radians(11.5 * h * scale)) for h in (hx, hy))
            n = 1 / math.sqrt(1 + x * x + y * y)
            out.append({"error": 0, "l": x * n, "m": y * n, "n": n})
        return out

    settings = {"field_type": "Angle", "fields": [{"x": 0, "y": 11.5}], "primary_wavelength": 2}
    points = [(0.0, 16.0), (10.15, 10.0)]
    (tall, skew) = sampling.wide_field_angles(SimpleNamespace(trace=trace), settings, points)
    assert tall == {"x": 0.0, "y": pytest.approx(16.0)}
    assert skew == {"x": pytest.approx(10.15), "y": pytest.approx(10.0)}

    other = SimpleNamespace(trace=lambda *a: trace(*a, scale=0.9))
    with pytest.raises(RuntimeError, match="asked for"):
        sampling.wide_field_angles(other, settings, points)
    heights = settings | {"field_type": "RealImageHeight"}  # there the angle is the answer
    assert sampling.wide_field_angles(other, heights, points)[0]["y"] == pytest.approx(14.4)


def write_run(folder: Path, text: str, samples: bool = True) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "info.json").write_text(text)
    if samples:
        (folder / "samples.npz").write_text(text)


def test_earlier_samples_are_set_aside_by_a_run_that_worked_and_left_alone_by_one_that_failed(
    tmp_path,
):
    output = tmp_path / "samples_range"
    here = output / "Cousa" / "infrared"
    write_run(here, "old")
    write_run(output / "Cousa" / "visible", "other band")

    write_run(tmp_path / "failed", "failed", samples=False)
    sampling.keep_run(output, Path("Cousa/infrared"), tmp_path / "failed", worked=False)
    assert (here / "samples.npz").read_text() == (here / "info.json").read_text() == "old"
    assert (here / "info_failed.json").read_text() == "failed"

    for text in ("new", "newer"):
        write_run(tmp_path / text, text)
        sampling.keep_run(output, Path("Cousa/infrared"), tmp_path / text, worked=True)
        assert (here / "samples.npz").read_text() == text
    aside = tmp_path / "superseded" / "samples_range" / "Cousa"
    assert sorted(path.read_text() for path in aside.glob("infrared_*/samples.npz")) == [
        "new",
        "old",
    ]
    assert (output / "Cousa" / "visible" / "samples.npz").read_text() == "other band"


class EmptyBox:
    """A stand-in for OpticStudio and the probe with a "box" that is 10 mm of air and stops rays
    further than 7 mm from the axis: enough to run a whole sampling."""

    def __init__(self) -> None:
        self.fields = [SimpleNamespace(X=0.0, Y=y) for y in (0.0, 11.5)]
        self.aperture = SimpleNamespace(ApertureType="EntrancePupilDiameter", ApertureValue=4.0)
        self.oss = SimpleNamespace(
            SystemData=SimpleNamespace(
                Aperture=self.aperture,
                Fields=SimpleNamespace(
                    NumberOfFields=2, GetField=lambda number: self.fields[number - 1]
                ),
            )
        )

    def status(self):
        return "Okay"

    def settings(self):
        return {
            "field_type": "Angle",
            "fields": [{"x": each.X, "y": each.Y} for each in self.fields],
            "aperture_type": "EntrancePupilDiameter",
            "aperture_value": self.aperture.ApertureValue,
            "wavelengths_um": [0.68, 0.8],
            "primary_wavelength": 2,
        }

    def surfaces(self):
        kinds = ("Standard", "Standard", "Black Box Lens", "Standard", "Standard")
        return [{"surface": n, "type": k, "is_stop": n == 1} for n, k in enumerate(kinds)]

    def trace(self, rays, surface, wave, from_surface=None):
        out = []
        for ray in rays:
            if from_surface is None:
                hx, hy, px, py = ray
                largest = math.radians(self.fields[-1].Y)
                tx, ty = math.tan(hx * largest), math.tan(hy * largest)
                n = 1 / math.sqrt(1 + tx * tx + ty * ty)
                radius = self.aperture.ApertureValue / 2
                x, y, l_, m = px * radius, py * radius, tx * n, ty * n
            else:
                x, y, _z, l_, m, n = ray
            z = 10.0 if surface > 1 else 0.0
            x, y = x + z * l_ / n, y + z * m / n
            error = 6 if surface > 1 and math.hypot(x, y) > 7.0 else 0
            numbers = {"x": x, "y": y, "z": 0.0, "l": l_, "m": m, "n": n, "opd": z / n}
            out.append(numbers | {"error": error, "vignette": 0})
        return out

    def operand(self, name, int1=0, int2=0, *data):
        if name != "OPTH":
            return 0.0
        start, end = self.trace([data], 1, 1)[0], self.trace([data], 3, 1)[0]
        return end["opd"] + start["l"] * start["x"] + start["m"] * start["y"]


def test_a_whole_sampling_of_a_design_can_be_read_by_the_fit(monkeypatch, tmp_path):
    import contextlib

    from evaluation_tools.blackbox.fit_blackbox import load_samples
    from evaluation_tools.blackbox.sampling_domain import sampled_as_asked

    box = EmptyBox()
    replacements = {
        "Probe": lambda zos, oss: box,
        "read_settings": lambda probe: box.settings(),
        "read_surfaces": lambda probe: box.surfaces(),
        "unfold_before_box": lambda probe: None,
        "fields_as_angles": lambda probe: None,  # the fields are angles
        "opened_lens_file": lambda *a: contextlib.nullcontext(("box.zmx", {})),
        "load_lens_file": lambda probe, source: None,
        "load_settings": lambda folder: {
            "zar": "vendor/box.zar",
            "wide_fields": {"fields": [[0, 14.1], [10.15, 10]]},
        },
        "FIT_RAYS": 200,
        "TEST_RAYS": 50,
    }
    for name, value in replacements.items():
        monkeypatch.setattr(sampling, name, value)

    zos = SimpleNamespace(version="24")
    assert sampling.sample_design(zos, None, Path("SL50-2P2"), tmp_path / "samples", False)

    folder = tmp_path / "samples" / "SL50-2P2"
    info, data = load_samples(folder)
    assert sampled_as_asked(folder, "SL50-2P2")
    assert info["domain"] == {"pupil_radius_mm": 6.0, "largest_field_deg": 16.5}
    assert data["w1_fit_error"].shape == (400,)  # twice the usual number
    blocked = info["wavelengths"][0]["fit_rays_blocked_by_code"]
    assert blocked == {"error 6, vignetting 0": int((data["w1_fit_error"] == 6).sum())}
    assert [row["field"] for row in info["reference_wide"]] == [1, 2, 1, 2]
    # the skew field starts at the file's own pupil, and moves by its own angle in x
    moved = data["reference_wide_w2_f2_x"][0] - 2.0 * data["reference_pupil"][0, 0]
    assert moved == pytest.approx(10.0 * math.tan(math.radians(10.15)))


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
