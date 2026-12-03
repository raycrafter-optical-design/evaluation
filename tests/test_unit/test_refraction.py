"""Tests for undoing a refraction."""

import math

import numpy as np

from evaluation_tools.refraction import direction_before, sphere_normals


def test_a_ray_refracted_into_glass_at_a_flat_surface_is_turned_back():
    # 30 degrees in air enters glass of index 1.5 at asin(sin 30 / 1.5).
    inside = math.asin(math.sin(math.radians(30)) / 1.5)
    after = np.array([[0.0, math.sin(inside), math.cos(inside)]])
    before = direction_before(after, sphere_normals([0.0], [0.0], None), 1.5)
    assert math.isclose(math.degrees(math.atan2(before[0, 1], before[0, 2])), 30.0)


def test_a_sphere_normal_points_at_its_centre():
    # A point 3 mm up on a sphere of radius 5 mm: sag 1 mm, centre at z = 5.
    normal = sphere_normals([0.0], [3.0], 5.0)[0]
    assert np.allclose(normal, np.array([0.0, -3.0, 4.0]) / 5.0)
