"""The builds of the tolerancing comparison's stage B (raycrafter #257): the files written, and the
comparison of them, with a plain numpy ray trace (``plain_zmx_trace``) in place of Zemax."""

import csv
import json
import re
import shutil
from pathlib import Path

import numpy as np
import pytest
from plain_zmx_trace import PlainTrace, minimax

from evaluation_tools.from_raycrafter import tolerancing_builds as B
from evaluation_tools.from_raycrafter import tolerancing_designs as stage_a
from evaluation_tools.from_raycrafter.build_files import with_build
from evaluation_tools.from_zemax import zemax_settings, zemax_tolerancing
from evaluation_tools.note_length import MAX_VISIBLE_CHARACTERS
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import summary_of
from evaluation_tools.pages.tolerancing_builds_section import (
    CHIEF_RAYS,
    CHIEF_RAYS_SOURCE,
    SHIM,
    _source_misplaced,
    builds_rows,
)

SEND_BACK = B.BY_NAME[B.SEND_BACK]
SCAN_LENS_D = B.BY_NAME[B.SCAN_LENS_D]
# A few files of each, as every one takes a second: single errors about x and y met on both
# passes, the mirror, everything at once; the Monte Carlo, and one shimmed build's three.
CHOSEN = {
    B.SEND_BACK: ("lens1_wedge_x", "lens2_tilt_x", "mirror_tilt_y", "all_together"),
    B.SCAN_LENS_D: (
        "monte_carlo_001",
        "monte_carlo_035",
        "shim_whole_build_less",
        "shim_whole_build_at",
        "shim_whole_build_more",
    ),
}

# Zemax's working f-number of each design, for the Airy radius and the depth of focus
CONDITIONS = {
    B.SEND_BACK: tolerances.usable_conditions(0.588, 37.0),
    B.SCAN_LENS_D: tolerances.usable_conditions(0.92, 13.6),
}


def _entries(design) -> list[dict]:
    return json.loads((design.folder / B.ERRORS_FILE).read_text(encoding="utf-8"))


def _plan(design) -> dict:
    text = (design.folder / stage_a.SETTINGS_FILE).read_text(encoding="utf-8")
    return json.loads(text)[B.FOLDER]


def glass_indices(state) -> dict[str, float]:
    """Each glass's index at the design's wavelength, by its name in the export."""
    from raycrafter.core.optic_builder import build_optic

    wavelength_um = state.fields[0].wavelength_nm / 1000.0
    materials = [surface.material_post for surface in build_optic(state).surfaces.surfaces]
    return {
        material.name: float(np.ravel(material.n(wavelength_um))[0])
        for material in materials
        if getattr(material, "name", None)
    }


def _own_fields(text: str) -> list[tuple[float, float]]:
    """The fields of the file itself, over which Zemax's Quick Focus takes its mean."""
    count = int(re.search(r"(?m)^FTYP \S+ \S+ (\d+)", text)[1])
    listed = [re.search(rf"(?m)^{name} (.+)", text)[1].split()[:count] for name in ("XFLN", "YFLN")]
    return [(float(x), float(y)) for x, y in zip(*listed, strict=True)]


def plain_zemax_output(design, output: Path, files: list[str]) -> None:
    """The tables of Zemax's step for ``files``, made by the plain trace: Quick Focus (the least
    mean variance of the file's own fields), the chief rays there, and the RMS wavefront of each
    field through focus about it."""
    plan, state = _plan(design), stage_a.design_state(design)
    indices, wavelength_mm = glass_indices(state), state.fields[0].wavelength_nm / 1e6
    direction, steps = B.light_direction(design), round(plan["scan_reach_mm"] / design.scan_step_mm)
    foci, chiefs, scan = [], [], []
    for name in files:
        text = (design.folder / name).read_text(encoding="utf-8")
        trace = PlainTrace(text, indices, wavelength_mm)
        own = _own_fields(text)
        reach = np.linspace(-5.0, 5.0, 11)
        own_rms = [trace.rms_through_focus(x, y) for x, y in own]
        mean = np.polyfit(reach, [np.mean([rms(z) ** 2 for rms in own_rms]) for z in reach], 2)
        after_mm = -mean[1] / (2.0 * mean[0])
        largest = trace.chief_mm(*max(own, key=lambda field: np.hypot(*field)), after_mm)
        foci.append(
            {
                "file": name,
                "thickness_before_mm": 100.0 * direction,
                "thickness_after_mm": 100.0 * direction + after_mm,
                "largest_own_field_chief_x_mm": largest[0],
                "largest_own_field_chief_y_mm": largest[1],
            }
        )
        for field, (x_deg, y_deg) in enumerate(plan["fields_deg"], start=1):
            x_mm, y_mm = trace.chief_mm(x_deg, y_deg, after_mm)
            chiefs.append({"file": name, "field": field, "chief_x_mm": x_mm, "chief_y_mm": y_mm})
            rms = trace.rms_through_focus(x_deg, y_deg)
            for step in range(-steps, steps + 1):
                moved_mm = after_mm + step * design.scan_step_mm
                scan.append(
                    {
                        "file": name,
                        "field": field,
                        "moved_mm": moved_mm,
                        "rms_wavefront_centroid_waves": rms(moved_mm),
                    }
                )
    output.mkdir(parents=True)
    for name, table in (
        ("wavefront_through_focus.csv", scan),
        ("quick_focus.csv", foci),
        ("chief_rays.csv", chiefs),
    ):
        with (output / name).open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(table[0]))
            writer.writeheader()
            writer.writerows(table)


def _copy(design, destination: Path, chosen: tuple[str, ...]) -> Path:
    """The design's folder with only the ``chosen`` files of the step; its path."""
    folder = destination / design.name
    shutil.copytree(
        design.folder,
        folder,
        ignore=lambda _where, names: [
            name for name in names if "reference_output" in name or name == "superseded"
        ],
    )
    entries = [
        each for each in _entries(design) if Path(each["file"]).stem in (*chosen, design.name)
    ]
    stage_a.write_json(folder / B.ERRORS_FILE, entries)
    return folder


def _rows(design) -> list[dict]:
    """The page's rows, on the limits of the design's own beam as the page sets them."""
    with tolerances.working_conditions(CONDITIONS[design.name]):
        return builds_rows(B.compare(design))


@pytest.fixture(params=[SEND_BACK, SCAN_LENS_D], ids=lambda design: design.name)
def copied(request, tmp_path, monkeypatch):
    design = request.param
    folder = _copy(design, tmp_path / "copy", CHOSEN[design.name])
    monkeypatch.setattr(stage_a, "FROM_RAYCRAFTER", tmp_path / "copy")
    return design, folder


def test_an_independent_trace_in_place_of_zemax_matches_on_every_row(copied) -> None:
    design, folder = copied
    (row,) = _rows(design)
    assert row["result"] is None and "has not been run" in row["note"]

    files = [entry["file"] for entry in _entries(design)]
    plain_zemax_output(design, folder / B.OUTPUT, files)
    rows = _rows(design)

    # A tilted source turns as one body in RayCrafter too: before its commit 5d3d185d this row was
    # a Partial on scan lens D, 2.4e-3 mm off
    source = [each for each in B.compare(design)["files"] if each["source_misplaced"]]
    assert source and max(each["chief_ray_difference_mm"] for each in source) < 1e-6
    assert all(len(summary_of(row["note"])) <= MAX_VISIBLE_CHARACTERS for row in rows)
    results = {row["label"]: row["result"] for row in rows}
    assert set(results.values()) == {"match"}, results
    assert {CHIEF_RAYS, CHIEF_RAYS_SOURCE} <= set(results)
    assert any(row["label"].startswith(SHIM) for row in rows) == (design is SCAN_LENS_D)


def test_a_result_from_before_the_source_turned_as_one_body_still_scores() -> None:
    """The progress chart scores the results of older commits with today's rows: a missing key
    would leave their designs out of it."""
    assert _source_misplaced({"chief_ray_difference_source_as_one_body_mm": 1e-9})
    assert not _source_misplaced({"chief_ray_difference_mm": 1e-9})
    assert not _source_misplaced({"source_misplaced": False})


def test_a_tilt_of_the_wrong_sign_fails_on_the_chief_rays(tmp_path, monkeypatch) -> None:
    folder = _copy(SEND_BACK, tmp_path, ("lens2_tilt_x",))
    monkeypatch.setattr(stage_a, "FROM_RAYCRAFTER", tmp_path)
    state = stage_a.design_state(SEND_BACK)
    wrong = with_build(
        B.own_text(SEND_BACK), B.parts_of(SEND_BACK, state), {1: {"tilt_x_deg": -0.5}}
    )
    (folder / B.FOLDER / "lens2_tilt_x.zmx").write_text(wrong, encoding="utf-8")

    plain_zemax_output(SEND_BACK, folder / B.OUTPUT, [e["file"] for e in _entries(SEND_BACK)])
    rows = {row["label"]: row for row in _rows(SEND_BACK)}

    assert rows[CHIEF_RAYS]["result"] != "match"
    assert "lens2_tilt_x" in rows[CHIEF_RAYS]["note"]


def test_a_file_zemax_gave_nothing_for_is_a_fail_and_the_others_are_compared(
    tmp_path, monkeypatch
) -> None:
    folder = _copy(SEND_BACK, tmp_path, ("lens2_tilt_x", "mirror_tilt_y"))
    monkeypatch.setattr(stage_a, "FROM_RAYCRAFTER", tmp_path)
    files = [entry["file"] for entry in _entries(SEND_BACK)]
    plain_zemax_output(SEND_BACK, folder / B.OUTPUT, files[:-1])

    failed, *rest = _rows(SEND_BACK)

    assert failed["result"] == "fail" and files[-1] in failed["note"]
    assert rest and all(row["result"] == "match" for row in rest)


def test_nothing_is_written_again_once_zemax_has_run(tmp_path, monkeypatch) -> None:
    folder = _copy(SEND_BACK, tmp_path, ("lens2_tilt_x",))
    monkeypatch.setattr(stage_a, "FROM_RAYCRAFTER", tmp_path)
    before = (folder / B.PREDICTIONS_FILE).read_bytes()
    (folder / B.OUTPUT).mkdir(parents=True)
    with pytest.raises(SystemExit, match="stay as they were run"):
        B.write_builds(SEND_BACK)
    assert (folder / B.PREDICTIONS_FILE).read_bytes() == before


def test_a_run_that_wrote_nothing_is_a_fail(tmp_path, monkeypatch) -> None:
    folder = _copy(SEND_BACK, tmp_path, ("lens2_tilt_x",))
    monkeypatch.setattr(stage_a, "FROM_RAYCRAFTER", tmp_path)
    (folder / B.OUTPUT).mkdir(parents=True)
    (row,) = _rows(SEND_BACK)
    assert row["result"] == "fail"


def _is_number(word: str) -> bool:
    try:
        float(word)
    except ValueError:
        return False
    return True


def _assert_same_file(committed: str, written: str, name: str) -> None:
    """The same words, and the same numbers but for the last digits, which differ from one
    machine's sines and cosines to another's."""
    pairs = list(zip(committed.split(), written.split(), strict=True))
    for ours, theirs in pairs:
        if ours != theirs:
            assert _is_number(ours) and _is_number(theirs), (name, ours, theirs)
            assert float(ours) == pytest.approx(float(theirs), rel=1e-12, abs=1e-10), name


@pytest.mark.parametrize("design", B.DESIGNS, ids=lambda design: design.name)
def test_the_committed_files_and_settings_are_those_written_now(design) -> None:
    state, entries = stage_a.design_state(design), _entries(design)
    assert entries[0] == {"file": f"{design.name}.zmx", "kind": "design", "errors": {}}
    if design is SEND_BACK:
        assert entries == B.build_entries(design, state)
    for relative, text in B.file_texts(design, state, entries).items():
        _assert_same_file((design.folder / relative).read_text(encoding="utf-8"), text, relative)

    plan = _plan(design)
    assert plan["files"] == [entry["file"] for entry in entries]
    written = {path.name for path in (design.folder / B.FOLDER).glob("*.zmx")}
    assert written == {Path(name).name for name in plan["files"][1:]}
    assert np.allclose(
        plan["fields_deg"], stage_a.zemax_fields(state, B.own_text(design)), atol=1e-12
    )
    settings = {B.FOLDER: plan}
    zemax_tolerancing.tolerancing_plan(settings, B.FOLDER)
    assert B.FOLDER in zemax_tolerancing.plan_text(settings, B.FOLDER)
    assert B.FOLDER in zemax_settings.ADDED_STEPS


def test_no_number_is_written_as_numpys_repr() -> None:
    # A Monte Carlo's errors are numpy floats; "np.float64(...)" in a file is not read by Zemax
    errors = {0: {"focal_length_percent": np.float64(1.0), "decentre_x_mm": np.float64(0.1)}}
    state = stage_a.design_state(SEND_BACK)
    assert "np." not in with_build(B.own_text(SEND_BACK), B.parts_of(SEND_BACK, state), errors)


def test_the_builds_are_the_monte_carlos_own() -> None:
    state = stage_a.design_state(SCAN_LENS_D)
    drawn = B.monte_carlo_errors(state, 3)
    frozen = [each for each in _entries(SCAN_LENS_D) if each["kind"] == "monte_carlo"]
    assert len(frozen) == B.MONTE_CARLO_BUILDS
    for ours, entry in zip(drawn, frozen, strict=False):
        assert {k: v for k, v in ours.items() if v} == B.errors_of(entry)


def test_the_best_gap_is_read_off_zemaxs_three_files() -> None:
    builds = [
        {
            "shim": {"build": "one", "gap_change_mm": 0.2, "offset_mm": offset},
            "zemax_least_mean_variance": 1e-4 + 4e-3 * (offset - 0.1) ** 2,
        }
        for offset in (-0.5, 0.0, 0.5)
    ]
    (result,) = B.shim_results(builds)
    assert result["zemax_best_gap_change_mm"] == pytest.approx(0.3)
    assert result["zemax_best_rms_waves"] == pytest.approx(0.01)
    assert result["rms_waves"] == pytest.approx(np.sqrt(1.4e-4))


def test_the_plain_trace_agrees_with_the_paraxial_focus_of_a_plano_convex_lens() -> None:
    # The referee itself, on a lens that can be worked by hand: f = R / (n - 1), the back focus
    # f from the plane side's principal plane at t / n inside it
    radius_mm, index, thickness_mm = 50.0, 1.5, 4.0
    back_focus_mm = radius_mm / (index - 1.0) - thickness_mm / index
    surface = 'SURF {}\n  TYPE STANDARD\n  CURV {} 0 0 0 0 ""\n  DISZ {}\n'
    text = (
        "VERS 1 2 3\nENPD 1\n"
        + surface.format(0, 0.0, "INFINITY")
        + 'SURF 1\n  STOP\n  TYPE STANDARD\n  CURV 0.0 0 0 0 0 ""\n  DISZ 0\n'
        + surface.format(2, 1.0 / radius_mm, thickness_mm)
        + "  GLAS HAND 0 0 1.5 50\n"
        + surface.format(3, 0.0, back_focus_mm)
        + surface.format(4, 0.0, 0)
    )
    trace = PlainTrace(text, {"HAND": index}, 0.0005)
    focus_mm = minimax([trace.rms_through_focus(0.0, 0.0)], 0.0)
    assert abs(focus_mm) < 5e-3  # the marginal ray's own aberration at f/100
    x_mm, y_mm = trace.chief_mm(0.0, 1.0)
    assert (x_mm, y_mm) == pytest.approx((0.0, 100.0 * np.tan(np.radians(1.0))), rel=1e-3)
