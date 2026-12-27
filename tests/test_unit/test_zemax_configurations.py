"""The Zemax steps for scanners part way along the path and obstructions (raycrafter #387,
#374): every configuration of an exported file, and Zemax's diffraction encircled energy."""

from types import SimpleNamespace

import pytest

from evaluation_tools.from_zemax import (
    make_zemax_reference,
    zemax_configurations,
    zemax_settings,
)
from evaluation_tools.from_zemax.zemax_settings import beam_analyses, planned_systems

SAMPLING = {
    "fft_pupil": "S_64x64",
    "wavefront_map": "S_64x64",
    "huygens_pupil": "S_64x64",
    "huygens_image": "S_64x64",
    "huygens_image_delta_um": 1.0,
    "mtf_max_per_mm": 100.0,
}


def test_each_configuration_is_a_system_only_when_the_settings_ask_for_it():
    settings = {"as_exported": {"field_type": "Angle"}, "sampling": SAMPLING}
    assert zemax_settings.EACH_CONFIGURATION not in planned_systems(settings)
    settings["as_exported"]["also_each_configuration"] = True
    assert planned_systems(settings) == ["as_exported", zemax_settings.EACH_CONFIGURATION]


class FakeConfigurations:
    """Zemax's multi-configuration editor: how many there are, and which is current."""

    def __init__(self, count):
        self.NumberOfConfigurations = count
        self.current = None

    def SetCurrentConfiguration(self, number):  # noqa: N802 (Zemax's name)
        self.current = number


class FakeRun:
    """What ``trace_each_configuration`` needs of a run: Zemax's editor, settings and writers."""

    def __init__(self, count):
        self.oss = SimpleNamespace(MCE=FakeConfigurations(count))
        self.settings = {"sampling": SAMPLING}
        self.written = {}

    def attempt(self, step, function):
        return function()

    def write_csv(self, relative, rows):
        self.written[relative] = rows


def test_every_configuration_is_traced_at_every_field_and_labelled(monkeypatch):
    run = FakeRun(count=3)
    windows = []

    def fake_numbers(run, hx, hy):
        return {"chief_x_mm": 0.0, "chief_y_mm": 10.0 * run.oss.MCE.current + hy}

    def fake_trace(run, hx, hy, surface):
        return [{"px": 0.0, "py": 0.0, "X": 0.0, "Y": 10.0 * run.oss.MCE.current + hy}]

    monkeypatch.setattr(zemax_configurations, "beam_numbers", fake_numbers)
    monkeypatch.setattr(zemax_configurations, "trace_pupil", fake_trace)
    monkeypatch.setattr(
        zemax_configurations,
        "write_analyses",
        lambda run, folder, analyses: windows.append((folder, analyses[0][2]["Field"])),
    )
    warned = []
    monkeypatch.setattr(
        zemax_configurations, "check_same_ray", lambda *arguments: warned.append(arguments)
    )
    fields = [(1, (0.0, 0.0, 0.0, 0.0)), (2, (0.0, 0.5, 0.0, 1.0))]

    count = zemax_configurations.trace_each_configuration(
        run, "as_exported_configurations", fields, "deg", afocal=False
    )

    assert count == 3
    numbers = run.written["as_exported_configurations/configurations.csv"]
    assert [(row["configuration"], row["field"]) for row in numbers] == [
        (1, 1), (1, 2), (2, 1), (2, 2), (3, 1), (3, 2),
    ]  # fmt: skip
    # Each row's numbers were taken with its own configuration current.
    assert [row["chief_y_mm"] for row in numbers] == [10.0, 11.0, 20.0, 21.0, 30.0, 31.0]
    assert numbers[1]["field_y_deg"] == 0.5
    rays = run.written["as_exported_configurations/rays_at_image.csv"]
    assert [ray["configuration"] for ray in rays] == [1, 1, 2, 2, 3, 3]
    assert len(warned) == 6
    assert windows[:2] == [
        ("as_exported_configurations/configuration_1/field_+0_deg", 1),
        ("as_exported_configurations/configuration_1/field_+0p5_deg", 2),
    ]
    assert len(windows) == 6


def test_the_diffraction_encircled_energy_is_asked_for_only_when_the_settings_say_so():
    assert "diffraction_encircled_energy" not in [a[0] for a in beam_analyses(SAMPLING, 1)]
    asked = beam_analyses({**SAMPLING, "encircled_energy": True}, 2)
    (energy,) = [a for a in asked if a[0] == "diffraction_encircled_energy"]
    assert energy[1] == "DiffractionEncircledEnergy"
    assert energy[2] == {"Field": 2, "Wavelength": 1, "SampleSize": "S_64x64"}


def test_each_scanner_tilt_is_read_back_and_a_tilt_that_never_changes_is_warned_of(monkeypatch):
    run = FakeRun(count=3)
    run.warnings = []
    run.warn = run.warnings.append
    tilts_deg = {1: -5.0, 2: 0.0, 3: 5.0}
    stuck_deg = 0.0  # a break that the configurations do not move
    monkeypatch.setattr(
        zemax_configurations,
        "read_parameter",
        lambda run, surface, parameter: (
            tilts_deg[run.oss.MCE.current] if surface == 9 else stuck_deg
        ),
    )
    monkeypatch.setattr(zemax_configurations, "beam_numbers", lambda run, hx, hy: {})
    monkeypatch.setattr(zemax_configurations, "trace_pupil", lambda *arguments: [])
    monkeypatch.setattr(zemax_configurations, "write_analyses", lambda *arguments: None)
    operands = [
        {"operand": "PRAM", "parameters": [9, 3], "values": [-5.0, 0.0, 5.0]},
        {"operand": "PRAM", "parameters": [11, 3], "values": ["5", "0", "-5"]},
    ]

    zemax_configurations.trace_each_configuration(
        run, "as_exported_configurations", [(1, (0.0, 0.0, 0.0, 0.0))], "deg", False, operands
    )

    numbers = run.written["as_exported_configurations/configurations.csv"]
    assert [row["surface_9_parameter_3"] for row in numbers] == [-5.0, 0.0, 5.0]
    assert [row["surface_11_parameter_3"] for row in numbers] == [0.0, 0.0, 0.0]
    assert any(
        "surface_11_parameter_3 is the same in every configuration" in w for w in run.warnings
    )
    # Configurations 1 and 3 leave surface 11 at 0, not the operand's +5 and -5.
    assert sum("surface 11 parameter 3 is 0.0, not the operand's" in w for w in run.warnings) == 2
    assert not any("surface 9" in w for w in run.warnings)


# ----------------------------------------------- a file made in Zemax (raycrafter #524) ---
def test_a_file_made_in_zemax_is_run_in_each_configuration_only_when_the_settings_ask():
    settings = {"own_fields": {"field_type": "Angle"}, "sampling": SAMPLING}
    assert zemax_settings.EACH_OWN_CONFIGURATION not in planned_systems(settings)
    settings["own_fields"]["also_each_configuration"] = True
    assert planned_systems(settings) == ["own_fields", zemax_settings.EACH_OWN_CONFIGURATION]
    # A design made in RayCrafter keeps its own step, as before.
    exported = {"as_exported": {"also_each_configuration": True}, "sampling": SAMPLING}
    assert planned_systems(exported) == ["as_exported", zemax_settings.EACH_CONFIGURATION]


def test_parallel_light_is_run_in_each_configuration_with_afocal_image_space(monkeypatch):
    own = {"field_type": "Angle", "also_afocal": True}
    settings = {"own_fields": own, "sampling": SAMPLING}
    afocal = zemax_settings.EACH_AFOCAL_CONFIGURATION
    assert afocal not in planned_systems(settings)  # an afocal run alone stays as it was
    own["also_each_configuration"] = True
    assert planned_systems(settings)[-2:] == ["own_fields_afocal", afocal]

    run = FakeRun(count=2)
    aperture = SimpleNamespace(AFocalImageSpace=False)
    run.oss.SystemData = SimpleNamespace(Aperture=aperture)
    run.oss.update_status = lambda: None
    run.write_json = lambda relative, content: None
    seen = []
    monkeypatch.setattr(make_zemax_reference, "open_design", lambda run, source: None)
    monkeypatch.setattr(
        make_zemax_reference,
        "read_system",
        lambda run: {"field_type": "Angle", "configurations": []},
    )
    monkeypatch.setattr(
        make_zemax_reference, "numbered_fields", lambda system: [(1, (0.0, 0.0, 0.0, 0.0))]
    )
    monkeypatch.setattr(zemax_configurations, "beam_numbers", lambda run, hx, hy: {})
    monkeypatch.setattr(zemax_configurations, "trace_pupil", lambda *arguments: [{"Y": 0.0}])
    monkeypatch.setattr(
        zemax_configurations, "check_same_ray", lambda run, step, row, traced, afocal: None
    )
    monkeypatch.setattr(
        zemax_configurations,
        "write_analyses",
        lambda run, folder, analyses: seen.append((folder, aperture.AFocalImageSpace)),
    )

    make_zemax_reference.do_each_afocal_configuration(run, None, afocal)

    assert seen == [
        (f"{afocal}/configuration_1/field_+0_deg", True),
        (f"{afocal}/configuration_2/field_+0_deg", True),
    ]


def fake_system(run):
    """``read_system`` of a system whose second field and wavelength change with the
    configuration, with a coordinate break at surface 1."""
    current = run.oss.MCE.current
    return {
        "fields": [{"x": 0.0, "y": 0.0}, {"x": 0.0, "y": float(current)}],
        "wavelengths_um": [{"wavelength": 0.5 + current / 10, "primary": True}],
        "surfaces": [
            {"surface": 0, "type": "Standard"},
            {"surface": 1, "type": "Coordinate Break"},
            {"surface": 2, "type": "Standard", "thickness_mm": 10.0 * current},
        ],
    }


def fake_fields(system):
    """``numbered_fields``: (number, (x, y, Hx, Hy)), normalised by the largest."""
    largest = max(field["y"] for field in system["fields"])
    return [
        (number, (0.0, field["y"], 0.0, field["y"] / largest))
        for number, field in enumerate(system["fields"], start=1)
    ]


def test_each_configuration_of_a_file_made_in_zemax_is_read_back_at_its_own_fields(monkeypatch):
    run = FakeRun(count=3)
    run.warnings = []
    run.warn = run.warnings.append
    run.json = {}
    run.write_json = lambda relative, content: run.json.__setitem__(relative, content)
    monkeypatch.setattr(
        zemax_configurations,
        "beam_numbers",
        lambda run, hx, hy: {"chief_y_mm": 10.0 * run.oss.MCE.current + hy},
    )
    monkeypatch.setattr(
        zemax_configurations, "trace_pupil", lambda run, hx, hy, surface: [{"Y": hy}]
    )
    monkeypatch.setattr(zemax_configurations, "check_same_ray", lambda *arguments: None)
    monkeypatch.setattr(
        zemax_configurations,
        "read_parameter",
        lambda run, surface, parameter: run.oss.MCE.current * 100 + parameter,
    )

    count = zemax_configurations.read_back_each_configuration(
        run, "own_fields_configurations", fake_system, fake_fields, "deg"
    )

    assert count == 3
    system = run.json["own_fields_configurations/configuration_2/system.json"]
    assert system["surfaces"][2]["thickness_mm"] == 20.0
    assert system["coordinate_break_parameters"] == {"1": [201, 202, 203, 204, 205, 206]}
    numbers = run.written["own_fields_configurations/configurations.csv"]
    # Each configuration at its own fields and wavelength, its numbers taken with it current.
    assert [(row["configuration"], row["field_y_deg"]) for row in numbers] == [
        (1, 0.0), (1, 1.0), (2, 0.0), (2, 2.0), (3, 0.0), (3, 3.0),
    ]  # fmt: skip
    assert [row["wavelength_um"] for row in numbers[::2]] == pytest.approx([0.6, 0.7, 0.8])
    assert [row["chief_y_mm"] for row in numbers] == [10.0, 11.0, 20.0, 21.0, 30.0, 31.0]
    assert len(run.written["own_fields_configurations/rays_at_image.csv"]) == 6
    assert not run.warnings


def test_a_file_whose_configurations_all_read_back_the_same_is_warned_of(monkeypatch):
    run = FakeRun(count=2)
    run.warnings = []
    run.warn = run.warnings.append
    run.write_json = lambda relative, content: None
    monkeypatch.setattr(zemax_configurations, "beam_numbers", lambda run, hx, hy: {})
    monkeypatch.setattr(zemax_configurations, "trace_pupil", lambda *arguments: [])
    monkeypatch.setattr(zemax_configurations, "read_parameter", lambda *arguments: 0.0)
    same = {"fields": [{"x": 0.0, "y": 1.0}], "wavelengths_um": [], "surfaces": []}

    zemax_configurations.read_back_each_configuration(
        run, "own_fields_configurations", lambda run: dict(same), fake_fields, "deg"
    )

    assert any("the same in every configuration" in warning for warning in run.warnings)
