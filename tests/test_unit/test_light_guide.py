"""A light guide's throughput: the ray set, Zemax's trace of it, the count, and the verdicts.

Nothing here needs Zemax: its batch ray trace is a stand-in that moves rays in straight lines,
and the made-up run (``fake_light_guide_run``) is RayCrafter's own trace in Zemax's files.
"""

import html
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from fake_light_guide_run import DESIGN, FROM_RAYCRAFTER, make_run
from raycrafter import Bench

from evaluation_tools.from_raycrafter import light_guide_designs as designs
from evaluation_tools.from_raycrafter import light_guide_throughput as throughput
from evaluation_tools.from_raycrafter.light_guide_rays import (
    RAY_COUNT,
    RAYS_FILE,
    file_sha256,
    load_rays,
    make_rays,
    write_npz,
)
from evaluation_tools.from_zemax import make_zemax_reference as reference
from evaluation_tools.from_zemax import zemax_light_guide as step
from evaluation_tools.from_zemax import zemax_settings
from evaluation_tools.note_length import long_blocks
from evaluation_tools.pages import landing, raycrafter_page
from evaluation_tools.pages.light_guide_rows import light_guide_rows

DESIGN_NAMES = [design.name for design in designs.DESIGNS]


# ---------------------------------------------------------------------------- ray set ---
def test_rays_are_inside_the_core_and_the_na_and_even_by_area_and_direction_sine():
    rays = make_rays(5.0, 0.59, count_exponent=14)
    radius, sine = np.hypot(rays["x_mm"], rays["y_mm"]), np.hypot(rays["L"], rays["M"])

    assert radius.max() <= 2.5 and sine.max() <= 0.59
    # Even by area: a quarter of the rays are inside half the radius, and the same for the sines
    assert np.mean(radius <= 1.25) == pytest.approx(0.25, abs=0.005)
    assert np.mean(sine <= 0.295) == pytest.approx(0.25, abs=0.005)
    for values in rays.values():  # no preferred side
        assert abs(values.mean()) < 0.02 * np.abs(values).max()
    # Position and direction are not tied together
    assert abs(np.corrcoef(radius, sine)[0, 1]) < 0.02


def test_the_rays_are_the_same_for_a_seed_and_differ_for_another():
    first, again = make_rays(3.0, 0.22, count_exponent=8), make_rays(3.0, 0.22, count_exponent=8)
    other = make_rays(3.0, 0.22, seed=1, count_exponent=8)

    assert all(np.array_equal(first[name], again[name]) for name in first)
    assert not np.array_equal(first["x_mm"], other["x_mm"])


def test_a_ray_file_has_the_same_bytes_whenever_it_is_written(tmp_path):
    arrays = {"x_mm": np.arange(5, dtype=np.float32)}
    write_npz(tmp_path / "a.npz", arrays)
    write_npz(tmp_path / "b.npz", arrays)

    assert file_sha256(tmp_path / "a.npz") == file_sha256(tmp_path / "b.npz")


@pytest.mark.parametrize("name", DESIGN_NAMES)
def test_a_designs_ray_set_is_the_committed_one_and_the_one_its_settings_record(name):
    folder = FROM_RAYCRAFTER / name
    settings = zemax_settings.load_settings(folder)  # refuses a file that is not the recorded one
    rays = load_rays(folder / RAYS_FILE)
    made = make_rays(rays["core_diameter_mm"], rays["numerical_aperture"])

    assert settings["light_guide_rays"]["rays"] == rays["x"].size == RAY_COUNT
    assert np.array_equal(rays["x"], made["x_mm"].astype(np.float32).astype(np.float64))
    assert np.array_equal(rays["L"], made["L"].astype(np.float32).astype(np.float64))
    assert np.allclose(rays["L"] ** 2 + rays["M"] ** 2 + rays["N"] ** 2, 1.0)
    assert rays["N"].min() > 0.0 and (rays["z"] == 0.0).all()


@pytest.mark.parametrize("design", designs.DESIGNS, ids=DESIGN_NAMES)
def test_the_ray_set_is_that_of_the_projects_guide(design):
    bench = Bench(empty=True)
    bench.load_project(FROM_RAYCRAFTER / design.name / f"{design.name}.raycrafter")
    rays = load_rays(FROM_RAYCRAFTER / design.name / RAYS_FILE)
    guide = bench.state().light_guide

    assert (guide.diameter_mm, guide.numerical_aperture) == (
        rays["core_diameter_mm"],
        rays["numerical_aperture"],
    )
    assert bench.state().detector.diameter_mm == designs.DETECTOR_DIAMETER_MM


EXPECTED = {
    "light_guide_5mm_NA059_two_condensers": 0.639,
    "light_guide_3mm_NA059_two_condensers": 1.000,
    # Built anew, autofocus on the spot puts the image plane 0.43 mm nearer than in the committed
    # design (which Zemax ran, and still gives 0.147 against Zemax's 0.147): raycrafter #474
    # measures this cut spot on a plain grid, 6 % larger than the fitted pattern did, and its
    # smallest RMS moves.
    "light_guide_5mm_NA059_curved_side_first": 0.135,
    "light_guide_5mm_NA059_three_lenses_250mm": 0.407,
}


@pytest.mark.parametrize("design", designs.DESIGNS, ids=DESIGN_NAMES)
def test_raycrafters_throughput_of_each_design(design):
    result = designs.build(design).light_delivered()

    assert result.is_of_all_light
    assert result.geometric == pytest.approx(EXPECTED[design.name], abs=0.005)


# ------------------------------------------------------------------ the Zemax step ---
class FakeBatch:
    """A batch ray trace in a system of planes along z where rays go straight on: ``clap[k]`` is
    the radius of surface k's aperture (a ray beyond it is vignetted there, and traced on) and
    ``miss[k]`` the radius beyond which a ray misses surface k (error 2, or 3 if ``tir``)."""

    def __init__(self, system, count, to_surface):
        self.system, self.count, self.to_surface = system, count, to_surface
        self.rays, self.position = [], 0

    def AddRay(self, wave, x, y, z, direction_l, direction_m, direction_n):  # noqa: N802
        self.rays.append((x, y, z, direction_l, direction_m, direction_n))
        return True

    def StartReadingResults(self):  # noqa: N802
        self.position = 0

    def ReadNextResult(self):  # noqa: N802
        x0, y0, _, l_cos, m_cos, n_cos = self.rays[self.position]
        self.position += 1
        vignette = error = 0
        for surface in range(1, self.to_surface + 1):
            travelled = self.system.positions[surface]
            x, y = x0 + travelled * l_cos / n_cos, y0 + travelled * m_cos / n_cos
            radius = np.hypot(x, y)
            if not vignette and radius > self.system.clap.get(surface, np.inf):
                vignette = surface
            if not error and radius > self.system.miss.get(surface, np.inf):
                error = 3 if surface in self.system.tir else 2
            if error:
                break
        return (True, self.position, error, vignette, x, y, 0.0, l_cos, m_cos, n_cos, 0, 0, 1, 1.0)


class FakeTool:
    def __init__(self, system):
        self.system = system

    def CreateDirectUnpol(self, count, kind, start, to_surface):  # noqa: N802
        assert kind == "real" and start == 0
        return FakeBatch(self.system, count, to_surface)

    def RunAndWaitForCompletion(self):  # noqa: N802
        return True

    def Close(self):  # noqa: N802
        pass


class FakeSystem:
    """Surfaces 0 (the fibre) to 4 (the image) at these distances (mm)."""

    positions = [0.0, 10.0, 20.0, 30.0, 40.0]
    clap = {2: 7.0}
    miss = {3: 8.0}
    tir = {3}

    def __init__(self, object_gap_mm=10.0):
        self.object_gap_mm = object_gap_mm
        self.aiming = SimpleNamespace(RayAiming="Real")
        self.LDE = SimpleNamespace(
            NumberOfSurfaces=5,
            GetSurfaceAt=lambda number: SimpleNamespace(Thickness=self.object_gap_mm),
        )
        self.Tools = SimpleNamespace(OpenBatchRayTrace=lambda: FakeTool(self))
        self.SystemData = SimpleNamespace(RayAiming=self.aiming)

    def update_status(self):
        pass


def fake_run(tmp_path, system, count_exponent=7):
    """A ``Run`` on the fake system, with a ray set of 2**count_exponent rays in ``tmp_path``."""
    rays = make_rays(0.2, 0.22, count_exponent=count_exponent)
    arrays = {name: rays[name].astype(np.float32) for name in ("x_mm", "y_mm", "L", "M")}
    arrays |= {"core_diameter_mm": np.asarray(0.2), "numerical_aperture": np.asarray(0.22)}
    write_npz(tmp_path / RAYS_FILE, arrays | {"seed": np.asarray(1)})
    entry = {
        "file": RAYS_FILE,
        "sha256": file_sha256(tmp_path / RAYS_FILE),
        "rays": 2**count_exponent,
        "detector_diameter_mm": 2.0,
    }
    zos = SimpleNamespace(
        ZOSAPI=SimpleNamespace(
            Tools=SimpleNamespace(RayTrace=SimpleNamespace(RaysType=SimpleNamespace(Real="real"))),
            SystemData=SimpleNamespace(RayAimingMethod=SimpleNamespace(Off="Off")),
        )
    )
    output = tmp_path / "output"
    return reference.Run(zos, system, output, {"sampling": {}}), entry


def test_the_step_traces_every_ray_in_chunks_and_writes_what_zemax_gave(tmp_path, monkeypatch):
    monkeypatch.setattr(step, "CHUNK_RAYS", 50)  # so that the 128 rays take three chunks
    system = FakeSystem()
    run, entry = fake_run(tmp_path, system)
    # Wide rays: some pass the aperture at surface 2, some miss surface 3
    monkeypatch.setattr(FakeSystem, "clap", {2: 2.0})
    monkeypatch.setattr(FakeSystem, "miss", {3: 3.0})

    step.trace_light_guide_rays(run, tmp_path, entry, "as_exported")

    with np.load(run.output / "as_exported" / step.TRACED_FILE) as saved:
        traced = {name: saved[name] for name in saved.files}
    record = json.loads((run.output / "as_exported" / step.RECORD_FILE).read_text())
    assert traced["error_code"].size == 128
    assert system.aiming.RayAiming == "Off" and record["ray_aiming"] == {
        "before": "Real",
        "after": "Off",
    }
    assert record["sha256"] == entry["sha256"] and run.record["light_guide_rays"]["rays"] == 128
    assert set(traced) >= {"error_code", "vignette_code", "x", "y", "z", "L", "M", "N"}
    # The error is at surface 3 (a TIR there), found by tracing the rays that have one to each
    # surface; the vignetting code is the first aperture, surface 2
    erring = traced["error_code"] != 0
    assert np.all(traced["first_error_surface"][~erring] == step.NO_ERROR)
    assert np.all(traced["first_error_surface"][erring] == 3)
    assert set(traced["error_code"][erring]) <= {step.TIR_CODE}
    assert set(traced["vignette_code"]) <= {0, 2}
    assert record["counts"]["rays"] == 128
    assert record["counts"]["clear"] == int((~erring & (traced["vignette_code"] == 0)).sum())
    # Rays carry on in straight lines from the fibre's face: x at the image is x0 + 40 L / N
    rays = load_rays(tmp_path / RAYS_FILE)
    clear = ~erring
    expected = rays["x"] + 40.0 * rays["L"] / rays["N"]
    assert np.allclose(traced["x"][clear], expected[clear])


def test_the_step_stops_if_two_rays_do_not_land_where_the_gap_puts_them(tmp_path):
    system = FakeSystem(object_gap_mm=12.0)  # Zemax says 12 mm; the rays travel 10 mm
    run, entry = fake_run(tmp_path, system)

    with pytest.raises(RuntimeError, match="start-surface check"):
        step.trace_light_guide_rays(run, tmp_path, entry, "as_exported")
    assert not list(run.output.glob("**/*.npz"))  # nothing written


def test_the_step_refuses_a_ray_set_that_is_not_the_recorded_one(tmp_path):
    run, entry = fake_run(tmp_path, FakeSystem())
    entry["sha256"] = "0" * 64

    with pytest.raises(RuntimeError, match="not the ray set"):
        step.trace_light_guide_rays(run, tmp_path, entry, "as_exported")


def test_a_result_that_is_not_one_per_ray_in_order_is_refused(tmp_path, monkeypatch):
    run, entry = fake_run(tmp_path, FakeSystem())
    reads = FakeBatch.ReadNextResult

    def out_of_order(self):
        reply = list(reads(self))
        reply[1] = self.position * 2  # ray numbers 2, 4, 6 ...
        return tuple(reply)

    monkeypatch.setattr(FakeBatch, "ReadNextResult", out_of_order)

    with pytest.raises(RuntimeError, match="in order"):
        step.trace_light_guide_rays(run, tmp_path, entry, "as_exported")


# ---------------------------------------------------------------------- the settings ---
def test_a_ray_set_that_is_not_the_recorded_one_stops_the_run(tmp_path):
    folder = tmp_path / DESIGN
    shutil.copytree(FROM_RAYCRAFTER / DESIGN, folder, ignore=shutil.ignore_patterns("HTML*"))
    settings_path = folder / "zemax_analyses.json"
    settings = json.loads(settings_path.read_text())
    settings["light_guide_rays"]["sha256"] = "0" * 64
    settings_path.write_text(json.dumps(settings))

    with pytest.raises(SystemExit, match="is not the ray set"):
        zemax_settings.load_settings(folder)

    del settings["light_guide_rays"]["detector_diameter_mm"]
    settings_path.write_text(json.dumps(settings))
    with pytest.raises(SystemExit, match="has no detector_diameter_mm"):
        zemax_settings.load_settings(folder)


@pytest.mark.parametrize("name", DESIGN_NAMES)
def test_the_plan_lists_the_ray_trace_and_no_field_analyses(name, capsys):
    folder = FROM_RAYCRAFTER / name
    settings = zemax_settings.load_settings(folder)

    assert zemax_settings.planned_systems(settings) == ["as_exported"]
    zemax_settings.list_plan(folder, settings)
    plan = capsys.readouterr().out
    assert "light_guide_rays: 262144 rays of light_guide_rays.npz" in plan
    assert "CreateDirectUnpol" in plan and "no field analyses" in plan
    assert "scans:" not in plan and "spot" not in plan


def test_every_design_is_in_the_light_guide_group_on_the_landing_page():
    for name in DESIGN_NAMES:
        design = json.loads((FROM_RAYCRAFTER / name / "design.json").read_text())
        assert design["group"] == "light_guide_throughput"
        assert design["name"] == name
    assert landing.RAYCRAFTER_GROUPS["light_guide_throughput"] == "Light guide throughput"


# -------------------------------------------------------------------------- the count ---
LENSES = [
    throughput.LensPlace("Lens 1 (A)", 1, 2, "A"),
    throughput.LensPlace("Lens 2 (B)", 3, 4, "B"),
]


def made_up_traced():
    """Nine rays, Zemax's way: on the detector, beside it, vignetted at each lens, a TIR and a
    miss at lens 1 and 2 (the surface is only in ``first_error_surface``), a vignetted ray that
    would also have an error later, an error with no surface known, and one at the image."""
    #                       0     1     2     3     4     5     6     7     8
    error = np.array([0, 0, 0, 0, 3, 2, 2, 2, 2])
    vignette = np.array([0, 0, 2, 4, 0, 0, 1, 0, 0])
    first_error = np.array([-1, -1, -1, -1, 3, 1, 3, -1, 5])
    inside = np.array([0.5, 1.5, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1])
    return {
        "error_code": error,
        "vignette_code": vignette,
        "first_error_surface": first_error,
        "x": inside,
        "y": np.zeros(9),
    }


def test_zemax_throughput_counts_rays_with_no_error_no_vignetting_inside_the_detector():
    traced = made_up_traced()

    place, cause = throughput.zemax_places(traced, LENSES, 5, detector_diameter_mm=2.0)

    assert place.tolist() == [
        throughput.DELIVERED,
        throughput.BESIDE_DETECTOR,  # clear, but 1.5 mm out on a detector 1 mm in radius
        "Lens 1 (A)",  # vignetted at surface 2
        "Lens 2 (B)",  # vignetted at surface 4
        "Lens 2 (B)",  # TIR at surface 3
        "Lens 1 (A)",  # missed surface 1
        "Lens 1 (A)",  # vignetted at 1, before its error at 3
        throughput.UNPLACED,  # an error, at no surface found
        throughput.IMAGE_SURFACE,  # an error at the image surface
    ]
    assert cause.tolist() == ["", "", "vignetted", "vignetted", "tir", "missed", "vignetted"] + [
        "missed",
        "missed",
    ]
    counts = step.counts_of({**traced, "ray_number": np.arange(9)}, 2.0)
    assert counts["on_detector"] == 1 and counts["clear"] == 2 and counts["vignetted"] == 3
    assert (counts["error_missed"], counts["error_tir"]) == (4, 1)


def test_an_error_before_a_vignetting_stop_is_where_the_ray_is_stopped():
    surface, cause = throughput.stopping_surface(
        np.array([3, 2]), np.array([4, 1]), np.array([3, 5])
    )

    assert surface.tolist() == [3, 1] and cause.tolist() == ["tir", "vignetted"]


def test_a_stop_at_a_surface_of_no_lens_is_reported():
    traced = made_up_traced()
    traced["vignette_code"][3] = 9

    with pytest.raises(ValueError, match="belong to no lens"):
        throughput.zemax_places(traced, LENSES, 5, 2.0)


def test_the_binomial_error_of_a_share():
    assert throughput.binomial_error(0.5, 10_000) == pytest.approx(0.005)
    assert throughput.binomial_error(1.0, 10_000) == 0.0


# ----------------------------------------------------------------------- the verdicts ---
def guide_with(zemax: float, raycrafter: float, differing: float) -> dict:
    return {
        "rays": 1000,
        "zemax": {"throughput": zemax, "standard_error": 0.001},
        "raycrafter": {
            "throughput": raycrafter,
            "standard_error": 0.002,
            "collected_of_all": 1.0,
            "geometric": raycrafter,
            "on_the_zemax_rays": raycrafter,
        },
        "same_rays": {
            "differ": 1,
            "share_differing": differing,
            "only_zemax_delivers": 1,
            "only_raycrafter_delivers": 0,
            "pairs": [{"raycrafter": "delivered", "zemax": "Lens 1 (A)", "rays": 1}],
        },
    }


@pytest.mark.parametrize(
    ("difference", "result"),
    [(0.0049, "match"), (0.0051, "partial"), (0.0199, "partial"), (0.0201, "fail")],
)
def test_the_throughput_verdict_is_match_to_half_a_point_partial_to_two(difference, result):
    rows = light_guide_rows(guide_with(0.60, 0.60 + difference, 0.0))

    assert rows[0]["result"] == result
    assert rows[0]["tolerance"] == "S = 2 % points"
    assert rows[0]["tolerance_detail"] == "Match within 0.5 % points, partial within 2 % points"


@pytest.mark.parametrize(
    ("share", "result"),
    [(0.0, "match"), (0.0009, "match"), (0.0011, "partial"), (0.0099, "partial"), (0.0101, "fail")],
)
def test_the_same_rays_verdict_is_match_to_a_tenth_of_a_percent_partial_to_one(share, result):
    rows = light_guide_rows(guide_with(0.5, 0.5, share))

    assert rows[1]["result"] == result
    assert rows[1]["tolerance"] == "S = 1 % of rays"
    assert rows[1]["tolerance_detail"] == "Match within 0.1 % of rays, partial within 1 % of rays"


# ------------------------------------------------------------- RayCrafter against Zemax ---
def comparison_of(design: Path) -> throughput.LightGuideComparison:
    return throughput.LightGuideComparison(design, throughput.light_guide_settings(design))


def test_a_zemax_that_agrees_with_raycrafter_ray_by_ray_matches(tmp_path):
    guide = comparison_of(make_run(tmp_path)).results()["light_guide"]

    assert guide["zemax"]["throughput"] == pytest.approx(0.6386, abs=0.001)
    assert guide["raycrafter"]["throughput"] == pytest.approx(0.6385, abs=0.005)
    assert guide["same_rays"]["differ"] == 0
    assert guide["lenses"] == ["Lens 1 (ACL5040U)", "Lens 2 (ACL5040U)"]
    assert [row["result"] for row in light_guide_rows(guide)] == ["match", "match"]
    beside = next(row for row in guide["losses"] if row["place"] == throughput.BESIDE_DETECTOR)
    assert beside["zemax"] == pytest.approx(0.3613, abs=0.001)
    assert beside["raycrafter"] == pytest.approx(0.3615, abs=0.001)


def test_light_the_first_lens_stops_is_counted_once():
    folder = FROM_RAYCRAFTER / "light_guide_5mm_NA059_curved_side_first"
    bench = Bench(empty=True)
    bench.load_project(folder / f"{folder.name}.raycrafter")
    state = bench.state()
    lenses = throughput.lens_places(state)
    rays = load_rays(folder / "light_guide_rays.npz")
    places = throughput.raycrafter_places(bench, rays, lenses)["place"]

    ours = throughput.raycrafter_numbers(bench)
    no_cause = np.full(places.size, "", dtype=object)
    losses = throughput.loss_rows(places, no_cause, ours, state, lenses)

    # The first lens passes less than half of the light, so counting its loss twice would show.
    assert ours["collected_of_all"] < 0.5
    assert ours["throughput"] == pytest.approx((places == throughput.DELIVERED).mean(), abs=0.005)
    assert ours["collected_of_all"] * ours["geometric"] == pytest.approx(ours["throughput"])
    assert ours["throughput"] + sum(row["raycrafter"] for row in losses) == pytest.approx(1.0)
    for row in losses:  # "zemax" is here the count of RayCrafter's own optic on the ray set
        assert row["raycrafter"] == pytest.approx(row["zemax"], abs=0.005), row["place"]


def test_light_zemax_stops_at_a_lens_is_a_fail_and_is_in_the_loss_table(tmp_path):
    def stop_a_twentieth_at_lens_two(table):
        on_detector = np.flatnonzero(np.hypot(table["x"], table["y"]) <= 2.0)
        table["vignette_code"][on_detector[: len(on_detector) // 20]] = 3  # lens 2's first surface

    design = make_run(tmp_path, change=stop_a_twentieth_at_lens_two)
    guide = comparison_of(design).results()["light_guide"]
    rows = light_guide_rows(guide)

    assert guide["same_rays"]["only_raycrafter_delivers"] == guide["same_rays"]["differ"] > 0
    assert guide["same_rays"]["share_differing"] == pytest.approx(0.0319, abs=0.002)
    assert [row["result"] for row in rows] == ["fail", "fail"]
    stopped = next(row for row in guide["losses"] if row["place"] == "Lens 2 (ACL5040U)")
    assert stopped["zemax"] == pytest.approx(0.0319, abs=0.002) and stopped["raycrafter"] == 0.0
    assert stopped["vignetted"] == stopped["zemax"]
    assert guide["same_rays"]["pairs"][0] == {
        "raycrafter": throughput.DELIVERED,
        "zemax": "Lens 2 (ACL5040U)",
        "rays": guide["same_rays"]["differ"],
    }


def test_a_run_of_another_ray_set_or_a_missing_trace_is_refused(tmp_path):
    design = make_run(tmp_path)
    run_file = design / "Zemax_reference_output" / "run.json"
    run = json.loads(run_file.read_text())
    run["light_guide_rays"]["sha256"] = "0" * 64
    run_file.write_text(json.dumps(run))

    with pytest.raises(ValueError, match="another ray set"):
        comparison_of(design)


def test_the_page_of_a_made_up_run_has_the_rows_the_losses_and_short_text(tmp_path):
    from evaluation_tools.from_raycrafter import compare_zemax

    design = make_run(tmp_path)
    comparison = compare_zemax.compare_design(design)
    entry = raycrafter_page.build_design(design)
    page = html.unescape((design / "HTML_summary" / "index.html").read_text(encoding="utf-8"))

    assert comparison.name == "zemax_comparison.json"
    assert entry["raycrafter_counts"]["fail"] == 0 and entry["raycrafter_counts"]["match"] == 6
    assert "Throughput: share of the fibre's light on the detector" in page
    assert "The same rays: share whose fate differs" in page
    assert 'id="light-guide-losses"' in page and "Where the light goes" in page
    assert "Lens 2 (ACL5040U)" in page and "beside the detector" in page
    assert "light_guide_image.png" in page and "layout.png" in page
    assert (design / "raycrafter_analysis" / "README.md").read_text().count("figs/spots.png") == 0
    assert not long_blocks(page)
