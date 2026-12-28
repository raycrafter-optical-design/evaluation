"""The Footprint Diagram step of the Zemax run, its reading, and its comparison with
RayCrafter's (raycrafter #238), on fakes: no Zemax is needed."""

import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from evaluation_tools.from_zemax import make_zemax_reference as reference
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax import zemax_settings

# ------------------------------------------------------------------ footprint diagram ---


def footprint_settings(surfaces: list[int]) -> dict:
    return {
        "sampling": {"ray_rings": 1, "fft_pupil": "S_64x64"},
        "footprint": [
            {"surface": surface, "label": f"surface {surface}", "raycrafter": {"element": 0}}
            for surface in surfaces
        ],
    }


class FakeAnalysis:
    """A Zemax analysis window that writes the text of a footprint diagram."""

    def __init__(self, text: str) -> None:
        self.text, self.settings = text, FakeSettingsFile()

    def GetSettings(self):
        return self.settings

    def ApplyAndWaitForCompletion(self):
        pass

    def GetResults(self):
        text = self.text

        def get_text_file(path):
            from pathlib import Path

            Path(path).write_text(text, encoding="utf-8")
            return True

        return SimpleNamespace(
            NumberOfMessages=0,
            GetTextFile=get_text_file,
            NumberOfDataSeries=0,
            NumberOfDataGrids=0,
        )

    def Close(self):
        pass


class FakeSettingsFile:
    """The ZOS-API has no settings object for the Footprint Diagram (``IAS_``): its settings go
    through the settings file, ``SaveTo``, ``ModifySettings`` and ``LoadFrom``."""

    def __init__(self, refuse: str = "") -> None:
        self.codes, self.saved, self.loaded, self.refuse = {}, None, None, refuse

    def SaveTo(self, path):
        self.saved = path
        return True

    def ModifySettings(self, path, code, value):
        if code == self.refuse or path != self.saved:
            return False
        self.codes[code] = value
        return True

    def LoadFrom(self, path):
        self.loaded = path
        return True


def fake_footprint_run(
    tmp_path, text: str, analyses: tuple[str, ...] = ("FootprintSettings",), refuse: str = ""
):
    made = []

    class AnalysisIDM:
        pass

    for name in analyses:
        setattr(AnalysisIDM, name, name)

    def new_analysis(kind):
        analysis = FakeAnalysis(text)
        analysis.settings.refuse = refuse
        made.append((kind, analysis))
        return analysis

    zos = SimpleNamespace(ZOSAPI=SimpleNamespace(Analysis=SimpleNamespace(AnalysisIDM=AnalysisIDM)))
    oss = SimpleNamespace(Analyses=SimpleNamespace(New_Analysis_SettingsFirst=new_analysis))
    run = reference.Run(zos, oss, tmp_path, footprint_settings([18]))
    return run, made


# The layout of the text Zemax writes (see REAL_FOOTPRINT_TEXT), with the SMOD authors' numbers.
FOOTPRINT_TEXT = """Listing of Footprint Data

File : C:\\design.zmx
Title: fold
Date : 04/12/2026


Surface: 18
Ray X Minimum     =\t -1.034170E+01
Ray X Maximum     =\t  1.034170E+01
Ray Y Minimum     =\t -1.155860E+01
Ray Y Maximum     =\t  1.031300E+01
Maximum Radius    =\t  1.155860E+01
Ray X Center      =\t  0.000000E+00
Ray Y Center      =\t -6.228000E-01
Ray X Half Width  =\t  1.034170E+01
Ray Y Half Width  =\t  1.093580E+01
Wavelength        =\t      0.5876 µm
"""
# A Footprint Diagram text written by Zemax itself (UTF-16, as OpticStudio saves it).
REAL_FOOTPRINT_TEXT = (
    Path(__file__).parents[2]
    / "designs/from_raycrafter/clipped_negative_lens/thorlabs_file/Zemax_reference_output"
    / "r03_03_acn127_thorlabs_footprint.txt"
)


def fake_rim_trace(run, hx, hy, surface, wavelength=None, pupil=None, opd_mode=None):
    px, py = pupil
    return [
        {
            "px": x,
            "py": y,
            "X": 5.0 * x,
            "Y": 5.0 * y + hy,
            "Z": 0.0,
            "L": 0.0,
            "M": 0.0,
            "N": 1.0,
            "opd": 0.0,
            "ErrorCode": 0,
            "vignetteCode": 0,
        }
        for x, y in zip(px, py)
    ]


def test_footprint_of_a_surface_is_run_with_all_fields_and_its_rim_rays_written(
    tmp_path, monkeypatch
):
    from evaluation_tools.from_zemax import zemax_footprint

    monkeypatch.setattr(zemax_footprint, "trace_pupil", fake_rim_trace)
    run, made = fake_footprint_run(tmp_path, FOOTPRINT_TEXT)
    fields = [(0.0, 0.0, 0.0, 0.0), (0.0, 5.0, 0.0, 0.5)]

    zemax_footprint.trace_footprints(run, "as_exported", fields, "deg")

    assert not run.failed
    ((kind, analysis),) = made
    assert kind == "FootprintSettings"
    codes = analysis.settings.codes
    assert codes == {"FOO_SURFACE": "18", "FOO_FIELD": "0", "FOO_WAVELENGTH": "1"}
    assert analysis.settings.loaded == analysis.settings.saved
    text = (tmp_path / "as_exported" / "footprint_surface_18.txt").read_text()
    assert "Ray X Minimum" in text
    rim = (tmp_path / "as_exported" / "footprint_rim_rays_surface_18.csv").read_text().splitlines()
    assert rim[0].startswith("field,field_y_deg,px,py,X,Y")
    assert len(rim) == 1 + 2 * (zemax_footprint.FOOTPRINT_RIM_RAYS + 1)  # the ring closes
    assert rim[1].split(",")[:2] == ["1", "0.0"] and rim[-1].split(",")[:2] == ["2", "5.0"]


def test_the_rim_pupil_is_a_closed_ring_on_the_unit_circle_with_a_ray_on_each_axis():
    from evaluation_tools.from_zemax import zemax_footprint

    px, py = zemax_footprint.rim_pupil()
    assert len(px) == len(py) == zemax_footprint.FOOTPRINT_RIM_RAYS + 1
    assert (px[0], py[0]) == (1.0, 0.0) and px[-1] == pytest.approx(1.0)
    assert all(math.hypot(x, y) == pytest.approx(1.0) for x, y in zip(px, py))
    quarter = zemax_footprint.FOOTPRINT_RIM_RAYS // 4
    assert (px[quarter], py[quarter]) == (pytest.approx(0.0, abs=1e-12), pytest.approx(1.0))


def test_the_footprint_analysis_name_is_the_first_this_opticstudio_has(tmp_path):
    from evaluation_tools.from_zemax import zemax_footprint

    run, _ = fake_footprint_run(tmp_path, FOOTPRINT_TEXT, analyses=("FootprintSettings",))
    assert zemax_footprint.footprint_analysis_name(run) == "FootprintSettings"
    run, _ = fake_footprint_run(tmp_path, FOOTPRINT_TEXT, analyses=("StandardSpot",))
    with pytest.raises(AttributeError, match="Footprint"):
        zemax_footprint.footprint_analysis_name(run)


def test_an_opticstudio_without_the_analysis_still_gives_the_rim_rays(tmp_path, monkeypatch):
    from evaluation_tools.from_zemax import zemax_footprint

    monkeypatch.setattr(zemax_footprint, "trace_pupil", fake_rim_trace)
    run, made = fake_footprint_run(tmp_path, FOOTPRINT_TEXT, analyses=("StandardSpot",))
    zemax_footprint.trace_footprints(run, "as_exported", [(0.0, 0.0, 0.0, 0.0)], "deg")
    assert not made and len(run.failed) == 1 and "Footprint Diagram of surface 18" in run.failed[0]
    assert (tmp_path / "as_exported" / "footprint_rim_rays_surface_18.csv").exists()


def test_a_settings_code_zemax_refuses_fails_the_step_and_writes_no_text(
    tmp_path, monkeypatch, caplog
):
    import logging

    from evaluation_tools.from_zemax import zemax_footprint

    caplog.set_level(logging.DEBUG)

    monkeypatch.setattr(zemax_footprint, "trace_pupil", fake_rim_trace)
    run, _ = fake_footprint_run(tmp_path, FOOTPRINT_TEXT, refuse="FOO_SURFACE")
    zemax_footprint.trace_footprints(run, "as_exported", [(0.0, 0.0, 0.0, 0.0)], "deg")
    assert len(run.failed) == 1 and "Footprint Diagram of surface 18" in run.failed[0]
    assert "Zemax refused FOO_SURFACE = 18" in caplog.text
    assert not (tmp_path / "as_exported" / "footprint_surface_18.txt").exists()
    assert (tmp_path / "as_exported" / "footprint_rim_rays_surface_18.csv").exists()


def test_a_design_with_a_footprint_setting_is_pending_until_the_run_has_it(tmp_path):
    design = tmp_path / "design"
    (design / "Zemax_reference_output").mkdir(parents=True)
    old = {"zmx": "a.zmx", "sampling": {"ray_rings": 10}}
    (design / "a.zmx").write_text("x")
    (design / "Zemax_reference_output" / "run.json").write_text(json.dumps({"settings": old}))
    new = {**old, "footprint": [{"surface": 5, "label": "x", "raycrafter": {"element": 0}}]}
    (design / "zemax_analyses.json").write_text(json.dumps(new))
    assert "footprint" in zemax_settings.pending_reason(design)


def test_the_plan_lists_the_footprint_surfaces(capsys):
    design = zemax_settings.find_design("fold_SMOD45")
    settings = zemax_settings.load_settings(design)
    assert settings["footprint"]
    zemax_settings.list_plan(design, settings)
    assert "footprint diagram at surface 18" in capsys.readouterr().out


# --------------------------------------------------------- reading what Zemax wrote ---


def test_the_printed_footprint_numbers_are_read(tmp_path):
    path = tmp_path / "footprint.txt"
    path.write_text(FOOTPRINT_TEXT + "Aperture Diameter: 20.0000\n", encoding="utf-8")
    assert zemax.footprint_text_numbers(path) == {
        "x_min_mm": -10.3417,
        "x_max_mm": 10.3417,
        "y_min_mm": -11.5586,
        "y_max_mm": 10.313,
        "max_radius_mm": 11.5586,
        "surface": 18,
        "aperture_diameter_mm": 20.0,
    }


def test_a_footprint_text_written_by_zemax_is_read(tmp_path):
    """The reader against Zemax's own text (the run turns it from UTF-16 to UTF-8)."""
    path = tmp_path / "footprint.txt"
    path.write_text(REAL_FOOTPRINT_TEXT.read_text(encoding="utf-16"), encoding="utf-8")
    numbers = zemax.footprint_text_numbers(path)
    assert numbers["surface"] == 4
    assert numbers["x_min_mm"] == -6.521473e-03 and numbers["x_max_mm"] == 6.521473e-03
    assert numbers["y_min_mm"] == -6.521473e-03 and numbers["y_max_mm"] == 6.521473e-03
    assert numbers["max_radius_mm"] == 6.521473e-03


def test_a_footprint_text_of_another_layout_is_an_error_not_half_read(tmp_path):
    path = tmp_path / "footprint.txt"
    path.write_text("Ray X Min = -1 Ray X Max = 1\nMax Radius = 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Ray Y Min"):
        zemax.footprint_text_numbers(path)


def rim_file(tmp_path, rays: list[dict]) -> dict:
    """``footprint_rim_rays_surface_<n>.csv`` of the given rays, read back."""
    path = tmp_path / "rim.csv"
    columns = ["field", "px", "py", "X", "Y", "ErrorCode", "vignetteCode"]
    lines = [",".join(columns)] + [",".join(str(ray[name]) for name in columns) for ray in rays]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return zemax.footprint_rim_rays(path)


def ring(field: int, centre_y: float, radius: float, codes=None) -> list[dict]:
    count = 8
    return [
        {
            "field": field,
            "px": math.cos(2 * math.pi * k / count),
            "py": math.sin(2 * math.pi * k / count),
            "X": radius * math.cos(2 * math.pi * k / count),
            "Y": centre_y + radius * math.sin(2 * math.pi * k / count),
            "ErrorCode": 0,
            "vignetteCode": (codes or {}).get(k, 0),
        }
        for k in range(count)
    ]


def test_rim_extent_is_of_the_rays_that_get_through_the_surface_too(tmp_path):
    rays = ring(1, 0.0, 2.0, codes={0: 18, 2: 4})  # ray 0 cut by surface 18, ray 2 stopped at 4
    extent = zemax.footprint_rim_extent(rim_file(tmp_path, rays))
    assert extent["x_max_mm"] == pytest.approx(math.sqrt(2.0))  # ray 0 (x = 2) is cut here
    assert extent["y_max_mm"] == pytest.approx(math.sqrt(2.0))  # ray 2 (y = 2) is lost earlier
    assert extent["y_min_mm"] == pytest.approx(-2.0)


def test_a_ray_with_an_error_does_not_count_even_if_it_is_not_flagged_vignetted(tmp_path):
    rays = ring(1, 0.0, 2.0)
    rays[2]["ErrorCode"] = 1
    extent = zemax.footprint_rim_extent(rim_file(tmp_path, rays))
    assert extent["y_max_mm"] == pytest.approx(math.sqrt(2.0))


# ----------------------------------------------------------------- the comparison ---


class FakeFootprint:
    """One field's rays on the surface, as ``FieldFootprint`` holds them."""

    def __init__(self, field_index: int, rim_x: np.ndarray, rim_y: np.ndarray) -> None:
        area_x, area_y = np.array([0.0]), np.array([0.0])
        self.field_index = field_index
        self.x = np.concatenate([area_x, rim_x])
        self.y = np.concatenate([area_y, rim_y])
        self.on_rim = np.concatenate([[False], np.ones(rim_x.size, dtype=bool)])
        self.inside = np.hypot(self.x, self.y) <= 10.0  # the radius of ``fake_result``


def fake_result(footprints: list[FakeFootprint]) -> SimpleNamespace:
    x = np.concatenate([footprint.x for footprint in footprints])
    y = np.concatenate([footprint.y for footprint in footprints])
    return SimpleNamespace(
        footprints=footprints,
        label="Fake lens (front)",
        ray_x_range_mm=(float(x.min()), float(x.max())),
        ray_y_range_mm=(float(y.min()), float(y.max())),
        max_radius_mm=float(np.hypot(x, y).max()),
        aperture_diameter_mm=20.0,
        fraction_inside=1.0,
        radius_mm=10.0,
        unavailable_reason="",
    )


def the_pupil_ring(centre_y: float, radius: float, count: int = 120):
    px, py = zemax_rim_pupil(count)
    return radius * np.array(px), centre_y + radius * np.array(py)


def zemax_rim_pupil(count: int):
    from evaluation_tools.from_zemax.zemax_footprint import rim_pupil

    return rim_pupil(count)


def rim_rays_of(
    centre_y: float, radius: float, field: int = 1, error_mm: float = 0.0
) -> list[dict]:
    px, py = zemax_rim_pupil(120)
    return [
        {
            "field": field,
            "px": x,
            "py": y,
            "X": radius * x + error_mm,
            "Y": centre_y + radius * y,
            "ErrorCode": 0,
            "vignetteCode": 0,
        }
        for x, y in zip(px, py)
    ]


def comparison_folder(tmp_path, text: str | None, rim: list[dict] | None):
    design = tmp_path / "design"
    folder = design / "Zemax_reference_output" / "as_exported"
    folder.mkdir(parents=True)
    if text is not None:
        (folder / "footprint_surface_18.txt").write_text(text, encoding="utf-8")
    if rim is not None:
        columns = ["field", "px", "py", "X", "Y", "ErrorCode", "vignetteCode"]
        lines = [",".join(columns)] + [",".join(str(r[c]) for c in columns) for r in rim]
        (folder / "footprint_rim_rays_surface_18.csv").write_text("\n".join(lines) + "\n")
    return design


ENTRY = {"surface": 18, "label": "objective", "raycrafter": {"element": 6, "surface": 0}}


def bench_with(result) -> SimpleNamespace:
    return SimpleNamespace(footprint_diagram=lambda element, surface: result)


def test_before_zemax_is_run_the_surface_says_so_and_has_no_verdict(tmp_path):
    from evaluation_tools.from_raycrafter import footprint_comparison as comparison
    from evaluation_tools.pages.footprint_section import surface_rows

    x, y = the_pupil_ring(0.0, 5.0)
    bench = bench_with(fake_result([FakeFootprint(0, x, y)]))
    design = comparison_folder(tmp_path, None, None)
    entry = comparison.compare_surface(design, bench, ENTRY)
    assert entry["not_run"] == "no Zemax run yet"
    (row,) = surface_rows(entry)
    assert row["result"] is None and "no Zemax run yet" in row["note"]


def test_rim_rays_that_agree_give_matches_on_limits_radius_and_every_ray(tmp_path):
    from evaluation_tools.from_raycrafter import footprint_comparison as comparison
    from evaluation_tools.pages.footprint_section import surface_rows

    x, y = the_pupil_ring(1.0, 5.0)
    bench = bench_with(fake_result([FakeFootprint(0, x, y)]))
    design = comparison_folder(tmp_path, None, rim_rays_of(1.0, 5.0))
    entry = comparison.compare_surface(design, bench, ENTRY)
    assert "no Footprint Diagram text" in entry["zemax_source"]
    assert max(abs(v) for v in entry["differences_mm"].values()) < 1e-9
    assert entry["rim_rays"]["rays_paired"] == 121
    rows = surface_rows(entry)
    assert [row["result"] for row in rows] == ["match", "match", "match"]
    assert [row["label"].split(": ")[1] for row in rows] == [
        "ray X and Y limits",
        "largest radius",
        "rim rays, one by one",
    ]


def test_a_footprint_larger_than_zemaxs_fails_with_its_numbers(tmp_path):
    from evaluation_tools.from_raycrafter import footprint_comparison as comparison
    from evaluation_tools.pages.footprint_section import surface_rows

    x, y = the_pupil_ring(0.0, 5.0)
    bench = bench_with(fake_result([FakeFootprint(0, x, y)]))
    design = comparison_folder(tmp_path, None, rim_rays_of(0.0, 5.05))
    rows = surface_rows(comparison.compare_surface(design, bench, ENTRY))
    assert rows[0]["result"] == "fail" and "5.0000 against 5.0500" in rows[0]["note"]
    assert rows[2]["result"] == "fail"  # the rim rays are each 0.05 mm out


def test_printed_numbers_are_scored_unless_rim_rays_are_lost_before_the_surface(tmp_path):
    from evaluation_tools.from_raycrafter import footprint_comparison as comparison

    x, y = the_pupil_ring(0.0, 5.0)
    bench = bench_with(fake_result([FakeFootprint(0, x, y)]))
    printed = FOOTPRINT_TEXT
    clean = comparison.compare_surface(
        comparison_folder(tmp_path / "a", printed, rim_rays_of(0.0, 5.0)), bench, ENTRY
    )
    assert clean["zemax_source"] == "the Footprint Diagram's printed numbers"
    assert clean["differences_mm"]["x_max_mm"] == pytest.approx(5.0 - 10.3417)
    lost = rim_rays_of(0.0, 5.0)
    lost[3]["vignetteCode"] = 4  # an aperture before surface 18 stops it
    stopped = comparison.compare_surface(
        comparison_folder(tmp_path / "b", printed, lost), bench, ENTRY
    )
    assert "an aperture stops others" in stopped["zemax_source"]
    assert "as_printed" not in stopped  # RayCrafter's limits hold no ray this surface stops
    assert stopped["zemax_printed"]["x_max_mm"] == 10.3417  # kept, but not scored
    assert abs(stopped["differences_mm"]["x_max_mm"]) < 1e-9


def test_rim_rays_that_one_program_loses_are_not_paired_and_the_row_fails_with_counts(tmp_path):
    from evaluation_tools.from_raycrafter import footprint_comparison as comparison
    from evaluation_tools.pages.footprint_section import surface_rows

    x, y = the_pupil_ring(0.0, 5.0)
    bench = bench_with(fake_result([FakeFootprint(0, x, y)]))
    lost = rim_rays_of(0.0, 5.0)
    for ray in lost[:5]:
        ray["vignetteCode"] = 4
    entry = comparison.compare_surface(comparison_folder(tmp_path, None, lost), bench, ENTRY)
    assert "worst_difference_mm" not in entry["rim_rays"]
    rim_row = surface_rows(entry)[-1]
    assert rim_row["result"] == "fail" and "RayCrafter 121, Zemax 116" in rim_row["note"]


# ------------------------------------------------- where the surface stops some light ---
# A ring of radius 5 mm about y = 7 mm on a surface of semi-aperture 10 mm (``fake_result``): the
# rays with y beyond the aperture arrive at it and are stopped there.
def cut_ring() -> tuple[np.ndarray, np.ndarray, list[dict]]:
    """RayCrafter's rim rays, and Zemax's with the code of surface 18 on those it stops."""
    x, y = the_pupil_ring(7.0, 5.0)
    rays = rim_rays_of(7.0, 5.0)
    for ray in rays:
        ray["vignetteCode"] = 18 if math.hypot(ray["X"], ray["Y"]) > 10.0 else 0
    return x, y, rays


# What Zemax would print of ``cut_ring``: only the rays that no surface stops
PRINTED_CUT = (
    "Surface: 18\nRay X Minimum = -5.0\nRay X Maximum = 5.0\n"
    "Ray Y Minimum = 2.0\nRay Y Maximum = 9.3\nMaximum Radius = 9.99\n"
)


def rows_of_cut(tmp_path, x, y, rays, printed=PRINTED_CUT) -> dict[str, dict]:
    from evaluation_tools.from_raycrafter import footprint_comparison as comparison
    from evaluation_tools.pages.footprint_section import surface_rows

    bench = bench_with(fake_result([FakeFootprint(0, x, y)]))
    entry = comparison.compare_surface(comparison_folder(tmp_path, printed, rays), bench, ENTRY)
    return {row["label"].split(": ")[1]: row for row in surface_rows(entry)}


def test_where_the_surface_stops_light_the_rays_that_get_through_are_compared(tmp_path):
    rows = rows_of_cut(tmp_path, *cut_ring())
    assert {name: row["result"] for name, row in rows.items()} == {
        "ray X and Y limits": "match",
        "largest radius": "match",
        "rim rays, one by one": "match",
        "the limits each program prints": "definition",  # RayCrafter's go on to y = 12 mm
    }
    assert (
        "12.0000 mm in RayCrafter, 9.9900 mm in Zemax"
        in (rows["the limits each program prints"]["note"])
    )


def test_a_ray_that_only_one_program_stops_fails_and_so_do_the_printed_limits(tmp_path):
    x, y, rays = cut_ring()
    for number, code in ((0, 18), (30, 0)):  # one stopped more, one stopped less
        changed = [dict(ray) for ray in rays]
        changed[number]["vignetteCode"] = code
        rows = rows_of_cut(tmp_path / str(number), x, y, changed)
        assert rows["rim rays, one by one"]["result"] == "fail"
        assert rows["the limits each program prints"]["result"] == "fail"


def test_a_stopped_ray_in_another_place_fails(tmp_path):
    x, y, rays = cut_ring()
    rays[30]["Y"] += 0.01  # stopped in both programs, at the top of the ring
    assert rows_of_cut(tmp_path, x, y, rays)["rim rays, one by one"]["result"] == "fail"


def test_printed_limits_outside_raycrafters_are_not_a_definition(tmp_path):
    printed = PRINTED_CUT.replace("-5.0", "-5.5")
    row = rows_of_cut(tmp_path, *cut_ring(), printed)["the limits each program prints"]
    assert row["result"] == "fail" and "Zemax's limits lie outside" in row["note"]


def test_rays_stopped_here_by_one_program_and_earlier_by_the_other_are_the_same_light(tmp_path):
    # A cube: a ray that misses its diagonal (surface 16) misses its side face (18) too
    x, y, rays = cut_ring()
    for ray in rays[28:33]:
        assert ray["vignetteCode"] == 18
        ray["vignetteCode"] = 16
    row = rows_of_cut(tmp_path, x, y, rays)["rim rays, one by one"]
    assert row["result"] == "match" and "121 and 116" in row["note"]


def test_a_program_that_lets_no_ray_through_fails(tmp_path):
    x, y, rays = cut_ring()
    dark = [ray | {"vignetteCode": 4} for ray in rays]
    from evaluation_tools.from_raycrafter import footprint_comparison as comparison
    from evaluation_tools.pages.footprint_section import surface_rows

    bench = bench_with(fake_result([FakeFootprint(0, x, y)]))
    entry = comparison.compare_surface(comparison_folder(tmp_path, None, dark), bench, ENTRY)
    (row,) = surface_rows(entry)
    assert row["result"] == "fail" and "Zemax lets none" in row["note"]


def test_a_field_with_light_in_one_program_only_does_not_pair(tmp_path):
    x, y = the_pupil_ring(0.0, 5.0)
    two_fields = rim_rays_of(0.0, 5.0) + rim_rays_of(0.0, 5.0, field=2)
    rows = rows_of_cut(tmp_path, x, y, two_fields, None)
    assert rows["rim rays, one by one"]["result"] == "fail"


def test_raycrafter_declining_a_surface_is_a_failure_once_zemax_has_run_and_not_before(tmp_path):
    from evaluation_tools.from_raycrafter import footprint_comparison as comparison
    from evaluation_tools.pages.footprint_section import surface_rows

    def declines(element, surface):
        raise ValueError("the element is a fold mirror")

    bench = SimpleNamespace(footprint_diagram=declines)
    before = comparison.compare_surface(comparison_folder(tmp_path / "a", None, None), bench, ENTRY)
    assert surface_rows(before)[0]["result"] is None
    assert "fold mirror" in surface_rows(before)[0]["note"]
    after = comparison.compare_surface(
        comparison_folder(tmp_path / "b", None, rim_rays_of(0.0, 5.0)), bench, ENTRY
    )
    assert surface_rows(after)[0]["result"] == "fail"


def test_the_footprint_tolerance_is_the_rim_sampling_with_its_reason():
    from evaluation_tools.pages import tolerances

    assert tolerances.FOOTPRINT_EXTENT.partial == pytest.approx(
        100 * (1 - math.cos(math.radians(3))), abs=0.02
    )
    assert "1 - cos(3 deg)" in tolerances.FOOTPRINT_EXTENT.reason


def test_the_designs_footprint_settings_name_real_raycrafter_surfaces():
    from evaluation_tools.designs import design_folders
    from evaluation_tools.from_raycrafter.footprint_comparison import footprint_entries

    named = {design.name: footprint_entries(design) for design in design_folders("from_raycrafter")}
    chosen = {name: entries for name, entries in named.items() if entries}
    assert set(chosen) == {
        "fold_SMOD45",
        "4f_scan_system",
        "fold_twinkle_tube_lens",
        "keplerian_telescope_no_eye",
        "objective_olympus_xlumplfln20xw",
        "objective_nikon_cfi75_lwd16xw",
        "objective_olympus_lumplfln40xw",
        "objective_olympus_uplsapo10x",
        # The stops the fields fill only in part (raycrafter #564)
        "partly_filled_stop_lens_back_face",
        "partly_filled_stop_aperture_in_front",
        "partly_filled_stop_aperture_behind",
        # The light sent back through the same lenses (raycrafter #588)
        "send_light_back_telescope",
        "send_light_back_tilted",
        # A beam splitter cube that turns the light (raycrafter #592)
        "cube_turns_focusing_light",
        "cube_return_pass_tilted_mirror",
        # An asphere met twice, and a second one behind it (raycrafter #603)
        "remote_focusing",
        "remote_focusing_mirror_0p60mm",
        "remote_focusing_mirror_0p80mm",
    }
    for entries in chosen.values():
        assert all({"surface", "label", "raycrafter"} <= set(entry) for entry in entries)


def test_each_chosen_surface_is_the_one_zemax_already_measured_at_its_own_rays():
    """The Zemax surface number and RayCrafter's element and face are the same surface: at every
    field none of whose rays is stopped before it, RayCrafter's ray limits equal those of
    Zemax's hexapolar rays on that surface (``surfaces.csv`` of the existing run, 0.1 um). A
    design not yet run in Zemax is checked only for RayCrafter taking the surface."""
    import csv
    import warnings

    from latest_zemax_output import latest_zemax_output
    from raycrafter import Bench

    from evaluation_tools.designs import design_folders, load_json
    from evaluation_tools.from_raycrafter.export_record import RECORD_FILE
    from evaluation_tools.from_raycrafter.footprint_comparison import (
        footprint_entries,
        raycrafter_footprint,
    )

    warnings.filterwarnings("ignore")
    checked = 0
    for design in design_folders("from_raycrafter"):
        for entry in footprint_entries(design):
            bench = Bench(empty=True)
            bench.load_project(design / load_json(design / RECORD_FILE)["raycrafter"])
            _, result = raycrafter_footprint(bench, entry)
            assert result is not None, f"{design.name}: RayCrafter declines {entry}"
            path = latest_zemax_output(design) / "as_exported" / "surfaces.csv"
            if not path.exists():
                continue  # no Zemax run yet: only that RayCrafter takes the surface is checked
            rows = list(csv.DictReader(path.open(encoding="utf-8")))
            for footprint in result.footprints:
                row = next(
                    r
                    for r in rows
                    if int(r["field"]) == footprint.field_index + 1
                    and int(r["surface"]) == entry["surface"]
                )
                if float(row["vignetted"]):
                    continue  # rays lost earlier are in Zemax's extent and not in RayCrafter's
                for ours, key in (
                    (footprint.x_range_mm[0], "x_min_mm"),
                    (footprint.x_range_mm[1], "x_max_mm"),
                    (footprint.y_range_mm[0], "y_min_mm"),
                    (footprint.y_range_mm[1], "y_max_mm"),
                ):
                    assert ours == pytest.approx(float(row[key]), abs=1e-4), (design.name, key)
                checked += 1
    assert checked >= 8


def test_the_figure_is_drawn_only_for_a_surface_zemax_has_rim_rays_for(tmp_path):
    import matplotlib

    matplotlib.use("Agg")
    from evaluation_tools.from_raycrafter import footprint_comparison as comparison

    x, y = the_pupil_ring(1.0, 5.0)
    bench = bench_with(fake_result([FakeFootprint(0, x, y)]))
    entries = [ENTRY]
    assert (
        comparison.footprint_figures(comparison_folder(tmp_path / "a", None, None), bench, entries)
        == {}
    )
    design = comparison_folder(tmp_path / "b", None, rim_rays_of(1.0, 5.0))
    figures = comparison.footprint_figures(design, bench, entries)
    assert list(figures) == ["footprint_surface_18"]
    axes = figures["footprint_surface_18"].axes[0]
    labels = [line.get_label() for line in axes.get_lines()]
    assert "Zemax" in labels and "RayCrafter (outline)" in labels


def test_a_printed_footprint_of_another_surface_is_not_scored(tmp_path):
    """If Zemax's settings did not take, its text is of another surface: the rim rays, traced to
    the surface asked for, are compared instead."""
    from evaluation_tools.from_raycrafter import footprint_comparison as comparison

    x, y = the_pupil_ring(0.0, 5.0)
    bench = bench_with(fake_result([FakeFootprint(0, x, y)]))
    printed = FOOTPRINT_TEXT.replace("Surface: 18", "Surface: 3")
    entry = comparison.compare_surface(
        comparison_folder(tmp_path, printed, rim_rays_of(0.0, 5.0)), bench, ENTRY
    )
    assert "text is of surface 3, not 18" in entry["zemax_source"]
    assert entry["zemax_printed"]["surface"] == 3
    assert max(abs(v) for v in entry["differences_mm"].values()) < 1e-9
