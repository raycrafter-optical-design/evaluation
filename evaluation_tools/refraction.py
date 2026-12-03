"""Undoing a refraction: the direction of a ray before a surface, from its direction after it.

Zemax gives a ray's direction cosines after the surface it reaches, in that surface's material.
Where a comparison needs the direction in front of the surface (at the image, or in object
space before the first lens) the refraction is undone by the vector form of Snell's law.
"""

from __future__ import annotations

import numpy as np


def sphere_normals(
    x_mm: np.ndarray, y_mm: np.ndarray, radius_mm: float | None, z_mm: np.ndarray | None = None
) -> np.ndarray:
    """``(n, 3)``: unit normals, pointing along +z on the axis, of a surface at its vertex.

    Flat where ``radius_mm`` is None; otherwise the sphere of that radius whose centre is at
    z = radius (a conic is taken as its sphere). The point's z is ``z_mm`` where given (Zemax's
    own, at the image), or else the sphere's sag.
    """
    x_mm, y_mm = np.asarray(x_mm, dtype=float), np.asarray(y_mm, dtype=float)
    normal = np.zeros((x_mm.size, 3))
    normal[:, 2] = 1.0
    if radius_mm is None:
        return normal
    height_squared = x_mm**2 + y_mm**2
    sag_mm = radius_mm - np.sign(radius_mm) * np.sqrt(radius_mm**2 - height_squared)
    if z_mm is not None:
        sag_mm = np.asarray(z_mm, dtype=float)
    normal = np.column_stack([-x_mm, -y_mm, radius_mm - sag_mm]) / radius_mm
    return normal / np.linalg.norm(normal, axis=1, keepdims=True)


def direction_before(after: np.ndarray, normal: np.ndarray, ratio: float) -> np.ndarray:
    """``(n, 3)``: unit directions before a surface, given those after it.

    Parameters
    ----------
    after
        ``(n, 3)`` unit directions after the surface.
    normal
        ``(n, 3)`` unit normals of the surface where each ray meets it.
    ratio
        The index after the surface over the index before it.
    """
    if ratio == 1.0:
        return after
    cosine_after = np.sum(after * normal, axis=1, keepdims=True)
    cosine_before = np.sqrt(1 - ratio**2 * (1 - cosine_after**2))
    return ratio * after + (np.sign(cosine_after) * cosine_before - ratio * cosine_after) * normal
