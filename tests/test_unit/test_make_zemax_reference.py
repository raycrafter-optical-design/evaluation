"""Tests for the parts of the Zemax reference script that need no Zemax."""

import json
import math
from types import SimpleNamespace

import pytest

from evaluation_tools.from_zemax import make_zemax_reference as reference
from evaluation_tools.from_zemax import zemax_settings, zemax_windows


def test_hexapolar_pupil_has_the_centre_first_and_stays_inside():
    px, py = zemax_settings.hexapolar_pupil(10)
    assert (px[0], py[0]) == (0.0, 0.0)
    assert len(px) == len(py) == 1 + 3 * 10 * 11
    assert max(math.hypot(x, y) for x, y in zip(px, py)) == pytest.approx(1.0)
    assert max(map(abs, px)) <= 1.0 and max(map(abs, py)) <= 1.0


def test_angle_label():
    labels = [zemax_settings.angle_label(angle) for angle in (4, -8, 0, -0.0, 2.75)]
    assert labels == ["+4", "-8", "+0", "+0", "+2p75"]


def test_chosen_configurations_takes_the_first_of_equal_angles():
    assert zemax_settings.chosen_configurations([7, -8, 0, 7], [0, 7]) == [3, 1]
    with pytest.raises(ValueError, match="no configuration at 3 deg"):
        zemax_settings.chosen_configurations([7, -8], [3])


def test_the_folder_is_taken_out_of_the_text():
    text = "Title\nFile : C:\\Users\\Some Body\\a b\\lens.zmx\nEnd"
    assert zemax_settings.without_folder(text) == "Title\nFile : lens.zmx\nEnd"
    text = "Glass catalogue: D:\\My Documents\\Zemax\\SCHOTT.AGF\nEnd"
    assert zemax_settings.without_folder(text) == "Glass catalogue: SCHOTT.AGF\nEnd"


def test_a_glass_without_data_stops_the_run():
    good = {"surface": 1, "material": "N-BK7", "index": 1.508}
    mirror = {"surface": 2, "material": "MIRROR", "index": -1.0}
    coordinate_break = {"surface": 3, "material": "-", "index": 1.0}
    reference.check_glasses([good, mirror, coordinate_break])
    with pytest.raises(SystemExit, match="BK7"):
        reference.check_glasses([{"surface": 7, "material": "BK7", "index": 1.0}])


def test_a_telecentric_object_space_that_zemax_does_not_take_is_a_warning():
    """Only where the design says that it has one (a tissue phantom's cones)."""
    system = {
        "field_type": "ObjectHeight",
        "fields": [{"x": 0.0, "y": 0.5}],
        "afocal_image_space": False,
        "telecentric_object_space": False,
        "wavelengths_um": [{"wavelength": 0.52}],
        "aperture_type": "ObjectSpaceNA",
        "aperture_value": 0.1,
    }
    expected = {
        "field_type": "ObjectHeight",
        "fields_y": [0.5],
        "afocal_image_space": False,
        "wavelengths_um": [0.52],
        "aperture_type": "ObjectSpaceNA",
        "aperture_value": 0.1,
    }
    warnings: list[str] = []
    run = SimpleNamespace(settings={"as_exported": expected}, warn=warnings.append)
    reference.check_as_expected(run, system)
    assert warnings == []
    expected["telecentric_object_space"] = True
    reference.check_as_expected(run, system)
    assert len(warnings) == 1 and "telecentric_object_space is False" in warnings[0]


def test_extent_uses_only_rays_that_were_traced():
    rays = [
        {"X": 3.0, "Y": 4.0, "ErrorCode": 0, "vignetteCode": 5},
        {"X": 0.0, "Y": -1.0, "ErrorCode": 0, "vignetteCode": 0},
        {"X": 99.0, "Y": 99.0, "ErrorCode": 2, "vignetteCode": 0},
    ]
    result = reference.extent(rays)
    assert (result["rays"], result["vignetted"], result["max_radius_mm"]) == (2, 1, 5.0)


def test_settings_of_the_designs_load_and_plan_every_system():
    folders = [
        path.parent
        for root in zemax_settings.DESIGNS
        for path in root.glob("*/zemax_analyses.json")
    ]
    assert folders
    for folder in folders:
        settings = zemax_settings.load_settings(folder)
        assert zemax_settings.planned_systems(settings)
        json.dumps(zemax_settings.field_analyses(settings["sampling"]))


def test_copying_waits_for_a_file_that_is_held_open(tmp_path, monkeypatch):
    source, destination = tmp_path / "source", tmp_path / "destination"
    (source / "folder").mkdir(parents=True)
    (source / "folder" / "a.txt").write_text("text")
    real_copy, calls = reference.shutil.copyfile, []

    def held_open_once(path, target):
        calls.append(path)
        if len(calls) == 1:
            raise OSError(22, "Invalid argument")
        return real_copy(path, target)

    monkeypatch.setattr(reference.shutil, "copyfile", held_open_once)
    monkeypatch.setattr(reference.time, "sleep", lambda seconds: None)
    reference.copy_output(source, destination)
    assert (destination / "folder" / "a.txt").read_text() == "text"
    assert len(calls) == 2


def test_planned_systems_has_the_flat_image_ones_only_if_asked_for():
    plain = {"as_authored": {}, "field_sweep": {}}
    assert zemax_settings.planned_systems(plain) == ["as_authored", "field_sweep"]
    flat = {"as_authored": {"also_flat_image": True}, "field_sweep": {"also_flat_image": True}}
    assert zemax_settings.planned_systems(flat) == [
        "as_authored",
        "as_authored_flat_image",
        "field_sweep",
        "field_sweep_flat_image",
    ]


def exported_settings(**changes):
    expected = {
        "field_type": "ObjectHeight",
        "fields_y": [0, 0.5],
        "afocal_image_space": False,
        "wavelengths_um": [0.555],
        "aperture_type": "ObjectSpaceNA",
        "aperture_value": 0.25,
    }
    sampling = {
        "ray_rings": 10,
        "fft_pupil": "S_256x256",
        "wavefront_map": "S_64x64",
        "huygens_pupil": "S_128x128",
        "huygens_image": "S_128x128",
        "huygens_image_delta_um": 2.0,
        "mtf_max_per_mm": 45.0,
        "focus_range_mm": 5.0,
    }
    return {"as_exported": expected | changes, "sampling": sampling}


def system_as_read(**changes):
    system = {
        "field_type": "ObjectHeight",
        "fields": [{"x": 0.0, "y": 0.0}, {"x": 0.0, "y": 0.5}],
        "afocal_image_space": False,
        "wavelengths_um": [{"wavelength": 0.555, "primary": True}],
        "aperture_type": "ObjectSpaceNA",
        "aperture_value": 0.25,
    }
    return system | changes


def run_as_exported(tmp_path, monkeypatch, settings, system, name="as_exported"):
    """Run ``do_own_fields`` on an exported design with every question to Zemax answered by a stand-in."""
    run = reference.Run(None, None, tmp_path, settings)
    ray = {"px": 0.0, "py": 0.0, "X": 1.0, "Y": 2.0}
    numbers = {"chief_x_mm": 1.0, "chief_y_mm": 2.0}
    analyses = []
    monkeypatch.setattr(reference, "open_design", lambda *_: system)
    monkeypatch.setattr(reference, "beam_numbers", lambda *_: dict(numbers))
    monkeypatch.setattr(reference, "trace_pupil", lambda *_: [dict(ray)])
    monkeypatch.setattr(reference, "surface_rows", lambda run, hx, hy, label: [dict(label)])
    for module in (reference, zemax_windows):  # the prescription, and every other analysis
        monkeypatch.setattr(module, "run_analysis", lambda run, name, *_: analyses.append(name))
    monkeypatch.setattr(
        reference,
        "save_as_zemax_writes_it",
        lambda run, source, name: analyses.append(f"{name}/saved_by_zemax"),
    )
    reference.do_own_fields(run, tmp_path / "design.zmx", name)
    return run, analyses


def test_an_exported_design_is_run_at_its_own_fields(tmp_path, monkeypatch):
    run, analyses = run_as_exported(tmp_path, monkeypatch, exported_settings(), system_as_read())
    assert run.failed == [] and run.warnings == []
    assert "as_exported/field_+0p5_mm/huygens_psf" in analyses
    header = (tmp_path / "as_exported/field_scan.csv").read_text().splitlines()[0]
    assert header.startswith("field_y_mm,")
    assert len((tmp_path / "as_exported/surfaces.csv").read_text().splitlines()) == 3


def test_a_bench_with_a_vendors_box_spliced_in_is_not_saved_by_zemax(tmp_path, monkeypatch):
    # The file Zemax is given holds the vendor's surfaces, which are never committed.
    _, analyses = run_as_exported(tmp_path, monkeypatch, exported_settings(), system_as_read())
    assert "as_exported/saved_by_zemax" in analyses
    checked = []
    monkeypatch.setattr(
        reference.zemax_box_check, "check_boxes_read", lambda *arguments: checked.append(arguments)
    )
    assert checked == []  # a design without boxes is not asked
    settings = exported_settings() | {"black_box_files": {"Maker Box": "../../blackbox/Box"}}
    run, analyses = run_as_exported(tmp_path / "bench", monkeypatch, settings, system_as_read())
    assert "as_exported/saved_by_zemax" not in analyses
    assert [arguments[0] for arguments in checked] == [run]  # Zemax's verdict on the loaded bench


def test_a_design_with_only_the_axis_has_no_field_scan(tmp_path, monkeypatch):
    run, _ = run_as_exported(
        tmp_path,
        monkeypatch,
        exported_settings(fields_y=[0]),
        system_as_read(fields=[{"x": 0.0, "y": 0.0}]),
    )
    assert run.failed == [] and run.warnings == []
    assert not (tmp_path / "as_exported/field_scan.csv").exists()


def test_a_file_zemax_reads_differently_gives_a_warning(tmp_path, monkeypatch):
    system = system_as_read(afocal_image_space=True, aperture_value=0.3)
    run, _ = run_as_exported(tmp_path, monkeypatch, exported_settings(), system)
    assert len(run.warnings) == 2
    assert "afocal_image_space is True" in run.warnings[0]


def test_the_stop_size_of_a_float_by_stop_size_design_is_checked(tmp_path, monkeypatch):
    # Zemax reports the stop's semi-diameter as the aperture value: a diameter is a mistake.
    settings = exported_settings(aperture_type="FloatByStopSize", aperture_value=11.0)
    system = system_as_read(aperture_type="FloatByStopSize", aperture_value=5.5)
    run, _ = run_as_exported(tmp_path, monkeypatch, settings, system)
    assert run.warnings == ["as_exported: aperture_value is 5.5; the design says 11.0"]

    settings = exported_settings(aperture_type="FloatByStopSize", aperture_value=5.5)
    run, _ = run_as_exported(tmp_path, monkeypatch, settings, system)
    assert run.warnings == []


def test_an_apodization_is_compared_without_crashing_on_an_odd_factor():
    gaussian = {"type": "Gaussian", "factor": 1.0}
    assert reference.apodization_is(("Gaussian", 1.0), gaussian)
    assert not reference.apodization_is(("Gaussian", 0.5), gaussian)
    assert not reference.apodization_is(("Gaussian", None), gaussian)  # NaN, as plain() gives it
    assert not reference.apodization_is(("Gaussian", "odd"), gaussian)
    assert not reference.apodization_is(("Uniform", 1.0), gaussian)
    assert reference.apodization_is(("Uniform", None), {"type": "Uniform"})


def test_the_readme_lists_the_files_zemax_writes_on_its_own(tmp_path):
    run = reference.Run(None, None, tmp_path, exported_settings())
    run.path("as_exported/saved_by_zemax.zmx").write_text("", encoding="utf-8")
    (tmp_path / "as_exported/saved_by_zemax.ZDA").write_text("", encoding="utf-8")  # by Zemax
    summary = {"zmx": "design.zmx", "versions": {"opticstudio": "x"}, "date": "2026-12-03"}
    reference.write_readme(run, "design", summary)
    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "| `as_exported/saved_by_zemax.ZDA` |" in readme
    assert "| `as_exported/saved_by_zemax.zmx` |" in readme
    assert "| `README.md` |" not in readme


def test_a_design_that_cannot_be_loaded_does_not_stop_the_others(monkeypatch):
    def load(folder):
        if folder.name == "stale":
            raise SystemExit("the export does not fit its record. Nothing was analysed.")
        return {"zmx": f"{folder.name}.zmx"}

    monkeypatch.setattr(reference, "find_design", lambda name: reference.Path(name))
    monkeypatch.setattr(reference, "load_settings", load)
    plans, stopped = reference.load_plans(["a", "stale", "b"])
    assert [folder.name for folder, _ in plans] == ["a", "b"]
    assert stopped == ["stale"]


def test_an_afocal_chief_ray_is_compared_on_the_image_surface():
    # objective_at_infinity_ideal, field 3: the trace ends on the exit pupil 50 mm before the
    # image, on the axis; carried on, it reaches the operands' -2.5 mm (raycrafter #203).
    cosine = 1 / math.sqrt(1 + 0.05**2)  # the ray leaves at tan(angle) = 2.5 mm / 50 mm
    ray = {"X": 0.0, "Y": -4.4e-16, "Z": -50.0, "L": 0.0, "M": -0.05 * cosine, "N": cosine}
    numbers = {"chief_x_mm": 0.0, "chief_y_mm": -2.5}
    run = reference.Run(None, None, None, exported_settings())
    reference.check_same_ray(run, "field 3", numbers, [ray], afocal=True)
    assert run.warnings == []
    reference.check_same_ray(run, "field 3", numbers, [ray], afocal=False)  # Z is then a sag
    assert len(run.warnings) == 1


def test_settings_may_differ_by_field_and_skip_analyses():
    sampling = exported_settings()["sampling"] | {
        "huygens_image_delta_um": [0.25, 3.0],
        "skip": ["fft_mtf"],
    }
    analyses = {name: values for name, _, values in zemax_settings.beam_analyses(sampling, 2)}
    assert analyses["huygens_psf"]["ImageDelta"] == 3.0
    assert "fft_mtf" not in analyses


def test_a_design_whose_export_drifted_is_not_run(tmp_path):
    (tmp_path / "design.zmx").write_text("", encoding="utf-8")
    (tmp_path / "design.raycrafter").write_text("{}", encoding="utf-8")
    settings = json.dumps({"zmx": "design.zmx", **exported_settings()})
    (tmp_path / "zemax_analyses.json").write_text(settings, encoding="utf-8")
    with pytest.raises(SystemExit, match="no zmx_export.json.*Nothing was analysed"):
        zemax_settings.load_settings(tmp_path)


def test_the_wavelength_of_the_settings_is_used_everywhere():
    path = zemax_settings.find_design("SMOD4.5")
    sampling = zemax_settings.load_settings(path)["sampling"]
    analyses = zemax_settings.beam_analyses(sampling, 1) + zemax_settings.field_analyses(sampling)
    assert {values["Wavelength"] for _, _, values in analyses} == {2}
    assert zemax_settings.wavelength_number({}) == 1


def test_optional_analyses_are_done_only_if_asked_for():
    plain = dict(
        fft_pupil="S_64x64",
        wavefront_map="S_64x64",
        huygens_pupil="S_32x32",
        huygens_image="S_32x32",
        huygens_image_delta_um=1.0,
        mtf_max_per_mm=1.0,
        focus_range_mm=1.0,
    )
    asked = {**plain, "focus_at_each_beam": True, "relative_illumination": {"RayDensity": 5}}
    for make in (lambda s: zemax_settings.beam_analyses(s, 1), zemax_settings.field_analyses):
        names, more = ({each[0] for each in make(s)} for s in (plain, asked))
        assert names < more


def test_float_by_stop_size_is_a_system_of_its_own_only_where_asked_for():
    asked = {"as_exported": {"also_float_by_stop_size": True}}
    assert zemax_settings.planned_systems(asked) == [
        "as_exported",
        "as_exported_float_by_stop_size",
    ]
    assert zemax_settings.planned_systems({"as_exported": {}}) == ["as_exported"]


def test_pending_designs_are_those_with_settings_and_no_run(tmp_path):
    for name, has_settings, was_run in [
        ("b", True, False),
        ("a", True, False),
        ("done", True, True),
        ("draft", False, False),
    ]:
        folder = tmp_path / name
        (folder / zemax_settings.OUTPUT_FOLDER).mkdir(parents=True)
        if has_settings:
            (folder / zemax_settings.SETTINGS_FILE).write_text("{}", encoding="utf-8")
        if was_run:
            (folder / zemax_settings.OUTPUT_FOLDER / "run.json").write_text("{}", encoding="utf-8")
    assert zemax_settings.pending_designs([tmp_path]) == ["a", "b"]


def test_the_new_changed_systems_are_planned_where_asked_for():
    settings = {"as_exported": {"also_set_apodization": True, "also_quick_focus": True}}
    assert zemax_settings.planned_systems(settings) == [
        "as_exported",
        zemax_settings.SET_APODIZATION,
        zemax_settings.QUICK_FOCUS,
    ]


def test_the_diffraction_limit_is_a_second_mtf_where_asked_for():
    sampling = {
        "fft_pupil": "S_64x64",
        "wavefront_map": "S_64x64",
        "mtf_max_per_mm": 0.0,
        "huygens_pupil": "S_64x64",
        "huygens_image": "S_64x64",
        "huygens_image_delta_um": 0.0,
    }
    names = [each[0] for each in zemax_settings.beam_analyses(sampling, 1)]
    assert "fft_mtf_with_limit" not in names
    sampling["mtf_diffraction_limit"] = True
    added = zemax_settings.beam_analyses(sampling, 1)[-1]
    assert added[0] == "fft_mtf_with_limit" and added[2]["ShowDiffractionLimit"] is True


def test_every_curve_of_a_plot_is_written_a_point_per_row(tmp_path):
    axis = SimpleNamespace(Data=[0.0, 1.0])
    values = SimpleNamespace(Data=[2.0, float("nan"), 4.0, 5.0], Rows=2, Cols=2)
    series = SimpleNamespace(
        XData=axis, YData=values, SeriesLabels=["T", "S"], Description="field", XLabel="x"
    )
    results = SimpleNamespace(NumberOfDataSeries=1, GetDataSeries=lambda index: series)
    run = reference.Run(None, None, tmp_path, exported_settings())
    zemax_windows.write_curves(run, "plot", results)
    lines = (tmp_path / "plot_curves.csv").read_text().splitlines()
    assert lines[1:] == [
        "0,field,T,x,0.0,2.0",
        "0,field,T,x,1.0,4.0",
        "0,field,S,x,0.0,",
        "0,field,S,x,1.0,5.0",
    ]


def test_ray_aiming_is_a_system_of_its_own_for_each_setting_asked_for():
    settings = {"own_fields": {"also_ray_aiming": ["real", "paraxial"]}}
    assert zemax_settings.planned_systems(settings) == [
        "own_fields",
        "own_fields_ray_aiming_real",
        "own_fields_ray_aiming_paraxial",
    ]
    assert zemax_settings.planned_systems({"own_fields": {}}) == ["own_fields"]
    with pytest.raises(SystemExit, match="not one of"):
        zemax_settings.planned_systems({"own_fields": {"also_ray_aiming": ["fast"]}})


def test_real_image_heights_have_a_unit():
    assert zemax_settings.FIELD_UNITS["RealImageHeight"] == "mm"


class FakeCatalogues:
    """Zemax's material catalogues, as far as add_glass_catalogues uses them."""

    def __init__(self, in_use: list[str], available: list[str]) -> None:
        self.in_use, self.available = list(in_use), available

    def GetCatalogsInUse(self) -> list[str]:  # noqa: N802 - Zemax's name
        return list(self.in_use)

    def AddCatalog(self, name: str) -> None:  # noqa: N802 - Zemax's name
        if name in self.available:
            self.in_use.append(name)


def fake_run(added: list[str], catalogues: FakeCatalogues) -> SimpleNamespace:
    run = SimpleNamespace(
        settings={"glass_catalogues_added": added} if added else {},
        oss=SimpleNamespace(SystemData=SimpleNamespace(MaterialCatalogs=catalogues)),
        warnings=[],
    )
    run.warn = run.warnings.append
    return run


def test_glass_catalogues_are_added_once_and_said_so():
    # US08964096-2 names SCHOTT only, with Hikari and Hoya glasses.
    catalogues = FakeCatalogues(["SCHOTT", ""], ["HIKARI", "HOYA"])  # Zemax pads with blanks
    run = fake_run(["HIKARI", "HOYA"], catalogues)
    reference.add_glass_catalogues(run)
    reference.add_glass_catalogues(run)  # every system opens the file again
    assert catalogues.in_use == ["SCHOTT", "", "HIKARI", "HOYA"]
    assert (
        len(run.warnings) == 1 and "HIKARI, HOYA added to the file's SCHOTT, so" in run.warnings[0]
    )


def test_a_catalogue_zemax_cannot_add_stops_the_design():
    run = fake_run(["NOSUCH"], FakeCatalogues(["SCHOTT"], []))
    with pytest.raises(SystemExit, match="NOSUCH"):
        reference.add_glass_catalogues(run)


def test_nothing_is_added_unless_asked():
    catalogues = FakeCatalogues(["SCHOTT"], ["HIKARI"])
    run = fake_run([], catalogues)
    reference.add_glass_catalogues(run)
    assert catalogues.in_use == ["SCHOTT"] and run.warnings == []


def test_a_catalogue_the_file_names_already_is_not_said_to_be_added():
    run = fake_run(["SCHOTT", "HOYA"], FakeCatalogues(["SCHOTT"], ["HOYA"]))
    reference.add_glass_catalogues(run)
    assert run.warnings == [
        "Glass catalogues HOYA added to the file's SCHOTT, so that Zemax "
        "finds every glass the file names"
    ]


def write_design(folder, settings, run_settings=None):
    """A design folder with settings, and a run made with ``run_settings`` if they are given."""
    (folder / zemax_settings.OUTPUT_FOLDER).mkdir(parents=True)
    (folder / zemax_settings.SETTINGS_FILE).write_text(json.dumps(settings), encoding="utf-8")
    if run_settings is not None:
        run = {"settings": run_settings}
        (folder / zemax_settings.OUTPUT_FOLDER / "run.json").write_text(json.dumps(run))


def test_a_design_is_pending_again_when_its_settings_ask_for_more_than_its_run_had(tmp_path):
    old = {"zmx": "a.zmx", "sampling": {"ray_rings": 12, "skip": ["wavefront_map", "seidel"]}}
    new = {"zmx": "a.zmx", "sampling": {"ray_rings": 96, "skip": ["seidel"], "fft_psf": True}}
    write_design(tmp_path / "changed", new, old)
    write_design(tmp_path / "current", new, new)
    write_design(tmp_path / "unrecorded", new, None)  # no run.json at all
    (tmp_path / "unrecorded" / zemax_settings.OUTPUT_FOLDER / "run.json").write_text("{}")
    assert zemax_settings.pending_designs([tmp_path]) == ["changed"]
    reason = zemax_settings.pending_reason(tmp_path / "changed")
    assert "sampling.ray_rings: 12 -> 96" in reason
    assert "sampling.fft_psf: None -> True" in reason
    assert "removed ['wavefront_map']" in reason
    assert zemax_settings.pending_reason(tmp_path / "current") is None


def test_a_design_is_not_pending_for_an_analysis_added_to_skip(tmp_path):
    # Skipping an analysis asks Zemax for nothing the run does not hold (the cylinders' Wavefront
    # Map and FFT MTF, #400); anything else changed with it still makes the run pending.
    old = {"zmx": "a.zmx", "sampling": {"ray_rings": 10}}
    skipped = {"zmx": "a.zmx", "sampling": {"ray_rings": 10, "skip": ["wavefront_map", "fft_mtf"]}}
    write_design(tmp_path / "skipped", skipped, old)
    assert zemax_settings.pending_reason(tmp_path / "skipped") is None
    finer = {"zmx": "a.zmx", "sampling": {"ray_rings": 12, "skip": ["fft_mtf"]}}
    write_design(tmp_path / "finer", finer, old)
    reason = zemax_settings.pending_reason(tmp_path / "finer")
    assert reason is not None and "sampling.ray_rings: 10 -> 12" in reason
    assert "skip" not in reason


def test_a_design_with_no_run_says_so(tmp_path):
    write_design(tmp_path / "new", {"zmx": "a.zmx"})
    assert zemax_settings.pending_reason(tmp_path / "new") == "no run yet"


def test_the_fft_psf_is_asked_for_only_where_the_settings_say_so():
    sampling = {
        "fft_pupil": "S_256x256",
        "wavefront_map": "S_64x64",
        "mtf_max_per_mm": 0.0,
        "huygens_pupil": "S_64x64",
        "huygens_image": "S_64x64",
        "huygens_image_delta_um": 0.0,
    }
    assert "fft_psf" not in [each[0] for each in zemax_settings.beam_analyses(sampling, 1)]
    sampling["fft_psf"] = True
    named = {
        name: (kind, values) for name, kind, values in zemax_settings.beam_analyses(sampling, 2)
    }
    kind, values = named["fft_psf"]
    assert kind == "FftPsf"
    assert values == {
        "Field": 2,
        "Wavelength": 1,
        "SampleSize": "PsfS_256x256",
        "OutputSize": "PsfS_256x256",
    }
    sampling["fft_psf"] = {"pupil": "S_512x512", "image": "S_1024x1024"}
    values = {name: v for name, _, v in zemax_settings.beam_analyses(sampling, 1)}["fft_psf"]
    assert (values["SampleSize"], values["OutputSize"]) == ("PsfS_512x512", "PsfS_1024x1024")


def test_the_huygens_mtf_is_asked_for_only_where_the_settings_say_so():
    # evaluation #86: Zemax's FFT MTF assumes the pupil index is linear in the direction cosine;
    # the Huygens MTF does not, and is asked for where the design's own rays say that is untrue.
    sampling = {
        "fft_pupil": "S_256x256",
        "wavefront_map": "S_64x64",
        "mtf_max_per_mm": 100.0,
        "huygens_pupil": "S_128x128",
        "huygens_image": "S_64x64",
        "huygens_image_delta_um": 4.0,
    }
    assert "huygens_mtf" not in [each[0] for each in zemax_settings.beam_analyses(sampling, 1)]
    sampling["huygens_mtf"] = True
    named = {
        name: (kind, values) for name, kind, values in zemax_settings.beam_analyses(sampling, 2)
    }
    kind, values = named["huygens_mtf"]
    assert kind == "HuygensMtf"
    assert values == {
        "Field": 2,
        "Wavelength": 1,
        "PupilSampleSize": "S_128x128",
        "ImageSampleSize": "S_64x64",
        "ImageDelta": 5.0,  # Nyquist at 100 cycles/mm is a 5 um pixel
        "MaximumFrequency": 100.0,
    }
    sampling["huygens_mtf_image_delta_um"] = [2.0, 3.0]
    values = {name: v for name, _, v in zemax_settings.beam_analyses(sampling, 2)}["huygens_mtf"]
    assert values["ImageDelta"] == 3.0


def test_the_fft_psf_peak_is_read_from_its_grid(tmp_path):
    from evaluation_tools.from_zemax import zemax_reference

    grid = tmp_path / "fft_psf_grid.csv"
    grid.write_text(
        "# description: Values are not normalized.\n0.1,0.9\n0.25,0.5\n", encoding="utf-8"
    )
    assert zemax_reference.fft_psf_peak(grid) == pytest.approx(0.9)


def test_the_fft_psf_strehl_is_read_from_its_text(tmp_path):
    from evaluation_tools.from_zemax import zemax_reference

    text = tmp_path / "fft_psf.txt"
    text.write_text("FFT PSF\nPeak Intensity: 1\nStrehl ratio:       0.091\n", encoding="utf-8")
    assert zemax_reference.fft_psf_strehl(text) == pytest.approx(0.091)
    text.write_text("FFT PSF\nno ratio given\n", encoding="utf-8")
    assert zemax_reference.fft_psf_strehl(text) is None


def test_a_sagittal_fan_is_a_line_in_x_with_the_chief_ray_first():
    from evaluation_tools.from_zemax import zemax_rays

    px, py = zemax_rays.sagittal_fan(5)
    assert px == [0.0, -1.0, -0.5, 0.0, 0.5, 1.0]
    assert py == [0.0] * 6
    for bad in (4, 1):
        with pytest.raises(ValueError, match="odd number"):
            zemax_rays.sagittal_fan(bad)


def test_paraxial_opd_mode_zero_is_a_system_of_its_own_where_asked_for():
    settings = {"as_exported": {"also_paraxial_opd_mode_0": True}}
    assert zemax_settings.planned_systems(settings) == [
        "as_exported",
        zemax_settings.PARAXIAL_OPD_MODE_0,
    ]


class FakeCell:
    """An integer cell of the Lens Data Editor (the paraxial OPD mode) that keeps what it is
    given (or refuses it). Like Zemax, it refuses a double: "Expected Double, got 'Integer'"."""

    def __init__(self, value, accepts=True):
        self.value, self.accepts = value, accepts

    @property
    def IntegerValue(self):  # noqa: N802  (Zemax's name)
        return self.value

    @IntegerValue.setter
    def IntegerValue(self, value):  # noqa: N802
        if not isinstance(value, int):
            raise TypeError("Expected Integer")
        if self.accepts:
            self.value = value

    @property
    def DoubleValue(self):  # noqa: N802
        raise TypeError("Expected Double, got 'Integer'")

    @DoubleValue.setter
    def DoubleValue(self, value):  # noqa: N802
        raise TypeError("Expected Double, got 'Integer'")


def fake_editor_run(surfaces):
    """A run whose Lens Data Editor has these surfaces: (type name, Par2 cell) pairs."""
    rows = [
        SimpleNamespace(TypeName=kind, GetSurfaceCell=lambda column, cell=cell: cell)
        for kind, cell in surfaces
    ]
    editor = SimpleNamespace(NumberOfSurfaces=len(rows), GetSurfaceAt=lambda number: rows[number])
    columns = SimpleNamespace(Par2="Par2")
    zosapi = SimpleNamespace(Editors=SimpleNamespace(LDE=SimpleNamespace(SurfaceColumn=columns)))
    return SimpleNamespace(oss=SimpleNamespace(LDE=editor), zos=SimpleNamespace(ZOSAPI=zosapi))


def test_every_paraxial_surface_is_set_to_the_opd_mode():
    cells = [FakeCell(1), FakeCell(1)]
    run = fake_editor_run(
        [("Standard", FakeCell(5)), ("Paraxial", cells[0]), ("Paraxial", cells[1])]
    )
    assert reference.set_paraxial_opd_mode(run, 0) == [1, 2]
    assert [cell.value for cell in cells] == [0, 0]


def test_a_paraxial_surface_that_keeps_its_mode_stops_the_step():
    run = fake_editor_run([("Paraxial", FakeCell(1, accepts=False))])
    with pytest.raises(RuntimeError, match="not 0"):
        reference.set_paraxial_opd_mode(run, 0)
    with pytest.raises(RuntimeError, match="no Paraxial surface"):
        reference.set_paraxial_opd_mode(fake_editor_run([("Standard", FakeCell(0))]), 0)


def test_an_earlier_run_is_set_aside_whole_and_nothing_is_deleted(tmp_path):
    output = tmp_path / zemax_settings.OUTPUT_FOLDER
    (output / "as_exported" / "field_+0_deg").mkdir(parents=True)
    (output / "run.json").write_text(json.dumps({"date": "2026-12-03"}), encoding="utf-8")
    (output / "as_exported" / "field_+0_deg" / "spot.txt").write_text("old spot")

    first = zemax_settings.set_old_run_aside(tmp_path)

    assert first == tmp_path / "superseded" / "2026-12-03_settings_changed"
    assert not output.exists()  # the new run is written to a folder that does not exist yet
    kept = first / zemax_settings.OUTPUT_FOLDER
    assert (kept / "as_exported" / "field_+0_deg" / "spot.txt").read_text() == "old spot"
    assert json.loads((kept / "run.json").read_text()) == {"date": "2026-12-03"}

    # A second run of the same date does not take the first one's place.
    output.mkdir()
    (output / "run.json").write_text(json.dumps({"date": "2026-12-03"}), encoding="utf-8")
    second = zemax_settings.set_old_run_aside(tmp_path)
    assert second.name == "2026-12-03_settings_changed_2"
    assert (first / zemax_settings.OUTPUT_FOLDER / "run.json").exists()
    assert (second / zemax_settings.OUTPUT_FOLDER / "run.json").exists()


def test_an_added_step_run_again_sets_its_earlier_output_aside(tmp_path):
    # evaluation #193: ``--only image_simulation`` with new settings wrote over the first run's
    # files, which the reference guard refuses; the old folder now moves to superseded/ first.
    output = tmp_path / zemax_settings.OUTPUT_FOLDER
    step = output / "image_simulation"
    step.mkdir(parents=True)
    (output / "run.json").write_text(json.dumps({"date": "2026-12-22"}), encoding="utf-8")
    (output / "spot.txt").write_text("the design's run")
    (step / "image_simulation_geometric.bmp").write_text("old image")

    first = zemax_settings.set_old_step_aside(tmp_path, "image_simulation")

    assert first == tmp_path / "superseded" / "2026-12-22_image_simulation_settings_changed"
    kept = first / zemax_settings.OUTPUT_FOLDER / "image_simulation"
    assert (kept / "image_simulation_geometric.bmp").read_text() == "old image"
    assert not step.exists() and (output / "spot.txt").exists()  # the rest is not touched

    # The step's own record gives its date (a step added later with --only), and a second
    # set-aside of the same date does not take the first one's place.
    step.mkdir()
    (step / "image_simulation_run.json").write_text(json.dumps({"date": "2026-12-25"}))
    assert zemax_settings.set_old_step_aside(tmp_path, "image_simulation").name == (
        "2026-12-25_image_simulation_settings_changed"
    )
    step.mkdir()
    (step / "image_simulation_run.json").write_text(json.dumps({"date": "2026-12-25"}))
    assert zemax_settings.set_old_step_aside(tmp_path, "image_simulation").name == (
        "2026-12-25_image_simulation_settings_changed_2"
    )
    assert zemax_settings.set_old_step_aside(tmp_path, "pop") is None


def test_an_added_step_record_is_stamped_with_its_date(tmp_path):
    record = tmp_path / "image_simulation_run.json"
    record.write_text(json.dumps({"failed": []}))
    reference.stamp_step_record(record)
    stamped = json.loads(record.read_text())
    assert set(stamped) == {"failed", "date", "time"}
    reference.stamp_step_record(tmp_path / "none.json")  # a step that wrote no record: nothing


def test_a_design_with_no_run_has_nothing_to_set_aside(tmp_path):
    assert zemax_settings.set_old_run_aside(tmp_path) is None
    assert not (tmp_path / "superseded").exists()


def test_superseded_runs_are_not_designs_and_are_not_pending(tmp_path):
    write_design(tmp_path / "a", {"zmx": "a.zmx"}, {"zmx": "a.zmx"})
    old = tmp_path / "a" / "superseded" / "2026-12-03_settings_changed"
    old.mkdir(parents=True)
    (old / zemax_settings.SETTINGS_FILE).write_text("{}", encoding="utf-8")
    assert zemax_settings.pending_designs([tmp_path]) == []


def test_the_huygens_mtf_can_have_its_own_sampling_and_its_window_is_known():
    # evaluation #86: an MTF is the transform of a PSF on a window; the PSF's is too small
    sampling = {
        "mtf_max_per_mm": 1000.0,
        "huygens_pupil": "S_128x128",
        "huygens_image": "S_128x128",
        "huygens_image_delta_um": 0.05,
        "huygens_mtf": True,
    }
    assert zemax_settings.huygens_mtf_grid(sampling, 1) == ("S_128x128", "S_128x128", 0.5)
    window_um, step = zemax_settings.huygens_mtf_window_um(sampling, 1)
    assert window_um == pytest.approx(64.0) and step == pytest.approx(1000 / 64)
    sampling |= {"huygens_mtf_pupil": "S_256x256", "huygens_mtf_image": "S_512x512"}
    assert zemax_settings.huygens_mtf_grid(sampling, 1) == ("S_256x256", "S_512x512", 0.5)
    assert zemax_settings.huygens_mtf_window_um(sampling, 1)[0] == pytest.approx(256.0)
    sampling["huygens_mtf_image_delta_um"] = [0.4, 0.2]  # one for each field
    assert zemax_settings.huygens_mtf_window_um(sampling, 2)[0] == pytest.approx(102.4)


def test_rays_at_a_paraxial_surface_pair_the_direction_before_with_the_point_and_path(monkeypatch):
    from evaluation_tools.from_zemax import zemax_rays

    def fake_trace(run, hx, hy, surface, wavelength=None, pupil=None, opd_mode=None):
        # one ray per pupil point; the surface number goes into the direction so the two differ
        rays = [
            {"px": 0.0, "py": 0.0},
            {"px": 0.5, "py": 0.0},
        ]
        return [
            {
                **ray,
                "X": 1.0 * surface,
                "Y": 2.0,
                "Z": 0.0,
                "L": 0.01 * surface,
                "M": 0.0,
                "N": 1.0,
                "opd": 0.5 if opd_mode else 0.0,
                "ErrorCode": 0,
                "vignetteCode": 0,
            }
            for ray in rays
        ]

    asked = []

    def operand(name, surface, wave, hx, hy, px, py):
        asked.append((name, surface, wave, hx, hy, px, py))
        return 10.0 * surface + px

    def attempt(step, function):
        try:
            return function()
        except RuntimeError:
            failed.append(step)
            return None

    failed = []
    monkeypatch.setattr(zemax_rays, "trace_pupil", fake_trace)
    run = SimpleNamespace(
        wavelength=1, operand=operand, attempt=attempt, settings={"sampling": {"ray_rings": 1}}
    )

    rows = zemax_rays.rays_at_surface(run, 0.0, 0.1, surface=3)

    assert [row["px"] for row in rows] == [0.0, 0.5]
    assert rows[0]["X"] == 3.0  # the point on the surface itself
    assert rows[0]["X_before"] == 2.0  # and on the surface before it, for the geometric gap
    assert rows[0]["L_before"] == pytest.approx(0.02)  # after surface 2: what arrives at 3
    assert rows[0]["L_after"] == pytest.approx(0.03)
    assert rows[1]["path_before_mm"] == pytest.approx(20.5)
    assert rows[1]["path_after_mm"] == pytest.approx(30.5)
    assert rows[0]["opd_at_surface"] == 0.5
    assert ("OPTH", 2, 1, 0.0, 0.1, 0.5, 0.0) in asked and (
        "OPTH",
        3,
        1,
        0.0,
        0.1,
        0.5,
        0.0,
    ) in asked
    assert set(rows[0]) == set(zemax_rays.PARAXIAL_SURFACE_COLUMNS)
    assert not failed


def test_rays_at_a_paraxial_surface_are_kept_if_zemax_refuses_an_opd_there(monkeypatch):
    # The ZOS-API may give an OPD only at the image; the points, directions and paths must survive
    from evaluation_tools.from_zemax import zemax_rays

    def fake_trace(run, hx, hy, surface, wavelength=None, pupil=None, opd_mode=None):
        if opd_mode:
            raise RuntimeError("OPD only at the image")
        return [
            {"px": 0.0, "py": 0.0, "X": 0.0, "Y": 0.0, "Z": 0.0, "L": 0.0, "M": 0.0, "N": 1.0}
            | {"opd": 0.0, "ErrorCode": 0, "vignetteCode": 0}
        ]

    failed = []

    def attempt(step, function):
        try:
            return function()
        except RuntimeError:
            failed.append(step)
            return None

    monkeypatch.setattr(zemax_rays, "trace_pupil", fake_trace)
    run = SimpleNamespace(
        wavelength=1,
        operand=lambda *args: 1.0,
        attempt=attempt,
        settings={"sampling": {"ray_rings": 1}},
    )
    rows = zemax_rays.rays_at_surface(run, 0.0, 0.0, surface=3)
    assert len(rows) == 1 and rows[0]["opd_at_surface"] is None
    assert rows[0]["path_after_mm"] == 1.0 and len(failed) == 1


def test_the_plan_lists_the_rays_at_paraxial_surfaces_where_asked(capsys):
    design = zemax_settings.find_design("ideal_lens_behind_aberrated_singlet")
    settings = zemax_settings.load_settings(design)
    settings["sampling"].pop("rays_at_paraxial_surface", None)
    zemax_settings.list_plan(design, settings)
    assert "rays at each Paraxial surface" not in capsys.readouterr().out
    settings["sampling"]["rays_at_paraxial_surface"] = True
    zemax_settings.list_plan(design, settings)
    assert "rays at each Paraxial surface" in capsys.readouterr().out


def test_a_field_the_file_repeats_is_skipped_and_recorded(tmp_path, monkeypatch):
    # Rob's decision (scan_and_tube_lens_20240508): a repeated field is a mistake in the file;
    # it stays there, but no analysis takes it into account.
    file_fields = [{"x": 0.0, "y": y} for y in (0.0, 1.0, 6.0, 0.0, 0.0)]
    settings = exported_settings(field_type="Angle", fields_y=[0, 1, 6]) | {
        "own_fields": {"fields_y": [0, 1, 6]}
    }
    system = system_as_read(field_type="Angle", fields=file_fields)
    for name in ("as_exported", "own_fields"):
        out = tmp_path / name
        out.mkdir()
        run, analyses = run_as_exported(out, monkeypatch, settings, system, name)
        assert run.failed == [] and run.warnings == []
        rows = (out / name / "fields.csv").read_text().splitlines()
        assert len(rows) == 1 + 3
        assert [row.split(",")[0] for row in rows[1:]] == ["1", "2", "3"]
        folders = {a.split("/")[1] for a in analyses if a.split("/")[1].endswith("_deg")}
        assert len(folders) == 3
        assert run.duplicate_fields_skipped == [
            {"field": 4, "x": 0.0, "y": 0.0, "same_as": 1},
            {"field": 5, "x": 0.0, "y": 0.0, "same_as": 1},
        ]
        assert len(system["fields"]) == 5  # the file's own list is untouched


def test_distinct_field_numbers_keep_file_numbers():
    from evaluation_tools.from_zemax.duplicate_fields import distinct_field_numbers

    assert distinct_field_numbers([(0, 0), (0, 1), (0, 0), (1, 0), (0, 1)]) == [1, 2, 4]


def test_the_wavelengths_in_use_are_checked_where_the_design_says_which(tmp_path, monkeypatch):
    # A file keeps wavelengths it does not use (Cousa's 1.09 to 1.12 um): the design says which
    # Zemax should count, and a warning says so if it counts others.
    wanted = {"field_type": "Angle", "fields_y": [0, 3], "wavelengths_um": [0.91, 0.92, 0.93]}
    settings = exported_settings() | {"own_fields": wanted}
    waves = [{"wavelength": um, "primary": um == 0.92} for um in (0.91, 0.92, 0.93)]
    system = system_as_read(
        fields=[{"x": 0.0, "y": 0.0}, {"x": 0.0, "y": 3.0}], wavelengths_um=waves
    )
    run, _ = run_as_exported(tmp_path / "a", monkeypatch, settings, system, name="own_fields")
    assert run.warnings == []

    more = waves + [{"wavelength": 1.09, "primary": False}]
    run, _ = run_as_exported(
        tmp_path / "b", monkeypatch, settings, system | {"wavelengths_um": more}, name="own_fields"
    )
    assert (
        len(run.warnings) == 1 and "the wavelengths are [0.91, 0.92, 0.93, 1.09]" in run.warnings[0]
    )


class FakeFields:
    """Zemax's field editor, as far as set_own_fields uses it."""

    def __init__(self, ys: list[float], field_type: str = "Angle", vignetted: bool = False) -> None:
        self.fields = [
            SimpleNamespace(X=0.0, Y=y, VDX=0.1 if vignetted else 0.0, VDY=0.0, VCX=0.0, VCY=0.0)
            for y in ys
        ]
        self.field_type = field_type

    @property
    def NumberOfFields(self) -> int:  # noqa: N802 - Zemax's name
        return len(self.fields)

    def GetField(self, number: int) -> SimpleNamespace:  # noqa: N802 - Zemax's name
        return self.fields[number - 1]

    def GetFieldType(self) -> str:  # noqa: N802 - Zemax's name
        return self.field_type

    def AddField(self, x: float, y: float, weight: float) -> SimpleNamespace:  # noqa: N802
        field = SimpleNamespace(X=x, Y=y, Weight=weight, VDX=0.0, VDY=0.0, VCX=0.0, VCY=0.0)
        self.fields.append(field)
        return field


def fields_run(own_fields: dict, fields: FakeFields) -> SimpleNamespace:
    oss = SimpleNamespace(SystemData=SimpleNamespace(Fields=fields), update_status=lambda: "")
    return SimpleNamespace(settings={"own_fields": own_fields}, oss=oss)


COUSA_FILE_FIELDS = [0.0, 1.732050807569, 2.449489742783, 3.0, -3.0]


def test_own_fields_are_only_checked_unless_set_fields_asks():
    # Cousa_wide_field's first run: fields_y alone left the file's 3 deg fields in place.
    fields = FakeFields(COUSA_FILE_FIELDS)
    run = fields_run({"field_type": "Angle", "fields_y": [0, 3, 4, 5, -5]}, fields)
    reference.set_own_fields(run)
    assert [f.Y for f in fields.fields] == COUSA_FILE_FIELDS


def test_set_fields_gives_the_file_the_fields_asked_for():
    fields = FakeFields(COUSA_FILE_FIELDS)
    own = {"field_type": "Angle", "set_fields": True, "fields_y": [0, 3, 4, 5, -5]}
    reference.set_own_fields(fields_run(own, fields))
    assert [(f.X, f.Y) for f in fields.fields] == [(0.0, y) for y in (0, 3, 4, 5, -5)]


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        (FakeFields(COUSA_FILE_FIELDS[:4]), "4 fields"),
        (FakeFields(COUSA_FILE_FIELDS, field_type="ObjectHeight"), "field type"),
        (FakeFields(COUSA_FILE_FIELDS, vignetted=True), "vignetting"),
    ],
)
def test_set_fields_refuses_a_file_it_cannot_change_in_place(fields, message):
    own = {"field_type": "Angle", "set_fields": True, "fields_y": [0, 3, 4, 5, -5]}
    with pytest.raises(RuntimeError, match=message):
        reference.set_own_fields(fields_run(own, fields))


THORLABS_OAP_SETTINGS = {
    "field_type": "Angle",
    "set_fields": True,
    "add_missing_fields": True,
    "fields_y": [0, 1],
}


def test_add_missing_fields_adds_the_fields_a_file_lacks():
    # Thorlabs' OAP files have one field, at 0 deg; Zemax must also trace 1 deg (evaluation #196).
    fields = FakeFields([0.0])
    reference.set_own_fields(fields_run(THORLABS_OAP_SETTINGS, fields))
    assert [(f.X, f.Y) for f in fields.fields] == [(0.0, 0.0), (0.0, 1.0)]
    assert fields.fields[1].Weight == 1.0


def test_without_add_missing_fields_a_file_with_fewer_fields_is_refused():
    own = {
        key: value for key, value in THORLABS_OAP_SETTINGS.items() if key != "add_missing_fields"
    }
    with pytest.raises(RuntimeError, match="the file has 1 fields and fields_y 2"):
        reference.set_own_fields(fields_run(own, FakeFields([0.0])))


def test_add_missing_fields_never_drops_a_field_of_the_file():
    with pytest.raises(RuntimeError, match="the file has 3 fields and fields_y 2"):
        reference.set_own_fields(fields_run(THORLABS_OAP_SETTINGS, FakeFields([0.0, 1.0, 2.0])))


# The OAPs' realistic fields, about 0.1 and 0.2 waves RMS (evaluation #225, WP3c): the 1 deg
# field of their first run is retired (progress/retired.json)
OAP_FIELDS = {"MPD129-G01": "0, 0.006, 0.012", "MPD269-G01": "0, 0.0045, 0.009"}


@pytest.mark.parametrize("part", ["MPD129-G01", "MPD269-G01"])
def test_the_plan_says_which_fields_zemax_is_given(part, capsys):
    design = zemax_settings.find_design(f"thorlabs_oap_{part}")
    settings = zemax_settings.load_settings(design)
    fields = [float(value) for value in OAP_FIELDS[part].split(", ")]
    assert (
        settings["own_fields"] | THORLABS_OAP_SETTINGS | {"fields_y": fields}
        == settings["own_fields"]
    )
    zemax_settings.list_plan(design, settings)
    out = capsys.readouterr().out
    assert f"fields set through Zemax to {OAP_FIELDS[part]} deg" in out
    assert "those the file lacks are added" in out


def test_the_plan_of_a_design_with_its_own_fields_says_nothing_of_setting_them(capsys):
    design = zemax_settings.find_design("ideal_lens_behind_aberrated_singlet")
    zemax_settings.list_plan(design, zemax_settings.load_settings(design))
    assert "fields set through Zemax" not in capsys.readouterr().out


def test_a_design_note_follows_a_tool_message_without_a_doubled_full_stop():
    from evaluation_tools.pages.zemax_run_cases import joined

    assert joined("Refused.", "See #376") == "Refused. See #376"
    assert joined("Refused", "See #376") == "Refused. See #376"
    assert joined("", "See #376") == "See #376"
    assert joined("Refused.", None) == "Refused."
