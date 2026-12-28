"""A galvo scan with the parts behind a tilted plate where Zemax's file has them (raycrafter #425,
#510): the move read from Zemax's surfaces, the moved bench, Zemax's phase at an ideal lens, and
the rows made from it, which explain the as-authored rows and never replace them."""

import copy
import html
import math

import numpy as np
import pytest
from raycrafter import Bench
from raycrafter.core.design_summary import compute_design_summary

from evaluation_tools.from_raycrafter.opd_probe import phase_waves
from evaluation_tools.from_raycrafter.zemax_ideal_lens_phase import zemax_ideal_lens_phase
from evaluation_tools.from_zemax import tilted_plate_axis
from evaluation_tools.note_length import MAX_VISIBLE_CHARACTERS
from evaluation_tools.pages import zemax_run_raycrafter
from evaluation_tools.pages.comparison import tally_counts
from evaluation_tools.pages.rows import ANOTHER_VIEW, summary_of
from evaluation_tools.pages.zemax_run_page import raycrafter_html
from evaluation_tools.pages.zemax_run_raycrafter import PLACED_VIEWS, authored_galvo_rows

DISTANCE, POSITION, WAVEFRONT = PLACED_VIEWS.values()
PLACED_DISTANCE, PLACED_POSITION, PLACED_WAVEFRONT = PLACED_VIEWS
OFFSET_MM = 1.148
SHIFT_MM = 0.001138  # what the move does to the chief ray


# ---- the move, from where Zemax puts its surfaces -------------------------------------------------
def surfaces_csv(path, steps_mm: list[float]) -> None:
    """Zemax's surfaces of a path along z: a lens, a plate tilted by 45 degrees about x and an
    image ``step`` mm to the side in y, one configuration for each step."""
    turned = math.sqrt(0.5)
    straight = (1, 0, 0, 0, 1, 0, 0, 0, 1)
    tilted = (1, 0, 0, 0, turned, -turned, 0, turned, turned)
    names = ["configuration", "surface"]
    names += [f"global_r{row}{column}" for row in (1, 2, 3) for column in (1, 2, 3)]
    names += ["global_x_mm", "global_y_mm", "global_z_mm"]
    lines = [",".join(names)]
    for configuration, step_mm in enumerate(steps_mm, start=1):
        placed = [(straight, 0.0, 0.0), (tilted, 0.0, 50.0), (tilted, step_mm, 51.0)]
        placed += [(straight, step_mm, 90.0), (straight, step_mm, 100.0)]
        for number, (turn, y_mm, z_mm) in enumerate(placed, start=1):
            values = [configuration, number, *turn, 0.0, y_mm, z_mm]
            lines.append(",".join(str(value) for value in values))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_the_move_is_how_far_zemaxs_axis_steps_sideways_at_the_plate(tmp_path):
    path = tmp_path / "surfaces.csv"
    surfaces_csv(path, [-0.7, -0.7])

    assert tilted_plate_axis.zemax_axis_offset_mm(path) == pytest.approx((0.0, -0.7))


@pytest.mark.parametrize("steps_mm", [[0.0], [0.7, 0.8], [0.7, 0.0]])
def test_there_is_no_move_where_the_axis_goes_straight_on_or_moves_between_configurations(
    tmp_path, steps_mm
):
    path = tmp_path / "surfaces.csv"
    surfaces_csv(path, steps_mm)

    assert tilted_plate_axis.zemax_axis_offset_mm(path) is None


STRAIGHT, TILTED = np.eye(3), np.array([[1, 0, 0], [0, 0.6, -0.8], [0, 0.8, 0.6]])


@pytest.mark.parametrize(
    "in_order",
    [
        # a lens off the axis behind a plate the axis goes straight through: a decentred part
        [(STRAIGHT, 0.0), (TILTED, 0.0), (STRAIGHT, 0.7), (STRAIGHT, 0.0)],
        # a plate the axis goes straight through, and behind two folds an earlier, parallel leg
        [(STRAIGHT, 300.0), (TILTED, 300.0), (TILTED, 0.0), (STRAIGHT, 0.0), (TILTED, 0.0)]
        + [(STRAIGHT, 0.0)],
    ],
)
def test_only_a_step_of_the_axis_at_the_last_tilted_surfaces_counts(in_order):
    surfaces = []
    for turn, y_mm in in_order:
        surface = {f"global_r{i + 1}{j + 1}": turn[i, j] for i in range(3) for j in range(3)}
        surfaces.append(surface | {"global_x_mm": 0.0, "global_y_mm": y_mm, "global_z_mm": 0.0})

    assert tilted_plate_axis._offset_of_last_axis_mm(surfaces) is None


# ---- the bench with its lens moved -----------------------------------------------------------------
FOCAL_LENGTH_MM = 10.0
BEHIND_FOCUS_MM = 0.05


def plate_bench(tilt_deg: float = 45.0) -> Bench:
    """A collimated beam, a tilted plate, and an ideal lens with the image behind its focus."""
    bench = Bench(empty=True)
    bench.add_window(front_z_mm=50.0, diameter_mm=25.4, thickness_mm=1.0, material="N-BK7")
    bench.add_paraxial_lens(FOCAL_LENGTH_MM, front_z_mm=90.0, diameter_mm=20.0)
    bench.set_field(0, diameter_mm=2.0, angle_deg=3.0, wavelength_nm=920.0)
    if tilt_deg:
        bench.set_plate_tilt(0, tilt_deg, axis="x")
    bench.set_image_z(90.0 + FOCAL_LENGTH_MM + BEHIND_FOCUS_MM)
    return bench


# Optiland warns that its first-order numbers, not read here, take the plate as straight
@pytest.mark.filterwarnings("ignore:paraxial ray tracing")
def test_the_moved_lens_shifts_the_chief_ray_by_the_defocus_share_of_the_move():
    state = plate_bench().state()
    moved = tilted_plate_axis.moved_behind_plate(state, (0.0, -OFFSET_MM))
    before, after = (
        compute_design_summary(each).chief_ray_image_mm[0][1] for each in (state, moved)
    )

    # From the moved axis, y changes by offset x (distance behind the focus) / (focal length)
    from_moved_axis = after + OFFSET_MM
    expected = -OFFSET_MM * BEHIND_FOCUS_MM / FOCAL_LENGTH_MM
    assert from_moved_axis - before == pytest.approx(expected, abs=1e-9)


def test_nothing_is_moved_on_a_bench_without_a_tilted_plate():
    state = plate_bench(tilt_deg=0.0).state()

    assert tilted_plate_axis.moved_behind_plate(state, (0.0, 1.0)) is None


# ---- Zemax's phase at an ideal lens ---------------------------------------------------------------
def ring_phases(bench: Bench) -> np.ndarray:
    """The phase (waves) of a ring of rays and the chief ray, tilt left in."""
    turn = np.linspace(0, 2 * np.pi, 12, endpoint=False)
    pupil_x, pupil_y = np.append(0.8 * np.cos(turn), 0.0), np.append(0.8 * np.sin(turn), 0.0)
    found = phase_waves(bench, 0, pupil_x, pupil_y)
    assert len(found) == 13
    return np.array(list(found.values()))


def test_both_rules_give_an_unaberrated_beam_the_same_phase():
    bench = plate_bench()
    own = ring_phases(bench)
    with zemax_ideal_lens_phase():
        zemax = ring_phases(bench)

    assert zemax == pytest.approx(own, abs=1e-5)
    assert ring_phases(bench) == pytest.approx(own, abs=1e-12)  # RayCrafter's own again after


def test_the_rules_differ_for_an_aberrated_beam_off_the_axis():
    """The control of the test above: the swap does change RayCrafter's wavefront."""
    bench = Bench(empty=True)
    bench.add_lens("LB1471-A", front_z_mm=50.0)  # a singlet, f = 50 mm
    bench.add_paraxial_lens(50.0, front_z_mm=80.0, diameter_mm=40.0)
    bench.set_field(0, diameter_mm=8.0, angle_deg=8.0, wavelength_nm=550.0)
    bench.autofocus()
    own = ring_phases(bench)
    with zemax_ideal_lens_phase():
        zemax = ring_phases(bench)

    assert np.abs(zemax - own).max() > 1e-3


# ---- the rows ------------------------------------------------------------------------------------
def galvo_results(x_fault_mm: float = 0.0, wavefront_left_waves: float = 2e-4) -> dict:
    """Two galvo angles as ``compare_authored_galvo`` writes them: RayCrafter's chief ray is
    ``SHIFT_MM`` off in y, all of it from the lens's place, and ``x_fault_mm`` off in x, which the
    place does not explain."""
    angles = []
    for degrees, y_mm in ((-2.0, 0.09), (2.0, -0.09)):

        def chief(shift_mm: float, y_mm: float = y_mm) -> dict:
            ours = [x_fault_mm, y_mm + shift_mm]
            return {
                "chief_position_mm": {"zemax": [0.0, y_mm], "raycrafter": ours},
                "chief_distance_from_axis_mm": {
                    "zemax": abs(y_mm),
                    "raycrafter": math.hypot(*ours),
                },
            }

        placed = chief(0.0) | {
            "rms_wavefront_waves": {
                "zemax": 0.0075,
                "raycrafter": 0.0075 + wavefront_left_waves,
                "raycrafter_own_lens_phase": 0.0099,
                "raycrafter_own_place": 0.0092,
            }
        }
        angles.append(
            chief(SHIFT_MM)
            | {
                "galvo_angle_deg": degrees,
                "zemax_blocks_chief_ray": False,
                "rms_spot_mm": {"zemax": 1e-4, "raycrafter": 1e-4},
                "rms_wavefront_waves": {"zemax": 0.0075, "raycrafter": 0.0096},
                tilted_plate_axis.PLACED: placed,
            }
        )
    return {"as_authored": {"angles": angles, tilted_plate_axis.OFFSET: [0.0, -OFFSET_MM]}}


def rows_of(results: dict) -> dict[str, dict]:
    return {entry["label"]: entry for entry in authored_galvo_rows(results)}


def test_the_pages_and_the_analysis_use_the_same_keys():
    assert zemax_run_raycrafter.PLACED_KEY == tilted_plate_axis.PLACED
    assert zemax_run_raycrafter.PLACED_OFFSET_KEY == tilted_plate_axis.OFFSET


def test_rows_with_parts_moved_never_replace_or_outnumber_the_failures_as_authored():
    """The import leaves out a step the file states, so its rows stay Fail and Partial, and a match
    with parts moved adds nothing to the counts (PR #357 first set the Fails aside)."""
    rows = rows_of(galvo_results())

    assert rows[DISTANCE]["result"] == rows[POSITION]["result"] == "fail"
    assert rows[WAVEFRONT]["result"] == "partial"
    for label in PLACED_VIEWS:
        assert rows[label]["result"] == ANOTHER_VIEW
        assert rows[label]["delta"] <= rows[label]["route_b"]  # it would match
        assert rows[label]["note"].count("Not ") == 1
        assert len(summary_of(rows[label]["note"])) <= MAX_VISIBLE_CHARACTERS
    counts = tally_counts(list(rows.values()))
    assert (counts["match"], counts["partial"], counts["fail"]) == (1, 1, 2)
    assert "1.148 mm" in rows[PLACED_POSITION]["note"]
    for alone in ("0.0017", "0.0024"):  # what the phase alone and the move alone leave
        assert alone in rows[PLACED_WAVEFRONT]["note"]


def test_a_difference_the_place_does_not_explain_shows_in_the_moved_row_too():
    rows = rows_of(galvo_results(x_fault_mm=0.002))

    assert rows[POSITION]["result"] == "fail"
    assert rows[PLACED_POSITION]["delta"] == pytest.approx(0.002)


def test_a_moved_row_worse_than_the_one_it_explains_is_counted():
    rows = rows_of(galvo_results(wavefront_left_waves=0.02))

    assert rows[WAVEFRONT]["result"] == "partial"
    assert rows[PLACED_WAVEFRONT]["result"] == "fail"


def test_the_page_shows_the_moved_rows_after_the_file_as_authored_under_their_own_heading():
    results = galvo_results() | {
        "import_notes": [],
        "versions": {"raycrafter_commit": "0" * 40},
        "figs": {},
    }
    page, rows, _, _ = raycrafter_html(results, {}, None)
    as_authored, moved = page.split("moved (not the file as authored)")

    assert "The file as authored" in as_authored
    for label, partner in PLACED_VIEWS.items():
        # The first mention of a row in its own table; the moved rows' notes name the others
        assert html.escape(partner) in as_authored and html.escape(label) not in as_authored
        assert html.escape(label) in moved
    assert [entry["label"] for entry in rows][-3:] == list(PLACED_VIEWS)


def test_without_the_numbers_of_the_moved_parts_only_the_rows_as_authored_are_there():
    results = copy.deepcopy(galvo_results())
    del results["as_authored"][tilted_plate_axis.OFFSET]

    assert not set(rows_of(results)) & set(PLACED_VIEWS)
    assert len(rows_of(results)) == 4
