"""Tests for comparing RayCrafter's import of a galvo scan with Zemax's configurations."""

from types import SimpleNamespace

from evaluation_tools.from_zemax import compare_raycrafter
from evaluation_tools.pages.zemax_run import authored_galvo_rows


def stub_bench(beam_angles_deg, chief_y_mm):
    """A bench whose beams are given in no particular order, as RayCrafter may list them."""
    return SimpleNamespace(
        fields=[SimpleNamespace(angle_deg=angle) for angle in beam_angles_deg],
        summary=lambda: SimpleNamespace(
            chief_ray_image_mm=[(0.0, y) for y in chief_y_mm],
            rms_spot_radius_um=[abs(y) for y in chief_y_mm],  # a number to tell beams apart
        ),
        psf=lambda index: SimpleNamespace(rms_wavefront_waves=0.05),
    )


def zemax_configurations(monkeypatch, rows):
    monkeypatch.setattr(compare_raycrafter.zemax, "read_table", lambda path: rows)
    monkeypatch.setattr(compare_raycrafter.zemax, "reference_folder", lambda design_dir: design_dir)


def configuration(angle, chief_y_mm):
    return {
        "galvo_angle_deg": angle,
        "chief_x_mm": 0.0,
        "chief_y_mm": chief_y_mm,
        "rms_spot_centroid_mm": abs(chief_y_mm) / 1000,
        "rms_wavefront_centroid_waves": 0.05,
    }


def test_each_galvo_angle_is_paired_with_the_beam_reaching_the_same_place(monkeypatch, tmp_path):
    # Zemax's galvo at +8 deg sends the beam below the axis; RayCrafter's beam angles are the
    # other way round, and the file repeats one angle (the first is Zemax's own).
    zemax_configurations(
        monkeypatch,
        [configuration(7.0, -17.0), configuration(-8.0, 19.4), configuration(8.0, -19.4)]
        + [configuration(-7.0, 17.0), configuration(7.0, 99.0)],
    )
    bench = stub_bench([11.3, -11.3, 9.9, -9.9], [19.4, -19.4, 17.0, -17.0])

    result = compare_raycrafter.compare_authored_galvo(bench, tmp_path)

    distances = [row["chief_distance_from_axis_mm"] for row in result["angles"]]
    assert [row["galvo_angle_deg"] for row in result["angles"]] == [-8.0, -7.0, 7.0, 8.0]
    assert all(pair["zemax"] == pair["raycrafter"] for pair in distances)


def test_beams_that_cannot_be_paired_are_a_failing_row(monkeypatch, tmp_path):
    zemax_configurations(monkeypatch, [configuration(-8.0, 19.4), configuration(8.0, -19.4)])
    result = compare_raycrafter.compare_authored_galvo(stub_bench([1.0], [5.0]), tmp_path)
    assert "cannot be paired" in result["not_compared"]
    (row,) = authored_galvo_rows({"as_authored_import_refused": "", "as_authored": result})
    assert row["result"] == "fail"


def test_the_galvo_scan_as_authored_is_scored_and_a_refusal_fails():
    angle = {
        "chief_distance_from_axis_mm": {"raycrafter": 1.0, "zemax": 1.0},
        "rms_spot_mm": {"raycrafter": 0.02, "zemax": 0.01},  # twice Zemax's
        "rms_wavefront_waves": {"raycrafter": 0.05, "zemax": 0.05},
    }
    rows = authored_galvo_rows(
        {"as_authored_import_refused": "", "as_authored": {"angles": [angle]}}
    )
    assert [row["label"].split(":")[0] for row in rows] == ["As authored"] * 3
    assert [row["result"] for row in rows] == ["match", "fail", "match"]

    (refused,) = authored_galvo_rows({"as_authored_import_refused": "a tilted galvo"})
    assert refused["result"] == "fail" and refused["difference"] == "refused"
    assert authored_galvo_rows({}) == []
