"""Taking Zemax's folded surfaces back to a straight path."""

import numpy as np

from evaluation_tools.from_raycrafter import blocked_rays, folds


def surface(number, radius=None, thickness=0.0, material="", kind="Standard", stop=False):
    return {
        "surface": number,
        "type": kind,
        "radius_mm": radius,
        "thickness_mm": thickness,
        "material": material,
        "is_stop": stop,
    }


def folded_system():
    """Stop at the source, a lens, a mirror between coordinate breaks, and a surface behind."""
    return {
        "surfaces": [
            surface(0),
            surface(1, thickness=45.0, stop=True),
            surface(2, 50.0, 5.0, "N-BK7"),
            surface(3, -50.0, 20.0),
            surface(4, kind="Coordinate Break"),
            surface(5, material="MIRROR"),
            surface(6, thickness=-30.0, kind="Coordinate Break"),
            surface(7, 80.0, -4.0),
            surface(8, 200.0),
        ]
    }


PROJECT = {
    "source_z_mm": 0.0,
    "elements": [
        {"type": "lens", "front_z_mm": 45.0},
        {"type": folds.MIRROR_TYPE, "front_z_mm": 70.0},
    ],
}


def test_straight_path_undoes_a_fold_and_drops_the_stop_at_the_source() -> None:
    surfaces, mirrors, image_radius = folds.straight_path(folded_system(), PROJECT)

    assert [each["surface"] for each in surfaces] == [2, 3, 7]
    assert [each["thickness_mm"] for each in surfaces] == [5.0, 50.0, 4.0]
    assert surfaces[-1]["radius_mm"] == -80.0
    assert mirrors == [{"surface": 5, "z_mm": 70.0}]
    assert image_radius == -200.0


def test_parity_follows_the_number_of_mirrors() -> None:
    assert folds.parity(folded_system()) == -1


def test_a_stop_elsewhere_than_the_source_is_not_dropped() -> None:
    stop = folded_system()["surfaces"][1]

    assert folds.is_source_stop(stop, PROJECT)
    assert not folds.is_source_stop(stop, {**PROJECT, "source_z_mm": 10.0})


def test_half_widths_swap_where_the_light_turns_sideways() -> None:
    mirror = {"shape": "rectangle", "width_mm": 20.0, "length_mm": 30.0, "turn_deg": 90.0}

    assert folds.half_sizes_mm(mirror) == (10.0, 15.0)
    assert folds.half_sizes_mm({**mirror, "turn_deg": 180.0}) == (15.0, 10.0)


def test_rays_stopped_in_both_programs_are_counted_and_left_out() -> None:
    pattern = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
    pairs = [(0, 0), (1, 1), (2, 2)]
    ours = np.array([[0.0, 0, 0, 0], [1.0, 0, 0, 0]])
    theirs = np.array([[0.0, 0, 0, 0], [1.0, 0, 0, 0], [0.0, 1, 0, 0]])
    survive = np.array([True, True, False])

    mine, others, counts = blocked_rays.pair_survivors(pairs, len(pattern), ours, theirs, survive)

    assert counts == {"points": 3, "zemax": 1, "raycrafter": 1}
    assert len(mine) == len(others) == 2
