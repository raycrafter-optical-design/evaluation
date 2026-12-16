"""The coordinate-break tilt-order check (evaluation #202): its predictions, its decision on
made-up Zemax output, and its design's files. No Zemax is run; a person runs it."""

import csv
import itertools
import json
import re
import warnings

import numpy as np
import pytest

from evaluation_tools.from_zemax import coordbrk_tilt_order as tilt_order
from evaluation_tools.from_zemax.coordbrk_tilt_order import (
    CONVENTIONS,
    DESIGN_FOLDER,
    decide,
    measured,
    predictions,
)


def test_the_four_conventions_differ_clearly_in_every_number_that_is_read():
    for first, second in itertools.combinations(CONVENTIONS, 2):
        one, other = predictions(first), predictions(second)
        assert np.abs(one["matrix"] - other["matrix"]).max() > 0.3, (first, second)
        assert np.abs(one["direction"] - other["direction"]).max() > 0.3, (first, second)
        assert np.abs(one["dummy_xy_mm"] - other["dummy_xy_mm"]).max() > 10, (first, second)


def test_the_documented_order_is_x_then_the_new_y_then_the_new_z():
    # Turn the axes one at a time: a vector in the final axes, taken back through each turn.
    vector = np.array([0.3, -0.5, 0.8])
    step_by_step = tilt_order.rotation_x(30.0) @ (
        tilt_order.rotation_y(40.0) @ (tilt_order.rotation_z(50.0) @ vector)
    )
    assert np.allclose(predictions("xyz")["matrix"] @ vector, step_by_step)


def test_the_zyx_prediction_is_the_turn_optiland_makes_of_the_file():
    optiland = pytest.importorskip("optiland")
    from optiland.fileio import load_zemax_file

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        system = load_zemax_file(str(DESIGN_FOLDER / "coordbrk_tilt_order.zmx"))
    dummy = system.surfaces.surfaces[2].geometry.cs  # object, stop, dummy, image
    expected = predictions("zyx")
    assert np.allclose([dummy.x, dummy.y, dummy.z], expected["vertex_mm"], atol=1e-9)
    assert np.allclose(dummy.get_rotation_matrix(), expected["matrix"], atol=1e-12), optiland


def surfaces_file(tmp_path, name):
    """A ``surfaces.csv`` as ``make_zemax_reference.py`` writes it, for what ``name`` predicts."""
    expected = predictions(name)
    columns = {"surface": 3}
    for i, j in itertools.product((1, 2, 3), repeat=2):
        columns[f"global_r{i}{j}"] = expected["matrix"][i - 1, j - 1]
    columns.update(
        {f"global_{axis}_mm": value for axis, value in zip("xyz", expected["vertex_mm"])}
    )
    columns.update({f"chief_{axis}": value for axis, value in zip("LMN", expected["direction"])})
    columns.update({f"chief_{axis}": value for axis, value in zip("XY", expected["dummy_xy_mm"])})
    image = {
        "surface": 4,
        **{f"chief_{axis}": value for axis, value in zip("XY", expected["image_xy_mm"])},
    }
    path = tmp_path / "surfaces.csv"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=sorted({*columns, *image}))
        writer.writeheader()
        writer.writerow(columns)
        writer.writerow(image)
    return path


@pytest.mark.parametrize("name", list(CONVENTIONS))
def test_a_run_that_turns_one_way_is_told_from_the_others(tmp_path, name):
    result = decide(measured(surfaces_file(tmp_path, name)))
    assert result["verdict"] == name
    assert result["agrees"]


def test_a_matrix_of_none_of_the_four_is_not_called_one(tmp_path):
    path = surfaces_file(tmp_path, "xyz")
    rows = list(csv.DictReader(path.read_text().splitlines()))
    rows[0]["global_r11"] = "0.0"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    assert decide(measured(path))["verdict"] == "none"


def oap_image_row(tmp_path, matrix, local_direction, mirrors):
    """A one-row ``surfaces.csv`` of an image surface at (160, 0, 0) mm with the chief ray on
    its centre, and a ``system.json`` beside it with ``mirrors`` mirror surfaces in front."""
    row = {f"global_r{i}{j}": matrix[i - 1, j - 1] for i in (1, 2, 3) for j in (1, 2, 3)}
    row.update({"surface": 5, "global_x_mm": 160.0, "global_y_mm": 0.0, "global_z_mm": 0.0})
    row.update({"chief_X": 0.0, "chief_Y": 0.0})
    row.update(dict(zip(("chief_L", "chief_M", "chief_N"), local_direction)))
    path = tmp_path / "surfaces.csv"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)
    surfaces = [{"material": "MIRROR"}] * mirrors + [{"material": ""}]
    (tmp_path / "system.json").write_text(json.dumps({"surfaces": surfaces}), encoding="utf-8")
    return path


def test_the_oap_exit_direction_is_the_local_cosines_turned_by_the_image_matrix(tmp_path):
    # An image surface whose local z axis is global +x, the chief ray along its local z.
    path = oap_image_row(tmp_path, tilt_order.rotation_y(90.0), (0.0, 0.0, 1.0), mirrors=0)
    found = tilt_order.exit_direction(path)
    assert np.allclose(found["direction"], [1.0, 0.0, 0.0])
    assert np.allclose(found["position_mm"], [160.0, 0.0, 0.0])
    assert found["off_axis_deg"] < 1e-9


def test_the_oap_exit_direction_after_one_mirror_is_the_cosines_negated(tmp_path):
    # Zemax's run of oap_collimating_90deg: behind its one mirror the image's local z axis is
    # global -x (it points against the light), and the batch trace gives (0, 0, +1). The light
    # goes from P (the global origin) to (160, 0, 0) mm: along +x. Read without the mirror,
    # the check said 180 degrees from +x.
    path = oap_image_row(tmp_path, tilt_order.rotation_y(-90.0), (0.0, 0.0, 1.0), mirrors=1)
    found = tilt_order.exit_direction(path)
    assert found["mirrors"] == 1
    assert np.allclose(found["direction"], [1.0, 0.0, 0.0])
    assert found["off_axis_deg"] < 1e-9


def test_the_oap_run_leaves_along_plus_x_where_its_chief_ray_goes():
    path = tilt_order.OAP_FOLDER / tilt_order.OAP_SURFACES_FILE
    if not path.exists():
        pytest.skip("Zemax has not been run on oap_collimating_90deg")
    found = tilt_order.exit_direction(path)
    assert found["off_axis_deg"] < 0.001
    # The direction agrees with the chief ray's own path: from P, the global origin, to the image.
    travel = found["position_mm"] / np.linalg.norm(found["position_mm"])
    assert np.allclose(found["direction"], travel, atol=1e-9)


def test_output_without_the_dummy_surface_is_refused(tmp_path):
    path = tmp_path / "surfaces.csv"
    path.write_text("surface\n1\n2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no row"):
        measured(path)


def test_the_expected_numbers_in_the_design_are_the_ones_computed():
    text = (DESIGN_FOLDER / "zemax_analyses.md").read_text(encoding="utf-8")
    for name in ("xyz", "zyx"):
        expected = predictions(name)
        for value in (*expected["direction"], *expected["vertex_mm"], *expected["dummy_xy_mm"]):
            assert f"{value:+.4f}" in text or f"{value:.4f}" in text, (name, value)


def test_the_file_has_the_break_the_text_says():
    text = (DESIGN_FOLDER / "coordbrk_tilt_order.zmx").read_text(encoding="utf-8")
    tilts = [float(v) for v in re.findall(r"PARM [345] (\S+)", text)]
    assert tuple(tilts) == tilt_order.TILTS_DEG
    assert re.search(r"PARM 6 0\b", text)  # order 0
    settings = json.loads((DESIGN_FOLDER / "zemax_analyses.json").read_text(encoding="utf-8"))
    assert settings["zmx"] == "coordbrk_tilt_order.zmx"
