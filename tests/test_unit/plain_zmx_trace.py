"""A ray trace of a ``.zmx`` in plain numpy, from Zemax's documented conventions alone, as an
independent referee for the tolerancing builds (raycrafter #257): neither RayCrafter nor Optiland
traces anything here. It reads spheres, planes, flat mirrors, coordinate breaks of order 0 and an
entrance pupil on surface 1, for collimated beams.

The RMS wavefront is that of the path lengths to the sphere about the image point through the
exit pupil, piston and tilt
(in direction cosines) taken out, over a Gaussian quadrature of the round pupil.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable

import numpy as np
from scipy.optimize import minimize_scalar

from evaluation_tools.from_raycrafter.build_files import places
from evaluation_tools.from_raycrafter.perturbed_designs import _parameter
from evaluation_tools.from_zemax.zemax_text import split_surfaces

RINGS, ARMS = 8, 16
PARAXIAL_DEG = 1e-3  # a field close to the axis, for the exit pupil


def pupil_points() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """x, y (of the unit disc) and weights (summing to 1)."""
    nodes, weights = np.polynomial.legendre.leggauss(RINGS)
    radius = np.sqrt(0.5 * (nodes + 1.0))
    angle = 2.0 * np.pi * (np.arange(ARMS) + 0.5) / ARMS
    return (
        np.outer(radius, np.cos(angle)).ravel(),
        np.outer(radius, np.sin(angle)).ravel(),
        np.repeat(0.5 * weights / ARMS, ARMS),
    )


class PlainTrace:
    """A file's surfaces in space, and rays through them. ``indices`` gives each glass's index
    at the wavelength by its name in the file."""

    def __init__(self, text: str, indices: dict[str, float], wavelength_mm: float) -> None:
        header, blocks, _tail = split_surfaces(text)
        self.pupil_radius_mm = 0.5 * float(re.search(r"(?m)^ENPD (\S+)", header)[1])
        self.wavelength_mm = wavelength_mm
        self.places = places(blocks)
        self.surfaces = []
        for number in sorted(self.places):
            glass = re.search(r"(?m)^\s+GLAS (\S+)", blocks[number])
            name = glass[1] if glass else None
            index = 1.0 if name in (None, "MIRROR") else indices[name]
            place = self.places[number]
            curvature = _parameter(blocks[number], "CURV")
            self.surfaces.append((place, curvature, index, name == "MIRROR"))

    def rays(self, x_deg: float, y_deg: float, px: np.ndarray, py: np.ndarray):
        """Points (mm), directions and path lengths (mm) at the image, in space, of a beam with
        Zemax's field angles, from pupil points of surface 1."""
        slope = np.array([math.tan(math.radians(x_deg)), math.tan(math.radians(y_deg)), 1.0])
        direction = np.tile(slope / np.linalg.norm(slope), (px.size, 1))
        point = np.column_stack([px, py, np.zeros_like(px)]) * self.pupil_radius_mm
        path = point @ direction[0]  # from a plane across the beam
        index = 1.0
        for number, (place, curvature, index_after, is_mirror) in enumerate(self.surfaces):
            local = (point - place.vertex) @ place.axes
            along = direction @ place.axes
            # The crossing nearest the vertex plane, as the root of c|p|^2 - 2 pz = 0
            to_plane = -local[:, 2] / along[:, 2]
            local = local + to_plane[:, None] * along
            b = along[:, 2] - curvature * np.sum(local * along, axis=1)
            c = curvature * np.sum(local**2, axis=1)
            step = c / (b + np.sign(b) * np.sqrt(b * b - curvature * c))
            local = local + step[:, None] * along
            path = path + index * (to_plane + step)
            point = place.vertex + local @ place.axes.T
            if number == len(self.surfaces) - 1:
                return point, direction, path
            normal = np.column_stack(
                [-curvature * local[:, 0], -curvature * local[:, 1], 1.0 - curvature * local[:, 2]]
            )
            cosine = np.sum(normal * along, axis=1)
            normal, cosine = normal * np.sign(cosine)[:, None], np.abs(cosine)
            if is_mirror:
                along = along - 2.0 * cosine[:, None] * normal
            else:
                ratio = index / index_after
                bent = np.sqrt(1.0 - ratio**2 * (1.0 - cosine**2))
                along = ratio * along + (bent - ratio * cosine)[:, None] * normal
                index = index_after
            direction = along @ place.axes.T
        raise AssertionError("no image surface")

    def chief_mm(self, x_deg: float, y_deg: float, image_moved_mm: float = 0.0) -> np.ndarray:
        """The chief ray's x and y in the image's axes, the image moved along its z."""
        point, direction, _path = self.rays(x_deg, y_deg, np.zeros(1), np.zeros(1))
        place = self.places[max(self.places)]
        local = (point[0] - place.vertex) @ place.axes
        along = direction[0] @ place.axes
        return local[:2] + image_moved_mm * along[:2] / along[2]

    def exit_pupil_mm(self) -> float:
        """Where the exit pupil is from the image, along the image's z (mm): where the chief rays
        of the axis and of a field close to it come nearest to each other."""
        axis, near = self.chief_mm(0.0, 0.0), self.chief_mm(0.0, PARAXIAL_DEG)
        apart = near - axis
        opening = self.chief_mm(0.0, PARAXIAL_DEG, 1.0) - self.chief_mm(0.0, 0.0, 1.0) - apart
        return -float(apart @ opening) / float(opening @ opening)

    def rms_through_focus(self, x_deg: float, y_deg: float) -> Callable[[float], float]:
        """The RMS wavefront (waves) as a function of how far the image is moved along its z."""
        px, py, weights = pupil_points()
        point, direction, path = self.rays(x_deg, y_deg, px, py)
        place = self.places[max(self.places)]
        local, along = (point - place.vertex) @ place.axes, direction @ place.axes
        pupil_mm = self.exit_pupil_mm()
        root = np.sqrt(weights)[:, None]
        fitted = np.column_stack([np.ones(px.size), along[:, 0], along[:, 1]]) * root

        def rms_waves(moved_mm: float) -> float:
            step = (moved_mm - local[:, 2]) / along[:, 2]
            at_image = local + step[:, None] * along
            off = at_image - weights @ at_image  # from the image point, the centre of the sphere
            # Positive where the light meets the exit pupil before the image, as in most lenses
            radius_mm = (moved_mm - pupil_mm) * math.copysign(1.0, along[0, 2])
            back = np.sum(off * along, axis=1)
            reach = np.sqrt(radius_mm**2 - np.sum(off**2, axis=1) + back**2)
            to_sphere = back + math.copysign(1.0, radius_mm) * reach
            error = path + step - to_sphere
            error = (error - weights @ error)[:, None] * root / self.wavelength_mm
            left = error - fitted @ np.linalg.lstsq(fitted, error, rcond=None)[0]
            return float(np.linalg.norm(left))

        return rms_waves


def minimax(fields: list[Callable[[float], float]], near_mm: float) -> float:
    """Where the largest of the fields' RMS wavefronts is least (mm), within 1 mm of
    ``near_mm``."""
    found = minimize_scalar(
        lambda moved: max(rms(moved) for rms in fields),
        bounds=(near_mm - 1.0, near_mm + 1.0),
        method="bounded",
        options={"xatol": 1e-7},
    )
    return float(found.x)
