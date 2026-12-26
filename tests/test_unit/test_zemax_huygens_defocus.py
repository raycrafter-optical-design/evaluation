"""The Huygens PSFs out of focus (raycrafter #558): what the step asks of Zemax, that it reads
back what it set, and how the run is judged. No Zemax."""

from types import SimpleNamespace

import pytest

from evaluation_tools.from_raycrafter import huygens_defocus_check
from evaluation_tools.from_raycrafter.huygens_defocus_check import PREDICTED, verdicts
from evaluation_tools.from_zemax import zemax_huygens_defocus, zemax_settings
from evaluation_tools.from_zemax.zemax_settings import (
    HUYGENS_DEFOCUS,
    find_design,
    huygens_defocus_plan,
    load_settings,
    planned_systems,
)

DESIGN = "immersion_object_under_coverslip"


def design_settings() -> dict:
    return load_settings(find_design(DESIGN))


class FakeSurface(SimpleNamespace):
    pass


def fake_run(settings, monkeypatch, moves_aperture=False):
    """A run whose OpticStudio is a few attributes; the PSFs asked for are listed in ``asked``."""
    gap = FakeSurface(Thickness=0.0)
    lens_data = SimpleNamespace(
        NumberOfSurfaces=7, StopSurface=1, GetSurfaceAt=lambda number: {5: gap}[number]
    )
    run = SimpleNamespace(
        settings=settings,
        failed=[],
        written={},
        asked=[],
        integral="Auto",
        oss=SimpleNamespace(LDE=lens_data, update_status=lambda: ""),
    )

    def attempt(step, function):
        try:
            return function()
        except Exception:  # noqa: BLE001
            run.failed.append(step)
            return None

    def load():
        gap.Thickness, lens_data.StopSurface, run.integral = 97.7, 1, "Auto"
        return {"aperture_type": "ObjectSpaceNA", "aperture_value": 0.03}

    def read_system(run):
        value = 0.05 if moves_aperture and lens_data.StopSurface != 1 else 0.03
        return {
            "aperture_type": "ObjectSpaceNA",
            "aperture_value": value,
            "huygens_integral": run.integral,
        }

    def ask(run, relative, analysis, values):
        run.asked.append((relative, gap.Thickness, run.integral, lens_data.StopSurface, values))

    def hold(run, setting):
        run.integral = {"Auto": "Auto", "ForcePlanar": "Planar"}[setting]

    run.attempt = attempt
    run.write_json = lambda relative, content: run.written.update({relative: content})
    monkeypatch.setattr(zemax_huygens_defocus, "run_analysis", ask)
    monkeypatch.setattr(zemax_huygens_defocus, "require_okay", lambda run, step: None)
    monkeypatch.setattr(zemax_huygens_defocus, "hold_huygens_integral", hold)
    monkeypatch.setattr(
        zemax_huygens_defocus,
        "move_stop",
        lambda run, surface: setattr(lens_data, "StopSurface", surface),
    )
    zemax_huygens_defocus.do_huygens_defocus(run, load, read_system)
    return run


def test_the_step_is_added_to_the_run_and_leaves_the_design_current():
    assert HUYGENS_DEFOCUS in zemax_settings.ADDED_STEPS
    assert HUYGENS_DEFOCUS in planned_systems(design_settings())
    assert zemax_settings.pending_reason(find_design(DESIGN)) is None


def test_every_variant_is_asked_for_at_every_distance_from_the_file_afresh(monkeypatch):
    run = fake_run(design_settings(), monkeypatch)
    assert not run.failed
    asked = {relative: rest for relative, *rest in run.asked}
    assert len(asked) == 12
    wanted = {"auto": ("Auto", 1), "planar": ("Planar", 1), "stop_on_lens": ("Auto", 3)}
    for variant, (integral, stop) in wanted.items():
        for defocus_mm in (0, 1, -1, 2):
            relative = f"huygens_defocus/{variant}/defocus_{defocus_mm:+d}_mm"
            distance, held, stop_surface, values = asked[relative]
            assert distance == pytest.approx(97.7 + defocus_mm)
            assert (held, stop_surface) == (integral, stop)
            assert values["PupilSampleSize"] == "S_256x256" and values["ImageDelta"] == 0.5
    record = run.written["huygens_defocus/huygens_defocus_run.json"]
    assert record["failed"] == []
    assert record["variants"]["stop_on_lens"]["stop_surface"] == 3


def test_a_stop_that_changes_the_aperture_stops_that_variant_only(monkeypatch):
    run = fake_run(design_settings(), monkeypatch, moves_aperture=True)
    assert run.failed == ["huygens_defocus stop_on_lens"]
    assert len(run.asked) == 8


@pytest.mark.parametrize(
    "variant", [{"huygens_integral": "Planar"}, {"stop_surface": 0}, {"stop": 3}]
)
def test_a_variant_that_is_not_known_is_refused(variant):
    plan = {**design_settings()[HUYGENS_DEFOCUS], "variants": {"odd": variant}}
    with pytest.raises(SystemExit, match="huygens_"):
        huygens_defocus_plan({HUYGENS_DEFOCUS: plan})


def test_the_check_asks_for_the_distances_and_variants_of_the_settings():
    plan = design_settings()[HUYGENS_DEFOCUS]
    assert set(plan["variants"]) == set(PREDICTED)
    assert all(list(each) == plan["defocus_mm"] for each in PREDICTED.values())


def test_the_old_values_fail_the_check_and_the_predicted_ones_pass():
    ours = {0: 0.9595, 1: 0.2599, -1: 0.0827, 2: 0.0402}  # RayCrafter at the pin bf6feb80
    passed = [row[-1] for row in verdicts(PREDICTED, ours)]
    assert passed == [True] * 8 + [None] * 4
    as_before = {variant: PREDICTED["auto"] for variant in PREDICTED}
    failed = [row[:2] for row in verdicts(as_before, ours) if row[-1] is False]
    assert ("stop_on_lens", 1) in failed and ("planar", -1) in failed


def test_nothing_is_judged_before_the_run(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(huygens_defocus_check, "FOLDER", tmp_path)
    assert huygens_defocus_check.main() == 1
    assert "has not written" in capsys.readouterr().out
