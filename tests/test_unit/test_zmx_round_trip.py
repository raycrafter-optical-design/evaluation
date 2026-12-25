"""The round trip of raycrafter #552: the exported file imported again by RayCrafter, against
made-up Zemax output (RayCrafter's own bench, or Optiland's trace of the file). No Zemax is run."""

import csv
import json
import shutil
import warnings

import numpy as np
import pytest
from optiland.fileio import load_zemax_file
from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_raycrafter.zmx_round_trip import compare_zmx_round_trip, rays_at_points
from evaluation_tools.from_zemax.zemax_settings import hexapolar_pupil
from evaluation_tools.pages.zmx_round_trip_rows import zmx_round_trip_rows

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
DESIGNS = (
    "cube_source_on_entry_face_in_water",
    "cube_source_on_entry_face_in_water_filled_stop",
    "aperture_in_front_of_source_tilted_beams",
)
RINGS = 10


def saved_bench(folder) -> Bench:
    """The design's bench, from its project."""
    bench = Bench(empty=True)
    bench.load_project(folder / f"{folder.name}.raycrafter")
    return bench


def copy_of(design, tmp_path):
    """The design's folder (project, export, record and design.json), without any Zemax run."""
    folder = tmp_path / design
    folder.mkdir()
    for name in (f"{design}.raycrafter", f"{design}.zmx", "zmx_export.json", "design.json"):
        shutil.copy(FROM_RAYCRAFTER / design / name, folder / name)
    return folder


def write_run(folder, fields) -> None:
    """``system.json``, ``fields.csv`` and ``rays_at_image.csv`` of ``as_exported``, from
    ``fields``: each a dict of the chief ray (x, y) and the rays at the hexapolar points
    (``through``, ``x``, ``y``)."""
    output = folder / "Zemax_reference_output" / "as_exported"
    output.mkdir(parents=True)
    (output / "system.json").write_text(json.dumps({"afocal_image_space": False}))
    px, py = hexapolar_pupil(RINGS)
    with (output / "fields.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["field", "chief_x_mm", "chief_y_mm"])
        writer.writeheader()
        for number, entry in enumerate(fields, start=1):
            writer.writerow(
                {"field": number, "chief_x_mm": entry["chief"][0], "chief_y_mm": entry["chief"][1]}
            )
    columns = ["field", "px", "py", "X", "Y", "Z", "L", "M", "N", "opd", "vignetteCode"]
    with (output / "rays_at_image.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for number, entry in enumerate(fields, start=1):
            for index in range(len(px)):
                writer.writerow(
                    {
                        "field": number, "px": px[index], "py": py[index],
                        "X": entry["x"][index], "Y": entry["y"][index], "Z": 0, "L": 0, "M": 0,
                        "N": 1, "opd": 0, "vignetteCode": 0 if entry["through"][index] else 5,
                    }
                )  # fmt: skip


def bench_as_zemax(folder) -> list[dict]:
    """A Zemax that gives the bench's own rays."""
    bench = saved_bench(folder)
    px, py = (np.asarray(values) for values in hexapolar_pupil(RINGS))
    chiefs = bench.summary().chief_ray_image_mm
    return [
        {"chief": tuple(chiefs[index]), **rays_at_points(bench, index, px, py)}
        for index in range(len(bench.fields))
    ]


def optiland_as_zemax(folder) -> list[dict]:
    """A Zemax that traces the exported file as Optiland 0.7.1 does."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        optic = load_zemax_file(str(folder / f"{folder.name}.zmx"))
    px, py = (np.asarray(values) for values in hexapolar_pupil(RINGS))
    angles = [field.y for field in optic.fields.fields]
    found = []
    for angle in angles:
        field_y = angle / max(angles)
        optic.trace_generic(0.0, field_y, 0.0, 0.0, 0.55)
        chief = (float(optic.surfaces.x[-1][0]), float(optic.surfaces.y[-1][0]))
        optic.trace_generic(0.0, field_y, px, py, 0.55)
        found.append(
            {
                "chief": chief,
                "through": np.asarray(optic.surfaces.intensity)[-1] > 0.0,
                "x": np.asarray(optic.surfaces.x)[-1],
                "y": np.asarray(optic.surfaces.y)[-1],
            }
        )
    return found


def test_a_design_that_does_not_ask_or_has_no_run_has_no_round_trip(tmp_path):
    folder = copy_of(DESIGNS[0], tmp_path)
    assert compare_zmx_round_trip(folder, saved_bench(folder)) is None  # no run yet
    other = FROM_RAYCRAFTER / "two_folds_in_water"
    assert compare_zmx_round_trip(other, saved_bench(other)) is None  # does not ask


@pytest.mark.parametrize("design", DESIGNS)
def test_the_round_trip_gives_the_bench_back(tmp_path, design):
    """Since #552, RayCrafter's import of each export is the bench: a Zemax that gives the
    bench's rays matches the round trip in every row."""
    folder = copy_of(design, tmp_path)
    write_run(folder, bench_as_zemax(folder))
    entry = compare_zmx_round_trip(folder, saved_bench(folder))
    assert entry["chief_ray_worst_mm"] < 1e-8
    assert entry["rays_differ_worst_percent"] == 0.0
    assert entry["position_worst_mm"] < 1e-8
    assert [row["result"] for row in zmx_round_trip_rows(entry)] == ["match"] * 3
    json.dumps(entry)  # written to zemax_comparison.json


def test_the_aperture_in_front_of_the_source_plane_stops_the_tilted_beams_more():
    """The physics of the third design: the 3 mm aperture narrows every 4 mm beam and cuts the
    8 degree one on its side, and Optiland's trace of the export stops the same rays."""
    folder = FROM_RAYCRAFTER / "aperture_in_front_of_source_tilted_beams"
    ours, theirs = bench_as_zemax(folder), optiland_as_zemax(folder)
    counts = [int(entry["through"].sum()) for entry in ours]
    assert counts == [169, 168, 138]  # of 331
    for mine, other in zip(ours, theirs, strict=True):
        assert list(mine["through"]) == list(other["through"])
        assert mine["chief"] == pytest.approx(other["chief"], abs=1e-9)


def test_a_stop_filled_to_its_rim_differs_only_on_the_rim_and_is_not_counted(tmp_path):
    """Optiland stops the outer ring of the filled stop at 2 degrees (its rim, where rounding
    decides); those rays are left out of the count, and the water's model glass leaves the chief
    ray 24 nm from the bench's."""
    folder = copy_of("cube_source_on_entry_face_in_water_filled_stop", tmp_path)
    write_run(folder, optiland_as_zemax(folder))
    entry = compare_zmx_round_trip(folder, saved_bench(folder))
    tilted = entry["fields"][1]
    assert tilted["round_trip"]["differ_from_zemax"] == 6 * RINGS
    assert tilted["round_trip"]["differ_from_zemax_inside_rim"] == 0
    assert entry["rays_differ_worst_percent"] == 0.0
    assert 1e-5 < entry["chief_ray_worst_mm"] < 1e-4
    assert "60 more differ on the pupil's rim" in zmx_round_trip_rows(entry)[1]["note"]


def test_a_zemax_that_stops_other_rays_fails_the_round_trip(tmp_path):
    folder = copy_of("aperture_in_front_of_source_tilted_beams", tmp_path)
    fields = bench_as_zemax(folder)
    fields[2]["through"] = fields[2]["through"].copy()
    fields[2]["through"][:40] = True  # the aperture left out: rays through that the bench stops
    write_run(folder, fields)
    entry = compare_zmx_round_trip(folder, saved_bench(folder))
    rows = {row["label"]: row for row in zmx_round_trip_rows(entry)}
    assert rows["Round trip: rays stopped, every field"]["result"] == "fail"


def test_afocal_rays_are_carried_from_the_exit_pupil_to_the_image():
    """partly_filled_stop_oap_disc: Zemax's rays end on the exit pupil, 100 mm from the image, so
    the point off the axis looked 1.13 mm out, where both programs' rays agree to 1.1e-6 mm."""
    folder = FROM_RAYCRAFTER / "partly_filled_stop_oap_disc"
    entry = compare_zmx_round_trip(folder, saved_bench(folder))
    assert entry["position_worst_mm"] < 2e-6
    assert [row["result"] for row in zmx_round_trip_rows(entry)] == ["match"] * 3
