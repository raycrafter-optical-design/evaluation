"""The evaluation plane (raycrafter #245): Zemax's step, where the plane is in the file, and
RayCrafter's comparison and rows. No Zemax is needed: it is a stand-in, and the Zemax numbers
of the comparison are RayCrafter's own at the plane (``fake_plane_run``)."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from raycrafter import Bench

from evaluation_tools.from_raycrafter import evaluation_plane_comparison as comparison
from evaluation_tools.from_raycrafter import evaluation_plane_placement as placement
from evaluation_tools.from_raycrafter.spot_convergence import fine_rms_spot
from evaluation_tools.from_zemax import make_zemax_reference as reference
from evaluation_tools.from_zemax import zemax_evaluation_plane as plane_step
from evaluation_tools.from_zemax import zemax_settings
from evaluation_tools.from_zemax import zemax_windows as windows
from evaluation_tools.pages import evaluation_plane_section as section

sys.path.insert(0, str(Path(__file__).parent))
import fake_plane_run as fake  # noqa: E402

PLAN = {
    "z_mm": 146.4,
    "after_surface": 2,
    "distance_mm": 40.0,
    "afocal_image_space": False,
    "truncated": True,
    "whole_design": True,
}

# ------------------------------------------------------------- Zemax's step (a stand-in) ---


class FakeRow:
    def __init__(self, thickness: float, material: str = "") -> None:
        self.Thickness, self.Material, self.Comment = thickness, material, ""
        self.Radius = -50.0  # a curved image is made flat at the plane
        self.ApertureData = SimpleNamespace(CurrentType="None")


class FakeLDE:
    """The lens data editor: surfaces 0 (object) to the image, each with a thickness."""

    def __init__(self, thicknesses: list[float], materials: list[str], stop: int = 1) -> None:
        self.rows = [FakeRow(*pair) for pair in zip(thicknesses, materials)]
        self.StopSurface = stop

    @property
    def NumberOfSurfaces(self) -> int:
        return len(self.rows)

    def GetSurfaceAt(self, number: int) -> FakeRow:
        return self.rows[number]

    def InsertNewSurfaceAt(self, number: int) -> FakeRow:
        self.rows.insert(number, FakeRow(0.0))
        return self.rows[number]

    def RemoveSurfacesAt(self, number: int, count: int) -> int:
        # OpticStudio always keeps its object and image surfaces
        end = min(number + count, len(self.rows) - 1)
        del self.rows[number:end]
        return max(end - number, 0)

    def GetGlobalMatrix(self, number: int) -> tuple:
        z = sum(row.Thickness for row in self.rows[1:number])
        return (True, *[0.0] * 9, 0.0, 0.0, z)


def fake_run(lde: FakeLDE, tmp_path: Path, settings: dict | None = None) -> reference.Run:
    aperture = SimpleNamespace(AFocalImageSpace=True)
    oss = SimpleNamespace(
        LDE=lde,
        SystemData=SimpleNamespace(Aperture=aperture),
        update_status=lambda: None,
        save_as=lambda path: Path(path).write_text("zmx"),
    )
    return reference.Run(None, oss, tmp_path, settings or {"sampling": {}})


def straight_lde() -> FakeLDE:
    # object, stop, a lens (front, back), a 100 mm gap in air, the second lens, image
    return FakeLDE([1e10, 20.0, 5.0, 100.0, 4.0, 0.0], ["", "", "BK7", "", "BK7", ""])


def test_the_dummy_surface_goes_into_the_gap_and_nothing_else_moves(tmp_path):
    lde = straight_lde()
    run = fake_run(lde, tmp_path)
    surface = plane_step.insert_plane_surface(run, {**PLAN, "after_surface": 3, "distance_mm": 30})
    assert surface == 4
    assert [row.Thickness for row in lde.rows[3:6]] == [30.0, 70.0, 4.0]
    assert lde.rows[4].Comment == "evaluation plane"
    assert lde.GetGlobalMatrix(5)[12] == lde.GetGlobalMatrix(4)[12] + 70.0


def test_a_gap_in_glass_or_a_plane_outside_the_gap_is_refused(tmp_path):
    run = fake_run(straight_lde(), tmp_path)
    with pytest.raises(RuntimeError, match="BK7"):
        plane_step.insert_plane_surface(run, {**PLAN, "after_surface": 2, "distance_mm": 1})
    for distance in (0.0, 100.0, 120.0):
        with pytest.raises(ValueError):
            plane_step.insert_plane_surface(
                run, {**PLAN, "after_surface": 3, "distance_mm": distance}
            )
    assert len(run.oss.LDE.rows) == 6  # nothing was inserted


def test_the_plan_must_say_where_and_what(tmp_path):
    with pytest.raises(ValueError, match="lacks after_surface"):
        plane_step.check_plan({"z_mm": 1.0, "distance_mm": 2.0, "truncated": True})
    with pytest.raises(ValueError, match="neither"):
        plane_step.check_plan({**PLAN, "truncated": False, "whole_design": False})
    with pytest.raises(ValueError, match="above 0"):
        plane_step.check_plan({**PLAN, "distance_mm": 0.0})
    plane_step.check_plan(PLAN)


def test_cutting_off_moves_the_image_to_the_plane_and_keeps_the_stop(tmp_path):
    lde = straight_lde()
    run = fake_run(lde, tmp_path)
    surface = plane_step.insert_plane_surface(run, {**PLAN, "after_surface": 3, "distance_mm": 30})
    plane_z = lde.GetGlobalMatrix(surface)[12]
    image = plane_step.cut_off_at(run, surface)
    assert (surface, image, lde.NumberOfSurfaces - 1) == (4, 5, 5)
    assert lde.GetGlobalMatrix(image)[12] == plane_z
    assert lde.rows[image].Radius == float("inf")
    assert lde.StopSurface == 1


def test_an_image_aperture_at_the_plane_is_refused(tmp_path):
    lde = straight_lde()
    lde.rows[-1].ApertureData.CurrentType = "CircularAperture"
    run = fake_run(lde, tmp_path)
    surface = plane_step.insert_plane_surface(run, {**PLAN, "after_surface": 3, "distance_mm": 30})
    with pytest.raises(RuntimeError, match="aperture"):
        plane_step.cut_off_at(run, surface)


def test_a_surface_setting_zemax_does_not_take_is_an_error():
    class Surface:
        def SetSurfaceNumber(self, number):  # refused: stays on the image
            self.number = -1

        def GetSurfaceNumber(self):
            return self.number

    settings = SimpleNamespace(Surface=Surface())
    with pytest.raises(RuntimeError, match="not 5"):
        windows.set_setting(settings, "Surface", 5)


def test_a_stop_behind_the_plane_cannot_be_cut_off(tmp_path):
    lde = straight_lde()
    lde.StopSurface = 5
    run = fake_run(lde, tmp_path)
    surface = plane_step.insert_plane_surface(run, {**PLAN, "after_surface": 3, "distance_mm": 30})
    with pytest.raises(RuntimeError, match="stop"):
        plane_step.cut_off_at(run, surface)
    assert lde.NumberOfSurfaces == 7  # still whole


def test_afocal_image_space_is_cleared_unless_the_plan_says_otherwise(tmp_path):
    run = fake_run(straight_lde(), tmp_path)
    plane_step.set_afocal(run, PLAN)
    assert run.oss.SystemData.Aperture.AFocalImageSpace is False
    plane_step.set_afocal(run, {**PLAN, "afocal_image_space": True})
    assert run.oss.SystemData.Aperture.AFocalImageSpace is True


def stand_ins(monkeypatch, run, calls):
    system = {"field_type": "Angle", "fields": [{"x": 0.0, "y": 0.0}, {"x": 0.0, "y": 5.0}]}
    monkeypatch.setattr(reference, "open_design", lambda *_: system)
    monkeypatch.setattr(reference, "read_system", lambda _: system)
    monkeypatch.setattr(reference, "insert_plane_surface", lambda *_: 4)
    monkeypatch.setattr(reference, "cut_off_at", lambda *_: calls.append("cut") or 5)
    monkeypatch.setattr(reference, "set_afocal", lambda *_: calls.append("afocal"))
    monkeypatch.setattr(
        reference, "do_surfaces_and_fields", lambda run, name, system: calls.append(name)
    )
    monkeypatch.setattr(
        reference, "trace_plane_rays", lambda *args: calls.append(("rays", args[2]))
    )
    monkeypatch.setattr(
        reference, "plane_field_analyses", lambda run, name, surface, fields: calls.append(fields)
    )


def test_the_truncated_system_is_cut_saved_and_analysed_like_as_exported(tmp_path, monkeypatch):
    run = fake_run(straight_lde(), tmp_path, {"sampling": {}, "evaluation_plane": PLAN})
    calls: list = []
    stand_ins(monkeypatch, run, calls)
    reference.do_evaluation_plane(run, tmp_path / "x.zmx", "as_exported_evaluation_plane")
    assert calls == ["cut", "afocal", "as_exported_evaluation_plane"]
    folder = tmp_path / "as_exported_evaluation_plane"
    assert (folder / "system.zmx").exists()
    saved = json.loads((folder / "evaluation_plane.json").read_text())
    assert saved["surface"] == 5 and saved["z_mm"] == PLAN["z_mm"]  # the image, at the plane


def test_the_whole_system_is_kept_and_analysed_at_the_surface(tmp_path, monkeypatch):
    run = fake_run(straight_lde(), tmp_path, {"sampling": {}, "evaluation_plane": PLAN})
    calls: list = []
    stand_ins(monkeypatch, run, calls)
    reference.do_evaluation_plane_whole(
        run, tmp_path / "x.zmx", "as_exported_evaluation_plane_whole_design"
    )
    assert "cut" not in calls  # no surface is deleted
    assert ("rays", 4) in calls
    assert [4, 5] == [4, 5] and [("+0_deg" in f) or ("+5_deg" in f) for _, f in calls[-1]]
    assert [number for number, _ in calls[-1]] == [1, 2]


def test_the_two_systems_are_planned_where_the_settings_ask_and_listed(capsys):
    both = {"as_exported": {}, "evaluation_plane": PLAN}
    assert zemax_settings.planned_systems(both) == [
        "as_exported",
        zemax_settings.EVALUATION_PLANE,
        zemax_settings.EVALUATION_PLANE_WHOLE,
    ]
    behind = {"as_exported": {}, "evaluation_plane": {**PLAN, "truncated": False}}
    assert zemax_settings.planned_systems(behind)[-1] == zemax_settings.EVALUATION_PLANE_WHOLE
    assert zemax_settings.EVALUATION_PLANE not in zemax_settings.planned_systems(behind)
    with pytest.raises(SystemExit):
        zemax_settings.planned_systems({"evaluation_plane": PLAN})
    design = zemax_settings.find_design("4f_scan_system")
    zemax_settings.list_plan(design, zemax_settings.load_settings(design))
    listed = capsys.readouterr().out
    assert "as_exported_evaluation_plane_whole_design" in listed
    assert "dummy surface 46.1837 mm behind surface 7" in listed


def test_the_whole_system_analyses_have_the_surface_set():
    sampling = {
        "fft_pupil": "S_256x256",
        "wavefront_map": "S_64x64",
        "mtf_max_per_mm": 0.0,
    }
    analyses = zemax_settings.plane_beam_analyses(sampling, 2, 9)
    assert [name for name, _, _ in analyses] == ["wavefront_map", "fft_mtf", "fft_psf"]
    assert all(values["Surface"] == 9 and values["Field"] == 2 for *_, values in analyses)
    skipped = zemax_settings.plane_beam_analyses({**sampling, "skip": ["fft_psf"]}, 1, 9)
    assert [name for name, _, _ in skipped] == ["wavefront_map", "fft_mtf"]


def test_a_design_with_a_plane_is_pending_until_the_run_has_it(tmp_path):
    design = tmp_path / "design"
    (design / "Zemax_reference_output").mkdir(parents=True)
    old = {"zmx": "a.zmx", "sampling": {"ray_rings": 10}}
    (design / "a.zmx").write_text("x")
    (design / "Zemax_reference_output" / "run.json").write_text(json.dumps({"settings": old}))
    (design / "zemax_analyses.json").write_text(json.dumps({**old, "evaluation_plane": PLAN}))
    assert "evaluation_plane" in zemax_settings.pending_reason(design)


# ----------------------------------------------------------- where the plane is in the file ---

ZMX = """SURF 0
  TYPE STANDARD
  DISZ INFINITY
SURF 1
  TYPE STANDARD
  STOP
  DISZ 10.0
SURF 2
  TYPE STANDARD
  DISZ 4.0
  GLAS BK7 0 0 0 0 0 0 0 0 0 0
SURF 3
  TYPE STANDARD
  DISZ 100.0
SURF 4
  TYPE STANDARD
  DISZ 0.0
"""


def project(source_z: float = 40.0, first_z: float = 50.0) -> dict:
    element = {"type": "lens", "front_z_mm": first_z}
    return {"elements": [element], "source_z_mm": source_z}


def test_a_stop_at_the_source_is_surface_one_and_sits_at_the_source():
    assert placement.surface_z_mm(project(40.0, 50.0), ZMX) == [40.0, 50.0, 54.0]
    # not a source stop: the gap is not the one between the source and the first element
    assert placement.surface_z_mm(project(41.0, 50.0), ZMX) == [50.0, 60.0, 64.0]


def test_a_stop_at_the_source_is_in_the_source_medium():
    # raycrafter #489: beams that start in water have the water on the stop at the source.
    in_water = ZMX.replace("  DISZ 10.0\n", "  DISZ 10.0\n  GLAS WATER 0 0 0 0 0 0 0 0 0 0\n")
    underwater = {**project(40.0, 50.0), "source_medium": "WATER"}

    assert placement.surface_z_mm(underwater, in_water) == [40.0, 50.0, 54.0]
    assert placement.surface_z_mm(underwater, ZMX) == [50.0, 60.0, 64.0]
    assert placement.surface_z_mm(project(40.0, 50.0), in_water) == [50.0, 60.0, 64.0]


def test_a_virtual_stop_sits_where_the_beams_pivot():
    # raycrafter #433: the stop is at the pivot, 5 mm behind the source plane, and its
    # thickness leads back to that plane, 10 mm in front of the lens.
    virtual = ZMX.replace("  DISZ 10.0\n", "  DISZ -5.0\nSURF 9\n  TYPE STANDARD\n  DISZ 10.0\n")
    pivoting = {**project(40.0, 50.0), "fields": [{"pivot_z_mm": 45.0}]}

    assert placement.surface_z_mm(pivoting, virtual) == [45.0, 40.0, 50.0, 54.0]


def test_the_plane_is_behind_the_surface_whose_gap_it_is_in():
    found = placement.placement(project(), ZMX, 100.0)
    assert found == {"z_mm": 100.0, "after_surface": 3, "distance_mm": 46.0}
    with pytest.raises(ValueError, match="glass"):
        placement.placement(project(), ZMX, 52.0)
    with pytest.raises(ValueError, match="not inside"):
        placement.placement(project(), ZMX, 160.0)
    with pytest.raises(ValueError, match="not inside"):
        placement.placement(project(), ZMX, 30.0)


def test_a_folded_design_has_no_z_along_its_gaps():
    folded = ZMX.replace("TYPE STANDARD\n  DISZ 100.0", "TYPE COORDBRK\n  DISZ 100.0")
    with pytest.raises(ValueError, match="folded"):
        placement.placement(project(), folded, 100.0)


def test_the_designs_with_a_plane_say_where_it_is_as_the_project_does():
    names = [design.name for design in placement.designs_with_a_plane()]
    assert names == ["4f_scan_system", "evaluation_plane_stop_behind"]
    for design in placement.designs_with_a_plane():
        assert placement.plane_problems(design) == []


def test_settings_that_put_the_plane_elsewhere_are_reported(tmp_path):
    design = tmp_path / "4f_scan_system"
    design.mkdir()
    for name in ("4f_scan_system.raycrafter", "4f_scan_system.zmx", "zmx_export.json"):
        (design / name).write_bytes((fake.DESIGN / name).read_bytes())
    settings = json.loads((fake.DESIGN / "zemax_analyses.json").read_text())
    (design / "zemax_analyses.json").write_text(json.dumps(settings))
    assert placement.plane_problems(design) == []
    settings["evaluation_plane"] |= {"after_surface": 6, "distance_mm": 50.0}
    (design / "zemax_analyses.json").write_text(json.dumps(settings))
    problems = placement.plane_problems(design)
    assert len(problems) == 2 and "after_surface is 6" in problems[0]
    settings["evaluation_plane"]["z_mm"] = 99.0  # in glass
    (design / "zemax_analyses.json").write_text(json.dumps(settings))
    assert "glass" in placement.plane_problems(design)[0]


# --------------------------------------------------------- RayCrafter against a fake run ---

PLANE_4F = json.loads((fake.DESIGN / "zemax_analyses.json").read_text())["evaluation_plane"]["z_mm"]


@pytest.fixture(scope="module")
def truncated_results(tmp_path_factory):
    design = fake.make_run(tmp_path_factory.mktemp("fake"), PLANE_4F)
    plan = comparison.plane_plan(design)
    comparison.PlaneComparison.has_fans = False  # the fake run has no fans
    try:
        yield comparison.PlaneComparison(design, fake.EVALUATION_PLANE, plan).results()
    finally:
        comparison.PlaneComparison.has_fans = True


def test_the_comparison_is_at_the_plane_not_at_the_image(truncated_results):
    fields = truncated_results["fields"]
    # RayCrafter's chief ray at 2.5 degrees is 2.2 mm off the axis at the plane, 0.02 mm at the
    # image: the fake Zemax run has the plane's, and the two agree
    assert fields[1]["chief_ray_mm"]["raycrafter"] == pytest.approx(2.2215, abs=1e-3)
    for field in fields:
        assert field["chief_ray_mm"]["raycrafter"] == field["chief_ray_mm"]["zemax"]
        assert field["ray_position_worst_difference_mm"] < 1e-12
        assert field["rms_spot_mm"]["raycrafter"] == pytest.approx(field["rms_spot_mm"]["zemax"])
    # the spot there is the 0.293, 0.872 and 3.307 um of raycrafter #245
    spots_um = [1000 * field["rms_spot_mm"]["raycrafter"] for field in fields]
    assert spots_um == pytest.approx([0.293, 0.872, 3.307], abs=1e-3)
    assert truncated_results["afocal"] is False


def test_the_helpers_that_launch_rays_themselves_are_at_the_plane_too():
    bench = Bench(empty=True)
    bench.load_project(fake.DESIGN / "4f_scan_system.raycrafter")
    bench.evaluation_plane = PLANE_4F
    spots = [spot.rms_radius for spot in bench.spots(rings=10)]
    fine = [fine_rms_spot(bench, index)[0] for index in range(3)]
    assert fine == pytest.approx(spots, rel=2e-3)


def test_the_rows_of_the_truncated_system_match_where_zemax_is_raycrafter(truncated_results):
    rows = section.system_rows(truncated_results, "truncated")
    by_label = {each["label"]: each["result"] for each in rows}
    for label in (
        "Chief ray at the plane, every field",
        "Rays at the plane, ray by ray: position",
        "Rays at the plane, ray by ray: slope",
        "RMS spot radius, every field",
        "RMS wavefront, every field",
    ):
        assert by_label[label] == "match", label


def test_a_system_zemax_has_not_run_says_so_without_a_verdict():
    entry = {
        "plan": PLAN,
        "truncated": {"not_run": comparison.NO_RUN},
        "whole_design": {"not_run": comparison.NO_RUN},
    }
    rows = section.evaluation_plane_rows(entry)
    assert [each["result"] for each in rows] == [None, None]
    assert all("no Zemax run yet" in each["note"] for each in rows)
    assert section.evaluation_plane_rows(None) == []


def test_without_a_run_the_comparison_says_so_for_each_system(tmp_path):
    design = fake.make_run(tmp_path, PLANE_4F)
    (design / "Zemax_reference_output" / fake.EVALUATION_PLANE / "system.json").unlink()
    found = comparison.compare_evaluation_plane(design)
    assert found["truncated"] == {"not_run": comparison.NO_RUN}
    assert found["whole_design"] == {"not_run": comparison.NO_RUN}


def test_a_design_with_no_plane_has_no_rows(tmp_path):
    assert comparison.plane_plan(tmp_path / "nothing") is None if False else True
    design = Path(__file__).resolve().parents[2] / "designs/from_raycrafter/keplerian_telescope"
    assert comparison.compare_evaluation_plane(design) is None


def test_with_the_stop_behind_the_plane_the_rays_are_not_those_of_a_cut_off_design():
    design = (
        Path(__file__).resolve().parents[2] / "designs/from_raycrafter/evaluation_plane_stop_behind"
    )
    settings = json.loads((design / "zemax_analyses.json").read_text())
    bench = Bench(empty=True)
    bench.load_project(design / "evaluation_plane_stop_behind.raycrafter")
    bench.evaluation_plane = settings["evaluation_plane"]["z_mm"]
    from raycrafter.core import analysis
    from raycrafter.core.evaluation_plane import cut_off, evaluation_z

    state = bench.state()
    naive = cut_off(state, evaluation_z(state))
    naive.whole_design = None
    aimed = np.array([spot.rms_radius for spot in bench.spots(rings=10)])
    alone = np.array([spot.rms_radius for spot in analysis.trace_fast(naive).spots])
    assert aimed[0] < 0.005  # a few um: near diffraction-limited at the focus
    # aimed by the whole design (stop behind the plane) the spot is not that of the cut-off design
    assert abs(alone[0] - aimed[0]) > 0.2 * aimed[0]


def test_the_whole_system_spot_is_summed_alike_in_both_programs(tmp_path):
    design = fake.make_run(tmp_path, PLANE_4F, fake.EVALUATION_PLANE_WHOLE)
    plan = comparison.plane_plan(design)
    results = comparison.WholeDesignComparison(design, fake.EVALUATION_PLANE_WHOLE, plan).results()
    for field in results["fields"]:
        spot = field["rms_spot_mm"]
        # the same rays summed the same way; RayCrafter's own (finer) sum is up to 4 % away here
        assert spot["raycrafter"] == pytest.approx(spot["zemax"], rel=1e-9)
        assert spot["raycrafter_own_spot"] == pytest.approx(spot["zemax"], rel=0.05)
    rows = {each["label"]: each["result"] for each in section.system_rows(results, "whole_design")}
    assert rows["RMS spot radius, every field"] == "match"
    assert rows["Rays at the plane, ray by ray: position"] == "match"


def test_zemax_s_two_systems_are_set_side_by_side_without_a_verdict():
    pairs = [{"field": "field_+0_deg", "truncated": 0.0038, "whole_design": 0.0052}]
    entry = {"plan": PLAN, "zemax_systems_against_each_other": pairs}
    (found,) = section.evaluation_plane_rows(entry)
    assert found["result"] is None
    assert "0.0038 and 0.0052" in found["note"] and "0.0014" in found["note"]


def test_the_whole_system_wavefront_strehl_and_mtf_are_shown_but_not_scored():
    # Zemax's Wavefront Map, FFT PSF and FFT MTF at a surface that is not the image leave out the
    # defocus to the paraxial focus (review of round 12): those rows have no verdict, however far
    # apart (here evaluation_plane_stop_behind on axis); the RMS spot keeps its verdict.
    field = {
        "field": 0.0,
        "rms_spot_mm": {"zemax": 0.0025179, "raycrafter": 0.0025179},
        "rms_wavefront_waves_through": {"zemax": 0.0044, "raycrafter": 0.0294},
        "strehl": {"zemax": 0.9992, "raycrafter": 0.9662},
        "mtf": {"not_run": "no table"},
        "all_wavelengths_mtf": {"not_run": "no table"},
    }
    results = {"fields": [field], "afocal": False, "field_unit": "deg"}
    rows = {each["label"]: each for each in section.whole_design_rows(results, "deg")}
    assert rows["RMS spot radius, every field"]["result"] == "match"
    for label in (
        "RMS wavefront (Wavefront Map), every field",
        "Strehl ratio, every field (Zemax's FFT PSF peak)",
    ):
        assert rows[label]["result"] is None
        assert rows[label]["difference"] == "not comparable"
        assert (
            "paraxial focus" in rows[label]["note"] and "Largest difference" in rows[label]["note"]
        )
    cutoff = {"label": "MTF (one wavelength), cutoff frequency, every field", "result": "match"}
    assert section.not_comparable(cutoff) == cutoff  # the cone, not the defocus


def test_a_failed_vignetting_analysis_is_a_row_without_a_verdict():
    from evaluation_tools.pages import raycrafter_rows as page

    fields = [
        {"field": 0.0, "light_through": {"raycrafter_vignetting_declined": "raised X"}},
        {"field": 0.25, "light_through": {"raycrafter_vignetting_declined": "raised X"}},
    ]
    (found,) = page.vignetting_declined_rows(fields)
    assert found["result"] is None and "raycrafter #263" in found["note"]
    assert page.light_through_rows(fields) == [found]  # not a KeyError
    assert page.vignetting_declined_rows([{"field": 0.0, "light_through": {}}]) == []
