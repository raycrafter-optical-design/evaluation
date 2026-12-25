"""Where light passes the pupil of a Zemax system: the edges of its apertures, read from the file
Zemax saved, not typed in (evaluation #265, guard 2 of its review).

Zemax's rays say which of them were stopped, but not where the edge between two of them is, and a
vane narrower than their spacing can pass unseen. So each point of the pupil is taken back from
the image through the surfaces of ``saved_by_zemax.zmx`` (radii, gaps and indices from
``system.json``, Zemax's own numbers), and its place on every surface is held against the
apertures there. The rays taken back are Zemax's own: polynomials through ``rays_at_image.csv``
(``exact_mtf.py``), so neither ray aiming nor the start of a ray has to be copied.

Nothing here uses RayCrafter or Optiland. :meth:`Light.source_spread` is the check of the way
back: before the first surface the rays must be parallel, or meet in one point.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from evaluation_tools.from_zemax.coordbrk_tilt_order import rotation_x, rotation_y, rotation_z

NEWTON_STEPS = 12
# What the way back can follow. A field whose rays meet anything else (a toroid, a black box)
# has no edges from here: it is a full disc if every ray gets through and nothing but clear
# apertures stands in the way (``only_clear_apertures``), else unknown.
FOLLOWED = ("STANDARD", "EVENASPH", "COORDBRK", "PARAXIAL")
OBSTRUCTIONS = ("CircularObscuration", "RectangularObscuration", "EllipticalObscuration", "Spider")


class NotFollowed(ValueError):
    """A surface or an aperture this module does not know."""


@dataclass
class Opening:
    """One aperture of a surface: its keyword in the ``.zmx``, its two sizes and its centre."""

    kind: str
    first: float
    second: float
    centre: tuple[float, float] = (0.0, 0.0)

    def gap(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """The distance (mm) inside the opening at the points: positive where light passes, zero
        on its edge (for an ellipse, scaled by its smaller half-width)."""
        x, y = x - self.centre[0], y - self.centre[1]
        if self.kind in ("CLAP", "FLAP"):
            radius = np.hypot(x, y)
            inside = self.second - radius
            return np.minimum(inside, radius - self.first) if self.first > 0 else inside
        if self.kind == "OBSC":
            radius = np.hypot(x, y)
            outside = radius - self.second
            return np.maximum(outside, self.first - radius) if self.first > 0 else outside
        if self.kind in ("SQAP", "SQOB"):
            inside = np.minimum(self.first - np.abs(x), self.second - np.abs(y))
            return inside if self.kind == "SQAP" else -inside
        if self.kind in ("ELAP", "ELOB"):
            smaller = min(self.first, self.second)
            inside = (1.0 - np.hypot(x / self.first, y / self.second)) * smaller
            return inside if self.kind == "ELAP" else -inside
        if self.kind == "SPID":  # width, number of arms; the first arm along +x
            gaps = []
            for arm in range(int(self.second)):
                angle = 2 * np.pi * arm / int(self.second)
                along = x * np.cos(angle) + y * np.sin(angle)
                across = np.abs(y * np.cos(angle) - x * np.sin(angle))
                gaps.append(np.maximum(across - self.first / 2, -along))
            return np.min(gaps, axis=0)
        raise NotFollowed(f"aperture {self.kind}")


@dataclass
class Surface:
    """What the way back needs of one surface."""

    kind: str
    curvature: float
    conic: float
    gap_mm: float  # to the next surface
    index: float  # of the medium after it
    mirror: bool
    parameters: dict[int, float] = field(default_factory=dict)
    openings: list[Opening] = field(default_factory=list)

    def sag_and_slope(self, r2: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The sag at r² and its derivative by r² (mm, 1/mm)."""
        root = np.sqrt(np.maximum(1.0 - (1.0 + self.conic) * self.curvature**2 * r2, 1e-12))
        sag, slope = self.curvature * r2 / (1.0 + root), self.curvature / (2.0 * root)
        if self.kind == "EVENASPH":
            for order, value in self.parameters.items():
                sag = sag + value * r2**order
                slope = slope + order * value * r2 ** (order - 1)
        return sag, slope


def _blocks(text: str) -> list[list[list[str]]]:
    """The lines of each ``SURF`` block, split into words."""
    blocks: list[list[list[str]]] = []
    for line in text.splitlines():
        words = line.split()
        if words and words[0] == "SURF":
            blocks.append([])
        elif words and blocks:
            if not line.startswith(" "):  # the surfaces have ended
                break
            blocks[-1].append(words)
    return blocks


def read_surfaces(saved: Path, system: dict) -> list[Surface]:
    """The surfaces of ``saved_by_zemax.zmx``, with the numbers of ``system.json``.

    Raises ``NotFollowed`` where the file has a surface or an aperture this module cannot follow,
    or is not of the same surfaces as ``system``.
    """
    raw = saved.read_bytes()
    encoding = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8"
    blocks = _blocks(raw.decode(encoding, errors="replace"))
    if len(blocks) != len(system["surfaces"]):
        raise NotFollowed("the saved file has other surfaces than the run")
    surfaces = []
    for block, numbers in zip(blocks, system["surfaces"], strict=True):
        kind = next((words[1] for words in block if words[0] == "TYPE"), "")
        if kind not in FOLLOWED:
            raise NotFollowed(f"a {numbers['type']} surface")
        if str(numbers["ignored"]) == "True":
            raise NotFollowed("an ignored surface")
        centre, openings, parameters = (0.0, 0.0), [], {}
        for words in block:
            if words[0] == "PARM" and float(words[2]) != 0:
                parameters[int(words[1])] = float(words[2])
            elif words[0] == "OBDC":
                centre = (float(words[1]), float(words[2]))
            elif words[0] in ("CLAP", "OBSC", "SQAP", "SQOB", "ELAP", "ELOB", "SPID"):
                openings.append(Opening(words[0], float(words[1]), float(words[2])))
        if numbers["aperture_type"] == "FloatingAperture":
            openings.append(Opening("FLAP", 0.0, float(numbers["semi_diameter_mm"])))
        elif (numbers["aperture_type"] == "None") != (not openings):
            raise NotFollowed(f"aperture {numbers['aperture_type']}")
        for opening in openings:
            opening.centre = centre
        radius, gap = numbers["radius_mm"], numbers["thickness_mm"]
        surfaces.append(
            Surface(
                kind=kind,
                curvature=1.0 / radius if radius else 0.0,
                conic=numbers["conic"] or 0.0,
                gap_mm=gap if gap is not None else 0.0,
                index=abs(numbers["index"]),
                mirror=numbers["material"] == "MIRROR",
                parameters=parameters,
                openings=openings,
            )
        )
    return surfaces


def only_clear_apertures(system: dict) -> bool:
    """Whether no surface of the run has an obstruction, which could stop light between rays."""
    return not any(each["aperture_type"] in OBSTRUCTIONS for each in system["surfaces"])


def _before_break(parameters: dict[int, float], points: np.ndarray, turned: bool) -> np.ndarray:
    """Points (or, ``turned``, directions) from a coordinate break's axes to those before it."""
    x, y, z = (parameters.get(number, 0.0) for number in (3, 4, 5))
    shift = np.array([parameters.get(1, 0.0), parameters.get(2, 0.0), 0.0])
    tilts_first = parameters.get(6, 0.0) != 0
    if tilts_first:
        matrix = rotation_z(z) @ rotation_y(y) @ rotation_x(x)
        return (points if turned else points + shift) @ matrix.T
    matrix = rotation_x(x) @ rotation_y(y) @ rotation_z(z)
    return points @ matrix.T if turned else points @ matrix.T + shift


@dataclass
class Light:
    """The apertures of a system, met by rays taken back from its flat image."""

    surfaces: list[Surface]

    @classmethod
    def read(cls, saved: Path, system: dict) -> Light:
        """From the run's ``saved_by_zemax.zmx`` and ``system.json``."""
        return cls(read_surfaces(saved, system))

    def back(self, points: np.ndarray, directions: np.ndarray) -> tuple[np.ndarray, ...]:
        """The smallest gap (mm) of each ray over all apertures, and its place and direction
        before the first surface.

        Parameters
        ----------
        points, directions : numpy.ndarray
            (n, 3), on the image surface, in its axes. A ray is a line: the sign of its
            direction does not matter.
        """
        gap = np.full(len(points), np.inf)
        for number in range(len(self.surfaces) - 1, 0, -1):
            surface = self.surfaces[number]
            points = points + np.array([0.0, 0.0, surface.gap_mm])
            if surface.kind == "COORDBRK":
                points = _before_break(surface.parameters, points, turned=False)
                directions = _before_break(surface.parameters, directions, turned=True)
                continue
            points, normal = self._meet(surface, points, directions)
            for opening in surface.openings:
                gap = np.minimum(gap, opening.gap(points[:, 0], points[:, 1]))
            directions = self._before(surface, number, points, directions, normal)
        return gap, points, directions

    @staticmethod
    def _meet(
        surface: Surface, points: np.ndarray, directions: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        """Where the lines meet a surface (the crossing nearest its vertex plane), and its unit
        normal there."""
        points = points - (points[:, 2] / directions[:, 2])[:, None] * directions
        for _ in range(NEWTON_STEPS if surface.curvature or surface.kind == "EVENASPH" else 0):
            sag, slope = surface.sag_and_slope(points[:, 0] ** 2 + points[:, 1] ** 2)
            rate = directions[:, 2] - 2 * slope * (
                points[:, 0] * directions[:, 0] + points[:, 1] * directions[:, 1]
            )
            points = points - ((points[:, 2] - sag) / rate)[:, None] * directions
        _, slope = surface.sag_and_slope(points[:, 0] ** 2 + points[:, 1] ** 2)
        normal = np.column_stack(
            [-2 * slope * points[:, 0], -2 * slope * points[:, 1], np.ones(len(points))]
        )
        return points, normal / np.linalg.norm(normal, axis=1)[:, None]

    def _before(
        self,
        surface: Surface,
        number: int,
        points: np.ndarray,
        directions: np.ndarray,
        normal: np.ndarray,
    ) -> np.ndarray:
        """The directions before a surface bent, or reflected, the light."""
        along = np.sum(directions * normal, axis=1)
        if surface.mirror:
            return directions - 2 * along[:, None] * normal
        before = self.surfaces[number - 1].index
        if surface.kind == "PARAXIAL":  # slope after = slope before - height / focal length,
            # along the light, which runs towards -z after an odd number of mirrors
            towards = (-1) ** sum(each.mirror for each in self.surfaces[:number])
            slopes = directions[:, :2] / directions[:, 2:] * (surface.index / before)
            slopes = slopes + towards * points[:, :2] / surface.parameters[1]
            turned = np.column_stack([slopes, np.ones(len(points))])
            return turned / np.linalg.norm(turned, axis=1)[:, None]
        ratio = surface.index / before
        if ratio == 1.0:
            return directions
        normal = normal * np.sign(along)[:, None]
        cosine = np.abs(along)
        after = np.sqrt(np.maximum(1.0 - ratio**2 * (1.0 - cosine**2), 0.0))
        return ratio * directions + (after - ratio * cosine)[:, None] * normal

    def source_spread(self, points: np.ndarray, directions: np.ndarray, object_mm: float) -> float:
        """How far the rays, taken back, are from having come from one source: the spread of
        their directions (radians) for an object at infinity (``object_mm`` infinite), else of
        their places (mm) on the object plane ``object_mm`` before the first surface."""
        _, places, before = self.back(points, directions)
        before = before * np.sign(before[:, 2])[:, None]
        if not np.isfinite(object_mm):
            return float(np.max(np.ptp(before, axis=0)))
        places = places - ((places[:, 2] + object_mm) / before[:, 2])[:, None] * before
        return float(np.max(np.ptp(places[:, :2], axis=0)))
