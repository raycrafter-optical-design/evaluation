"""Zemax's spider checked with rays (raycrafter #393, #418): the pupil grid, the probes, the step on
a made-up run, and the rows."""

import csv
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from raycrafter.core.obstructions import make_obstruction

from evaluation_tools.from_raycrafter.spider_comparison import judge_probes
from evaluation_tools.from_zemax import make_zemax_reference as reference
from evaluation_tools.from_zemax import zemax_rays, zemax_settings
from evaluation_tools.from_zemax.zemax_spider import (
    do_spider,
    probe_points,
    pupil_grid,
    spider_plan,
    stopped_by_surface,
)
from evaluation_tools.pages import spider_section

REPO = Path(__file__).resolve().parents[2]


def newtonian_open(x_mm, y_mm):
    """The Newtonian's pupil (200 mm) left open by its 46.482 mm body and four 1 mm vanes at 0."""
    return ~((x_mm**2 + y_mm**2 <= 23.241**2) | (np.abs(x_mm) <= 0.5) | (np.abs(y_mm) <= 0.5))


def bar_open(x_mm, y_mm):
    """A 20 mm pupil left open by a 1 mm bar along x through y = 1 mm."""
    return np.abs(y_mm - 1.0) > 0.5


# The open share of each, by the closed form (the strip's area integrated exactly).
NEWTONIAN_OPEN = 0.9362121572470722
BAR_OPEN = 0.9366840718975236


@pytest.mark.parametrize(
    ("radius_mm", "is_open", "closed_form"),
    [(100.0, newtonian_open, NEWTONIAN_OPEN), (10.0, bar_open, BAR_OPEN)],
)
def test_the_turned_grid_counts_the_open_area_to_within_5e_5(radius_mm, is_open, closed_form):
    px, py = (np.array(values) for values in pupil_grid(400))
    assert len(px) == pytest.approx(math.pi / 4 * 400**2, rel=1e-3)
    counted = is_open(radius_mm * px, radius_mm * py).mean()
    assert counted == pytest.approx(closed_form, rel=5e-5)


def test_the_closed_forms():
    from scipy.integrate import quad

    half_vane = quad(lambda y: math.sqrt(1e4 - y * y) - math.sqrt(23.241**2 - y * y), -0.5, 0.5)
    blocked = math.pi * 23.241**2 + 4 * half_vane[0]
    assert 1 - blocked / (math.pi * 1e4) == pytest.approx(NEWTONIAN_OPEN, rel=1e-12)
    bar = quad(lambda y: 2 * math.sqrt(100 - y * y), 0.5, 1.5)[0]
    assert 1 - bar / (math.pi * 100) == pytest.approx(BAR_OPEN, rel=1e-12)


def test_probes_lie_across_each_arm():
    probes = probe_points((1.0, 1.0), [0, 90], 5.0, [0.4, -0.6])
    assert [(p["x_mm"], p["y_mm"]) for p in probes] == [
        (6.0, 1.4),
        (6.0, 0.4),
        (0.6, 6.0),
        (1.6, 6.0),
    ]
    assert probes[0]["label"] == "arm at 0 deg, +0.4 mm across"


def test_the_designs_probes_are_the_helper_s():
    settings = json.loads(
        (
            REPO / "designs/from_raycrafter/spider_bar_off_centre_ideal_f5/zemax_analyses.json"
        ).read_text()
    )
    expected = probe_points((1.0, 1.0), [0, 180], 5.0, [0.4, -0.4, 0.6, -0.6])
    assert settings["spider"]["probes"][:8] == expected


def test_a_plan_needs_the_spider_s_surface():
    with pytest.raises(SystemExit, match="surface"):
        spider_plan({"spider": {"probes": []}})
    assert spider_plan({"spider": {"surface": 2}})["pupil_grid_steps"] == 600


def test_stopped_rays_are_counted_by_surface():
    rays = [
        {"ErrorCode": 0, "vignetteCode": 0},
        {"ErrorCode": 0, "vignetteCode": 2},
        {"ErrorCode": 0, "vignetteCode": 2},
        {"ErrorCode": 5, "vignetteCode": 0},
    ]
    assert stopped_by_surface(rays) == {"2": 2, "error": 1}


def test_the_spider_is_a_step_that_does_not_make_a_run_pending():
    assert zemax_settings.SPIDER in zemax_settings.ADDED_STEPS
    assert zemax_settings.SPIDER in reference.ADDED_STEP_FUNCTIONS


def fake_bar_trace(run, hx, hy, surface, wavelength=None, pupil=None, opd_mode=None):
    """The bar design as Zemax should trace it: the pupil's radius is 10 mm and surface 2 stops
    a ray within 0.5 mm of y = 1 mm."""
    rows = []
    for px, py in zip(*pupil):
        x, y = 10.0 * px, 10.0 * py
        stopped = surface == "Image" and abs(y - 1.0) <= 0.5
        rows.append(
            {
                "px": px,
                "py": py,
                "X": x,
                "Y": y,
                "ErrorCode": 0,
                "vignetteCode": 2 if stopped else 0,
            }
        )
    return rows


def test_the_step_on_a_made_up_run(tmp_path, monkeypatch):
    monkeypatch.setattr(zemax_rays, "trace_pupil", fake_bar_trace)
    kinds = SimpleNamespace(EPDI="EPDI")
    zos = SimpleNamespace(
        ZOSAPI=SimpleNamespace(Editors=SimpleNamespace(MFE=SimpleNamespace(MeritOperandType=kinds)))
    )
    oss = SimpleNamespace(MFE=SimpleNamespace(GetOperandValue=lambda kind, *rest: 20.0))
    run = reference.Run(zos, oss, tmp_path, {"sampling": {}})
    probes = probe_points((1.0, 1.0), [0], 5.0, [0.4, 0.6])
    do_spider(run, {"surface": 2, "pupil_grid_steps": 200, "probes": probes})
    assert run.failed == []
    light = json.loads((tmp_path / "spider/light_through.json").read_text())
    assert light["fraction_through"] == pytest.approx(BAR_OPEN, rel=5e-4)
    assert set(light["stopped_by_surface"]) == {"2"}
    with (tmp_path / "spider/probe_rays.csv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert [int(row["vignetteCode"]) for row in rows] == [2, 0]
    assert float(rows[0]["y_at_spider_mm"]) == pytest.approx(1.4)
    record = json.loads((tmp_path / "spider/spider_run.json").read_text())
    assert record["entrance_pupil_radius_mm"] == 10.0


def bar_obstruction():
    return make_obstruction(
        95.0,
        diameter_mm=0.0,
        vane_count=2,
        vane_width_mm=1.0,
        vane_angle_deg=0.0,
        centre_x_mm=1.0,
        centre_y_mm=1.0,
    )


def probe_row(label, x, y, vignette):
    return {
        "label": label,
        "x_aimed_mm": x,
        "y_aimed_mm": y,
        "x_at_spider_mm": x,
        "y_at_spider_mm": y,
        "ErrorCode": 0.0,
        "vignetteCode": vignette,
    }


def test_raycrafter_judges_each_probe_where_zemax_says_it_crossed():
    probes = [probe_row("in", 6.0, 1.4, 2.0), probe_row("out", 6.0, 1.6, 0.0)]
    judged = judge_probes(bar_obstruction(), probes)
    assert [(p["raycrafter_blocks"], p["zemax_blocks"], p["same"]) for p in judged] == [
        (True, True, True),
        (False, False, True),
    ]
    # Had Zemax put the bar on the axis (no decentre), the ray at y = 0.4 would be stopped.
    (wrong,) = judge_probes(bar_obstruction(), [probe_row("below", 6.0, 0.4, 2.0)])
    assert not wrong["same"]


def test_spider_rows():
    (waiting,) = spider_section.spider_rows(
        {"raycrafter_fraction_through": 0.94, "not_run": "not yet"}
    )
    assert waiting["result"] is None and "0.94000" in waiting["note"]
    entry = {
        "raycrafter_fraction_through": 0.9407,
        "zemax_fraction_through": 0.9367,
        "zemax_rays": {"rays": 282762, "through": 264859, "stopped_by_surface": {"2": 17903}},
        "relative_difference_percent": 100 * 0.004 / 0.9367,
        "probes": [{"label": "a", "same": True, "zemax_blocks": True, "aim_missed_by_mm": 0.0}],
        "probes_differing": 0,
    }
    light, probes = spider_section.spider_rows(entry)
    assert light["result"] == "partial"  # 0.43 %: beyond 0.1, within 1
    assert probes["result"] == "match"
    assert spider_section.spider_rows(None) == []
