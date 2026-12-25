"""Retired comparisons (``progress/retired.json``, ``evaluation_tools/retired.py``): a case taken
out because it means nothing is gone at every date, so its removal makes no step in the charts
(Rob, 2026-12-23; evaluation #225, WP3c)."""

from __future__ import annotations

import json

import pytest

from evaluation_tools import retired
from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.pages.comparison import tally_counts
from evaluation_tools.pages.zemax_run_raycrafter import raycrafter_diffraction_rows

OAP = "from_zemax/thorlabs_oap_MPD129-G01"


def write_list(root, *entries):
    (root / "progress").mkdir(exist_ok=True)
    (root / retired.RETIRED).write_text(json.dumps({"retired": list(entries)}), encoding="utf-8")


def entry(design, fields, quantities="all"):
    return {
        "design": design,
        "fields": fields,
        "quantities": quantities,
        "kind": "a",
        "reason": "Not realistic use.",
        "date": "2026-12-23",
    }


def design_dir(root, key):
    folder = root / "designs" / key
    folder.mkdir(parents=True)
    return folder


def field(angle_deg, mtf_difference, strehl=None):
    """One field of a design made in Zemax, as ``compare_raycrafter`` writes it."""
    found = {
        "field_deg": angle_deg,
        "mtf_worst_difference": {"tangential": mtf_difference, "sagittal": mtf_difference},
        "pupil_mapping_residual": 0.0,
        "pupil_density_spread": 0.0,
    }
    if strehl is not None:
        found["strehl"] = {"zemax": strehl, "raycrafter": strehl}
    return found


def test_a_retired_field_goes_with_its_figures_angles_and_psf_section(tmp_path):
    write_list(tmp_path, entry(OAP, ["1 deg"]))
    folder = design_dir(tmp_path, OAP)
    results = {
        "figs": {"mtf_field_1": "a.png", "mtf_field_2": "b.png", "mtf_field_3": "c.png", "x": "x"},
        "own_fields": {
            "fields": [field(0.0, 0.01), field(1.0, 0.5), field(0.012, 0.02)],
            "field_angle_deg": {"zemax": [0.0, 1.0, 0.012], "raycrafter": [0.0, 1.0, 0.012]},
            "psf_sections": [{"field": "0°"}, {"field": "1°"}, {"field": "0.012°"}],
        },
    }

    kept = retired.without_retired(results, folder, tmp_path)

    assert [f["field_deg"] for f in kept["own_fields"]["fields"]] == [0.0, 0.012]
    assert kept["own_fields"]["field_angle_deg"]["zemax"] == [0.0, 0.012]
    assert [s["field"] for s in kept["own_fields"]["psf_sections"]] == ["0°", "0.012°"]
    assert kept["figs"] == {"mtf_field_1": "a.png", "mtf_field_2": "c.png", "x": "x"}
    assert len(results["own_fields"]["fields"]) == 3  # the file read is not changed


def test_another_design_is_untouched(tmp_path):
    write_list(tmp_path, entry(OAP, ["1 deg"]))
    results = {"own_fields": {"fields": [field(1.0, 0.5)]}}
    other = design_dir(tmp_path, "from_zemax/another")
    assert retired.without_retired(results, other, tmp_path) is results


def test_removing_a_case_makes_no_step_in_the_history(tmp_path):
    # Before the change the result files hold 0 and 1 deg, 1 deg failing; after it, 0 deg only.
    # Scored with today's list, both give the same counts: the chart has no step there.
    write_list(tmp_path, entry(OAP, ["1 deg"]))
    folder = design_dir(tmp_path, OAP)
    before = {"own_fields": {"fields": [field(0.0, 0.0001, 1.0), field(1.0, 0.5, 0.0)]}}
    after = {"own_fields": {"fields": [field(0.0, 0.0001, 1.0)]}}

    def counts(results):
        fields = retired.without_retired(results, folder, tmp_path)["own_fields"]["fields"]
        return tally_counts(raycrafter_diffraction_rows(fields, "deg"))

    unretired = tally_counts(raycrafter_diffraction_rows(before["own_fields"]["fields"], "deg"))
    assert unretired["fail"] > 0  # the absurd field failed before it was retired
    assert counts(before) == counts(after)
    assert counts(before)["fail"] == 0


def test_only_the_diffraction_numbers_of_a_kept_field_go(tmp_path):
    key = "from_raycrafter/cylinder"
    write_list(tmp_path, entry(key, ["1 deg"], retired.DIFFRACTION))
    folder = design_dir(tmp_path, key)
    one = {
        "field": 1.0,
        "rms_spot_mm": {"zemax": 1.0, "raycrafter": 1.0},
        "strehl": {"declined": "too aberrated"},
        "mtf": {"tangential": 0.1, "geometric": {"tangential": 0.0}},
        "all_wavelengths_mtf": {"not_run": "Zemax was not asked"},
        "geometric_mtf_worst_difference": {"tangential": 0.01},
    }
    results = {"field_unit": "deg", "fields": [{**one, "field": 0.0}, one]}

    kept = retired.without_retired(results, folder, tmp_path)["fields"]

    assert kept[0] == {**one, "field": 0.0}
    assert set(kept[1]["strehl"]) == {"not_run"}  # a design made in RayCrafter reads them
    assert set(kept[1]["mtf"]) == {"not_run"}
    assert kept[1]["rms_spot_mm"] == one["rms_spot_mm"]
    assert kept[1]["geometric_mtf_worst_difference"] == {"tangential": 0.01}


@pytest.mark.parametrize("name", ["1 deg", "1°", "1.0 deg", "1e0 deg"])
def test_field_names_are_read_as_numbers(name):
    assert retired.same_field(1.0, [name])
    assert not retired.same_field(0.012, [name])


def test_the_committed_list_names_real_designs_and_fields():
    entries = retired.entries()
    assert entries, "progress/retired.json is empty"
    for case in entries:
        folder = REPO_ROOT / "designs" / case["design"]
        if case["quantities"] == retired.TOOL:  # a whole tool, on every design of a kind
            assert case["design"] in ("from_zemax", "from_raycrafter", "blackbox"), case["design"]
            assert case["tools"] and "fields" not in case and case["kind"] in ("a", "b")
            assert len(case["reason"]) <= 300, case["design"]
            continue
        assert (folder / "design.json").exists(), case["design"]
        assert case["quantities"] in (retired.ALL, retired.DIFFRACTION, retired.ROWS)
        assert case["kind"] in ("a", "b")
        assert len(case["reason"]) <= 300, case["design"]  # it is shown on the page
        if case["quantities"] == retired.ROWS:
            assert case["rows"] and "fields" not in case, case["design"]
            continue
        if "zmx_sha256" in case:  # a whole export, set aside in superseded/ when it was replaced
            assert "fields" not in case, case["design"]
            records = list(folder.glob("superseded/*/zmx_export.json"))
            assert any(
                json.loads(path.read_text(encoding="utf-8"))["zmx_sha256"] == case["zmx_sha256"]
                for path in records
            ), f"{case['design']}: no superseded export {case['zmx_sha256'][:8]}"
            continue
        if retired.INSERTED in case:  # a whole run of a black box, now or later in superseded/
            assert "fields" not in case, case["design"]
            runs = list(folder.glob("Zemax_reference_output/run.json"))
            # make_zemax_reference.py moves a replaced run, folder and all, to
            # superseded/<date>_settings_changed/Zemax_reference_output/
            runs += list(folder.glob("superseded/*/run.json"))
            runs += list(folder.glob("superseded/*/Zemax_reference_output/run.json"))
            assert any(
                retired.inserted_surfaces_sha256(
                    json.loads(path.read_text(encoding="utf-8")).get("settings") or {}
                )
                == case[retired.INSERTED]
                for path in runs
            ), f"{case['design']}: no Zemax run with the lenses {case[retired.INSERTED][:8]}"
            continue
        if retired.REPLACED_GLASS in case:  # a whole run of a black box with a stand-in glass
            assert "fields" not in case, case["design"]
            runs = list(folder.glob("Zemax_reference_output/run.json"))
            runs += list(folder.glob("superseded/*/run.json"))
            runs += list(folder.glob("superseded/*/Zemax_reference_output/run.json"))
            assert any(
                retired.replaced_glass_sha256(
                    json.loads(path.read_text(encoding="utf-8")).get("settings") or {}
                )
                == case[retired.REPLACED_GLASS]
                for path in runs
            ), f"{case['design']}: no Zemax run with the glass {case[retired.REPLACED_GLASS][:8]}"
            continue
        for name in case["fields"]:
            value = retired.field_number(name)
            unit = name.split()[-1]
            found = [
                path
                # in Zemax's run, or in one moved to superseded/ by a later run
                for path in folder.rglob(f"field_*_{unit}")
                if retired.same_field(value, [path.name.split("_")[1].replace("p", ".")])
            ]
            assert found, f"{case['design']}: no Zemax field {name}"


def test_the_oaps_whole_retired_field_is_named_for_their_header():
    assert retired.whole_fields("from_zemax/thorlabs_oap_MPD129-G01") == ["1 deg"]
    assert retired.whole_fields("from_raycrafter/cylinder_pcx") == []  # diffraction only


def rows_entry(design, words):
    return {
        "design": design,
        "rows": words,
        "quantities": retired.ROWS,
        "kind": "a",
        "reason": "A collector forms no image.",
        "date": "2026-12-23",
    }


def verdict(label, result):
    return {"label": label, "result": result}


def test_retired_rows_go_by_a_word_of_their_title_for_both_tools(tmp_path):
    key = "from_zemax/collector"
    write_list(tmp_path, rows_entry(key, ["wavefront", "MTF"]))
    folder = design_dir(tmp_path, key)
    words = retired.retired_row_words(folder, tmp_path)
    rows = [
        verdict("Wavefront against Zemax's Wavefront Map, node by node, every field", "fail"),
        verdict("MTF, tangential and sagittal, every field", "partial"),
        verdict("Rays at the image, ray by ray", "match"),
    ]
    assert [row["label"] for row in retired.without_retired_rows(rows, words)] == [
        "Rays at the image, ray by ray"
    ]
    other = design_dir(tmp_path, "from_zemax/another")
    assert retired.without_retired_rows(rows, retired.retired_row_words(other, tmp_path)) == rows


def test_retiring_rows_makes_no_step_in_the_history(tmp_path):
    # Before: the file had a wavefront row (failing at first, then matching); after: it is gone.
    key = "from_zemax/collector"
    write_list(tmp_path, rows_entry(key, ["wavefront"]))
    words = retired.retired_row_words(design_dir(tmp_path, key), tmp_path)
    rays = verdict("Rays at the image, ray by ray", "match")
    history = [
        [rays, verdict("Wavefront against Zemax's Wavefront Map, node by node", "fail")],
        [rays, verdict("Wavefront against Zemax's Wavefront Map, node by node", "match")],
        [rays],  # the date the rows were retired: no such row any more
    ]
    scored = [tally_counts(retired.without_retired_rows(rows, words)) for rows in history]
    assert scored[0] == scored[1] == scored[2]


def test_a_retired_export_is_not_scored_at_any_date(tmp_path):
    # A design made in RayCrafter whose export was replaced: its old comparison, read again at
    # any past date, gives no counts, as if Zemax had not been run; the new export is scored.
    key = "from_raycrafter/plate"
    write_list(
        tmp_path,
        {
            "design": key,
            "zmx_sha256": "old",
            "quantities": "all",
            "kind": "a",
            "reason": "Not realistic use.",
            "date": "2026-12-23",
        },
    )
    folder = design_dir(tmp_path, key)
    assert retired.export_retired({"zmx_sha256": "old"}, folder, tmp_path)
    assert retired.export_retired({"zmx_sha256": "new"}, folder, tmp_path) is None
    assert retired.export_retired({}, folder, tmp_path) is None
    # field entries are not touched by an export's entry
    results = {"zmx_sha256": "old", "fields": [{"field": 0.0, "strehl": {"zemax": 0.001}}]}
    assert retired.without_retired(results, folder, tmp_path) is results


def test_the_old_plate_in_water_is_retired_and_the_new_one_is_not():
    folder = REPO_ROOT / "designs" / "from_raycrafter" / "plate_tilt_in_water"
    old = (
        folder
        / "superseded"
        / "5f368290_4285ed8b"
        / "raycrafter_analysis"
        / "zemax_comparison.json"
    )
    assert retired.export_retired(json.loads(old.read_text(encoding="utf-8")), folder)
    record = json.loads((folder / "zmx_export.json").read_text(encoding="utf-8"))
    assert retired.export_retired({"zmx_sha256": record["zmx_sha256"]}, folder) is None


def test_the_collectors_wavefront_rows_are_retired():
    folder = REPO_ROOT / "designs" / "from_zemax" / "twinkle_collection"
    words = retired.retired_row_words(folder)
    kept = retired.without_retired_rows(
        [
            verdict("Wavefront against Zemax's Wavefront Map, node by node, every field", "match"),
            verdict("Footprint on the detector, every field", "match"),
            verdict("Share of the light that gets through", "match"),
        ],
        words,
    )
    assert [row["label"] for row in kept] == [
        "Footprint on the detector, every field",
        "Share of the light that gets through",
    ]


def test_a_whole_field_the_current_run_no_longer_has_is_not_explained_on_the_page(tmp_path):
    # The OAPs' 1 deg field is retired at every date; once Zemax's run is of 0, 0.006 and
    # 0.012 deg, today's page has nothing of it to explain (the charts still leave it out).
    folder = design_dir(tmp_path, OAP)
    gone, kept = entry(OAP, ["1 deg"]), entry(OAP, ["1 deg"], retired.DIFFRACTION)
    assert retired.fields_run(folder) is None
    assert retired.still_in_the_run(gone, folder)  # no run: say so
    for name in ("field_+0_deg", "field_+0p006_deg", "field_+0p012_deg"):
        (folder / "Zemax_reference_output" / "own_fields" / name).mkdir(parents=True)
    assert retired.fields_run(folder) == pytest.approx([0.0, 0.006, 0.012])
    assert not retired.still_in_the_run(gone, folder)
    assert retired.still_in_the_run(kept, folder)  # only its diffraction numbers go
    (folder / "Zemax_reference_output" / "own_fields" / "field_+1_deg").mkdir()
    assert retired.still_in_the_run(gone, folder)


def test_the_oaps_pages_no_longer_explain_the_1_degree_field():
    for name in ("thorlabs_oap_MPD129-G01", "thorlabs_oap_MPD269-G01"):
        assert retired.note_html(REPO_ROOT / "designs" / "from_zemax" / name) == ""


def write_run(folder, lenses):
    """A black box's ``Zemax_reference_output/run.json``, made with ``lenses`` inserted."""
    output = folder / "Zemax_reference_output"
    output.mkdir(parents=True, exist_ok=True)
    settings = {"inserted_surfaces": {"after_surface": 4, "thickness_mm": 1.0, "surfaces": lenses}}
    (output / "run.json").write_text(json.dumps({"settings": settings}), encoding="utf-8")
    return retired.inserted_surfaces_sha256(settings)


def test_a_retired_run_of_a_black_box_in_a_system_is_not_scored_at_any_date(tmp_path, monkeypatch):
    # LSM54-850-in-system's focusing lens was replaced: the run made with the old lens, read
    # again at any past date, gives no counts (no step in the history); a run of the new lens
    # is scored. The design is listed as waiting for Zemax.
    from evaluation_tools import progress
    from evaluation_tools.designs import BLACKBOX
    from evaluation_tools.pages import landing

    key = "blackbox/box-in-system"
    folder = design_dir(tmp_path, key)
    design = {"name": "box-in-system", "title": "A box in a system", "summary": "Lenses."}
    (folder / "design.json").write_text(json.dumps(design), encoding="utf-8")
    old_lens = [{"comment": "focusing lens (old)", "radius_mm": 51.8, "thickness_mm": 64.4}]
    new_lens = [{"comment": "focusing lens (new)", "radius_mm": 112.2, "thickness_mm": 144.9}]
    old_sha256 = write_run(folder, old_lens)
    case = {
        "design": key,
        retired.INSERTED: old_sha256,
        "quantities": "all",
        "kind": "a",
        "reason": "Not realistic use.",
        "date": "2026-12-23",
    }
    write_list(tmp_path, case)
    assert retired.run_retired(folder, tmp_path) == case
    assert retired.still_in_the_run(case, folder) is False  # REPO_ROOT's list does not name it

    monkeypatch.setattr(retired, "entries", lambda root=REPO_ROOT: [case])
    from evaluation_tools.pages import blackbox_page

    entry = blackbox_page.build_design(folder, write=False) | {"kind": BLACKBOX}
    assert "counts" not in entry and "raycrafter_counts" not in entry
    assert "Awaiting a Zemax run of the changed system." in landing.glance_row_html(entry)
    assert progress.score(folder) == {}  # left out of the chart at every date: no step
    assert retired.still_in_the_run(case, folder)  # the page would explain it

    write_run(folder, new_lens)
    assert retired.run_retired(folder) is None
    assert not retired.still_in_the_run(case, folder)
    (folder / "Zemax_reference_output" / "run.json").unlink()
    assert retired.run_retired(folder) is None  # no run at all


def test_the_new_lenses_of_lsm54_850_in_system_are_not_retired():
    folder = REPO_ROOT / "designs" / "blackbox" / "LSM54-850-in-system"
    settings = json.loads((folder / "zemax_analyses.json").read_text(encoding="utf-8"))
    now = retired.inserted_surfaces_sha256(settings)
    gone = [case.get(retired.INSERTED) for case in retired.for_design(folder)]
    assert gone and now not in gone
    assert "AC508-150-B" in json.dumps(settings["inserted_surfaces"])
    design = json.loads((folder / "design.json").read_text(encoding="utf-8"))
    assert [lens["part_number"] for lens in design["raycrafter_lenses"]][-1] == "AC508-150-B"


def test_the_surrogate_in_optiland_is_retired_on_every_black_box_at_every_date(
    tmp_path, monkeypatch
):
    # WP3f: Optiland cannot read a vendor's black box. A black box's results, of any date, give
    # RayCrafter's counts only, so the charts have no surrogate line and no step where it went;
    # a design made in Zemax keeps Optiland.
    from evaluation_tools import progress
    from evaluation_tools.pages import blackbox_page

    case = {
        "design": "blackbox",
        "tools": ["surrogate"],
        "quantities": retired.TOOL,
        "kind": "a",
        "reason": "Optiland cannot read a vendor's black box.",
        "date": "2026-12-23",
    }
    write_list(tmp_path, case)
    box = design_dir(tmp_path, "blackbox/box")
    assert retired.tool_retired(box, "surrogate", tmp_path) == case
    assert retired.tool_retired(box, "raycrafter", tmp_path) is None
    assert retired.tool_retired(design_dir(tmp_path, OAP), "surrogate", tmp_path) is None
    assert retired.note_html(box) == ""  # said in the page's own Optiland section instead

    calls = []

    def build(design_dir, **options):
        calls.append(options["optiland_not_compared"])
        counts = {"match": 1, "partial": 0, "fail": 0}
        run = {"raycrafter_counts": counts, "raycrafter_rows": []}
        if not options["optiland_not_compared"]:
            run |= {"counts": counts, "rows": []}
        return run

    monkeypatch.setattr(retired, "entries", lambda root=REPO_ROOT: [case])
    monkeypatch.setattr(blackbox_page.zemax_run_page, "build", build)
    (box / "design.json").write_text(json.dumps({"name": "box", "title": "Box"}), "utf-8")
    for folder in ("optiland_analysis", "raycrafter_analysis"):
        (box / folder).mkdir()
    (box / "optiland_analysis" / "zemax_comparison.json").write_text(
        json.dumps({"surrogate": {}}), "utf-8"
    )
    monkeypatch.setattr(blackbox_page, "surrogate_intro", lambda comparison: "")
    monkeypatch.setattr(blackbox_page, "raycrafter_intro", lambda comparison: "")
    (box / "raycrafter_analysis" / "zemax_comparison.json").write_text("{}", "utf-8")
    assert progress.score(box) == {"raycrafter": [1, 0, 0, 0, 0]}
    assert calls == [blackbox_page.OPTILAND_NOT_COMPARED]


def test_the_committed_list_retires_the_surrogate_on_every_black_box():
    for name in ("Cousa", "LSM04-BB", "LSM54-850", "SL50-2P2"):
        folder = REPO_ROOT / "designs" / "blackbox" / name
        assert retired.tool_retired(folder, "surrogate")
    assert (
        retired.tool_retired(REPO_ROOT / "designs" / "from_zemax" / "SMOD4.5", "surrogate") is None
    )


def test_a_black_box_page_has_no_optiland_rows_or_counts():
    from evaluation_tools.pages import blackbox_page

    folder = REPO_ROOT / "designs" / "blackbox" / "LSM04-BB"
    entry = blackbox_page.build_design(folder, write=False)
    assert "counts" not in entry and "rows" not in entry
    assert entry["raycrafter_counts"]["match"] > 0
    run = blackbox_page.zemax_run_page.build(
        folder,
        tolerance_overrides=blackbox_page.tolerances.SURROGATE,
        raycrafter_first=True,
        optiland_not_compared=blackbox_page.OPTILAND_NOT_COMPARED,
    )
    assert "counts" not in run and "Optiland" not in run["not_matching"]
    assert blackbox_page.OPTILAND_NOT_COMPARED in run["html"]
    assert "Optiland against Zemax" not in run["html"]
    assert "<th>Optiland</th>" not in run["html"]  # the side-by-side table: RayCrafter alone


def write_glass_run(folder, glass):
    """A black box's ``Zemax_reference_output/run.json``, made with the stand-in ``glass``."""
    output = folder / "Zemax_reference_output"
    output.mkdir(parents=True, exist_ok=True)
    plan = {"from": "SEAWATER", "surfaces": [5, 6, 7], "to": "water", "reason": "one medium"}
    settings = {"replaced_glass": plan | glass}
    (output / "run.json").write_text(json.dumps({"settings": settings}), encoding="utf-8")
    return retired.replaced_glass_sha256(settings)


def test_a_run_made_with_a_stand_in_glass_since_refitted_is_not_scored_at_any_date(
    tmp_path, monkeypatch
):
    # Cousa's water (evaluation #272): the run made with the glass that missed RayCrafter's water
    # by 7e-6 gives no counts, at any date; the design waits for a run with the refitted glass.
    from evaluation_tools import progress
    from evaluation_tools.designs import BLACKBOX
    from evaluation_tools.pages import blackbox_page, landing

    key = "blackbox/box-in-water"
    folder = design_dir(tmp_path, key)
    design = {"name": "box-in-water", "title": "A box in water", "summary": "Water."}
    (folder / "design.json").write_text(json.dumps(design), encoding="utf-8")
    old_glass = {"nd": 1.333662, "vd": 64.31, "dpgf": -0.19}
    new_glass = {"nd": 1.333752, "vd": 68.75, "dpgf": -0.24}
    old_sha256 = write_glass_run(folder, old_glass)
    case = {
        "design": key,
        retired.REPLACED_GLASS: old_sha256,
        "quantities": "all",
        "kind": "a",
        "reason": "The glass missed the water.",
        "date": "2026-12-24",
    }
    write_list(tmp_path, case)
    assert retired.run_retired(folder, tmp_path) == case

    monkeypatch.setattr(retired, "entries", lambda root=REPO_ROOT: [case])
    entry = blackbox_page.build_design(folder, write=False) | {"kind": BLACKBOX}
    assert "raycrafter_counts" not in entry
    assert "Awaiting a Zemax run of the changed system." in landing.glance_row_html(entry)
    assert progress.score(folder) == {}
    assert retired.still_in_the_run(case, folder)

    # the words of the plan are not in the hash; only the glass Zemax traced is
    assert write_glass_run(folder, old_glass | {"nd": 1.333662}) == old_sha256
    write_glass_run(folder, new_glass)
    assert retired.run_retired(folder) is None
    assert not retired.still_in_the_run(case, folder)


def test_the_refitted_water_of_the_cousa_designs_is_not_retired_and_is_raycrafters():
    from raycrafter.core.zmx_media import model_glass_for

    nd, vd, dpgf = model_glass_for("water", [0.91, 0.92, 0.93])
    for name in ("Cousa", "Cousa_wide_field"):
        folder = REPO_ROOT / "designs" / "blackbox" / name
        settings = json.loads((folder / "zemax_analyses.json").read_text(encoding="utf-8"))
        glass = settings["replaced_glass"]
        # The fit differs in its last digits between macOS, Linux and Windows.
        fitted = pytest.approx((nd, vd, dpgf), rel=1e-9)
        assert (glass["nd"], glass["vd"], glass["dpgf"]) == fitted, name
        gone = [case.get(retired.REPLACED_GLASS) for case in retired.for_design(folder)]
        assert retired.replaced_glass_sha256(settings) not in gone
