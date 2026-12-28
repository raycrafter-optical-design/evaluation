"""Taking Zemax's folded surfaces back to a straight path."""

import numpy as np
import pytest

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


@pytest.mark.parametrize("kind", ["window", "polarisation_plate"])
def test_the_stop_at_the_source_is_dropped_in_front_of_a_plate(kind: str) -> None:
    # The export writes that stop in front of a first window or wave plate too.
    stop = folded_system()["surfaces"][1]
    first, *others = PROJECT["elements"]
    plate_first = {**PROJECT, "elements": [{**first, "type": kind}, *others]}

    assert folds.is_source_stop(stop, plate_first)


def test_the_stop_at_the_source_is_in_the_source_medium() -> None:
    # raycrafter #489: beams that start in water have the water on the stop at the source.
    stop = folded_system()["surfaces"][1]
    in_water = {**stop, "material": "1.33,55.9"}
    underwater = {**PROJECT, "source_medium": "WATER"}

    assert folds.is_source_stop(in_water, underwater)
    assert not folds.is_source_stop(stop, underwater)
    assert not folds.is_source_stop(in_water, PROJECT)


def test_the_marked_source_plane_in_front_of_a_stop_is_dropped() -> None:
    # raycrafter #555: beams that fill a stop behind the source get a flat surface at the source
    # plane, marked in its comment, whose thickness leads to the first element (the stop).
    marker = "RayCrafter source plane"
    project = {
        "source_z_mm": 0.0,
        "elements": [
            {"type": "aperture", "front_z_mm": 20.0, "diameter_mm": 11.0},
            {"type": "lens", "front_z_mm": 30.0},
        ],
    }
    plane = {**surface(1, thickness=20.0), "comment": marker}
    system = {
        "surfaces": [
            surface(0),
            plane,
            surface(2, thickness=10.0, stop=True),
            surface(3, 50.0, 5.0, "N-BK7"),
            surface(4, None, 90.0),
            surface(5),
        ]
    }

    surfaces, _, _ = folds.straight_path(system, project)

    assert folds.is_marked_source_plane(plane, project)
    assert [each["surface"] for each in surfaces] == [2, 3, 4]
    assert surfaces[0]["z_mm"] == 20.0
    # without the marker, or not as far from the first element as the source, it is a surface
    assert not folds.is_marked_source_plane({**plane, "comment": ""}, project)
    assert not folds.is_marked_source_plane({**plane, "thickness_mm": 15.0}, project)


def test_a_virtual_stop_and_the_source_plane_behind_it_are_dropped() -> None:
    # raycrafter #433: beams pivoting 30 mm behind the source get a stop there, whose thickness
    # leads back to the source plane, 45 mm in front of the lens.
    system = folded_system()
    system["surfaces"][1:2] = [
        surface(1, thickness=-30.0, stop=True),
        surface(2, thickness=45.0),
    ]
    pivoting = {**PROJECT, "fields": [{"pivot_z_mm": 30.0}, {"pivot_z_mm": 30.0}]}

    surfaces, mirrors, _ = folds.straight_path(system, pivoting)

    assert folds.virtual_stop_pivot_z(system["surfaces"][1], pivoting) == 30.0
    assert [each["surface"] for each in surfaces] == [2, 3, 7]
    assert mirrors == [{"surface": 5, "z_mm": 70.0}]
    # beams pivoting in two places get no virtual stop
    apart = {**PROJECT, "fields": [{"pivot_z_mm": 30.0}, {"pivot_z_mm": 31.0}]}
    assert folds.virtual_stop_pivot_z(system["surfaces"][1], apart) is None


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

    assert counts == {"points": 3, "zemax": 1, "raycrafter": 1, "differ": 0}
    assert len(mine) == len(others) == 2


def hexapolar_rays(count: int) -> np.ndarray:
    """``count`` rays whose position (mm) and slope each follow their pupil point, along y."""
    pupil = np.linspace(-1.0, 1.0, count)
    return np.column_stack([np.zeros(count), 2.0 * pupil, np.zeros(count), 0.1 * pupil])


def test_equal_numbers_stopped_at_different_points_are_a_difference() -> None:
    # Zemax stops the points at +y, RayCrafter those at -y: ten of twenty-one each.
    theirs = hexapolar_rays(21)
    survive = np.arange(21) < 11
    ours = theirs[10:]  # RayCrafter's survivors are the points Zemax stops, and one more
    pairs = [(point, point) for point in range(21)]

    mine, others, counts = blocked_rays.pair_survivors(pairs, 21, ours, theirs, survive)

    assert counts["zemax"] == counts["raycrafter"] == 10
    assert counts["differ"] == 20
    assert [theirs_index in range(11) for theirs_index in others] == [True] * len(others)
    assert len(others) == 1  # only the point both let through is compared, and it matches
    assert np.allclose(ours[mine], theirs[others])


def test_a_ray_zemax_stops_outside_raycrafters_pattern_does_not_unpair_the_field() -> None:
    survive = np.ones(331, dtype=bool)
    survive[200] = False  # a point of Zemax's grid that RayCrafter's pattern does not have
    pairs = [(point, point) for point in range(19)]

    assert blocked_rays.can_pair(pairs, 127, 127, 127, survive)
    survive[3] = False  # at a shared point it does count: the pairs are not all of the pattern
    assert not blocked_rays.can_pair(pairs, 127, 127, 127, survive)
    complete = [(point, point) for point in range(127)]
    assert blocked_rays.can_pair(complete, 127, 126, 126, survive)


def test_a_refitted_pattern_is_not_paired() -> None:
    survive = np.ones(127, dtype=bool)
    pairs = [(point, point) for point in range(127)]

    assert not blocked_rays.can_pair(
        pairs, 127, 40, 12, survive
    )  # 40 rays fitted, 12 of the pattern


def test_survivors_are_placed_at_the_points_they_match_not_in_order_of_count() -> None:
    theirs = hexapolar_rays(9)
    survive = np.array([True, False, True, True, False, True, True, True, True])
    ours = theirs[[0, 2, 3, 5, 6, 7, 8]]
    pairs = [(point, point) for point in range(9)]

    mine, others, counts = blocked_rays.pair_survivors(pairs, 9, ours, theirs, survive)

    assert others == [0, 2, 3, 5, 6, 7, 8]
    assert counts == {"points": 9, "zemax": 2, "raycrafter": 2, "differ": 0}


def test_an_off_axis_parabola_behind_a_mirror_keeps_its_written_radius() -> None:
    """Its breaks turn the axes onto the parent's, so the radius takes no sign from the mirror
    in front (the parabolic scan engine's first parabola was read as +100 mm, not -100)."""
    system = {
        "surfaces": [
            surface(0),
            surface(1, thickness=40.0, stop=True),
            surface(2, kind="Coordinate Break"),
            surface(3, material="MIRROR"),
            {**surface(4, kind="Coordinate Break"), "comment": folds.OAP_TO_VERTEX},
            {**surface(5, -100.0, -50.0, "MIRROR"), "global_vertex_mm": [0.0, -50.0, 40.0]},
            {
                **surface(6, thickness=250.0, kind="Coordinate Break"),
                "comment": folds.OAP_ONTO_PATH,
                "global_vertex_mm": [100.0, 0.0, 40.0],
            },
            surface(7),
        ]
    }
    for each in system["surfaces"][:5]:  # the path up to the parabola's first break
        each.setdefault("global_vertex_mm", [0.0, 0.0, 40.0])
    project = {"elements": [{"type": folds.MIRROR_TYPE, "front_z_mm": 40.0}]}

    surfaces, _, _ = folds.straight_path(system, project)

    assert [each["radius_mm"] for each in surfaces if each["material"] == "MIRROR"] == [-100.0]


def test_a_scanner_plate_is_compared_as_the_rectangle_that_holds_it() -> None:
    # The export writes a polygon plate as its enclosing rectangle (raycrafter 53fcdc8); it was
    # taken for RayCrafter's sqrt(2) ellipse of diameter_mm.
    plate = [[-4.0, -6.0], [4.0, -6.0], [4.0, 5.0], [-3.0, 6.0], [-4.0, 5.0]]
    mirror = {"shape": "polygon", "outline_mm": plate, "diameter_mm": 25.4, "turn_deg": 90.0}

    assert folds.half_sizes_mm(mirror) == (4.0, 6.0)


def test_a_resonant_scanners_oval_is_compared_by_its_own_sizes() -> None:
    mirror = {"shape": "ellipse_free", "width_mm": 6.0, "length_mm": 9.0, "turn_deg": 90.0}

    assert folds.half_sizes_mm(mirror) == (3.0, 4.5)
