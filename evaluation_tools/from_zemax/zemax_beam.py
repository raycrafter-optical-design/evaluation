"""The width of the on-axis beam by RayCrafter's definition, worked out from Zemax's own output
alone, and Zemax's Zernike terms taken over to a circle of that width.

Zemax's Image Space F/# is the focal length over its paraxial entrance pupil, whatever part of
that pupil the light fills. RayCrafter's f-number is the focal length over the beam that really
gets through. To show that this is why the two differ, RayCrafter's width is needed from Zemax's
data, not from RayCrafter's (``pages/definitions.f_number_definition``). The file decides where
it comes from:

* ``GAUSSIAN``: a beam with Zemax's Gaussian apodization. The width is the 1/e² diameter that the
  file's own apodization factor gives;
* ``FILLED_STOP``: Zemax's real ray aiming fills the stop. The width is that of its real rays at
  the first surface (``surfaces.csv``), where the light of an axial field is still collimated;
* ``CUT``: apertures stop some of the axial rays. Zemax's rays are taken back through the
  apertures of the file it saved (``zemax_light.py``), and the edge of the light is found between
  them. The width is that of the circle with the same area.

Nothing here uses RayCrafter or Optiland.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.converged_strehl_off_axis import zernike_wave
from evaluation_tools.from_zemax.pupil_overlap import Polynomials
from evaluation_tools.from_zemax.zemax_light import Light, NotFollowed, only_clear_apertures

GAUSSIAN = "Gaussian beam"
FILLED_STOP = "filled stop"
CUT = "cut beam"

SOURCE_SPREAD = 1e-9  # radians: Zemax's rays, taken back, are parallel again to this
EDGE_MM = 1e-6  # a ray this close to an aperture's edge may be stopped or not
FIT_DEGREE = 8  # of the polynomials through Zemax's rays; their residual is checked
FIT_MM = 1e-6  # the largest residual allowed (mm, and radians for the directions)
FEWEST_RAYS = 100  # a fit of degree 8 has 45 terms
HALF_LINES = 1440  # directions from the middle of the beam in which the edge is found
STEPS = 200  # places along each at which the light is looked for, before the edge is halved
HALVINGS = 30
ZERNIKE_TERMS = 37  # fitted to the map inside a circle, as many as Zemax fits to the whole pupil
PRINTED_WAVES = 1e-6  # what the eight decimals of 37 printed terms can add up to
_MAXIMUM_FIT_ERROR = re.compile(r"Maximum fit error\s*:\s*([\d.]+)")


class NotKnown(ValueError):
    """Zemax's output does not show how wide the beam is by RayCrafter's definition."""


@dataclass(frozen=True)
class Beam:
    """The on-axis beam: which of the three cases it is, its width by RayCrafter's definition,
    and Zemax's entrance pupil diameter and focal length."""

    kind: str
    diameter_mm: float
    pupil_diameter_mm: float
    focal_length_mm: float

    @property
    def f_number(self) -> float:
        """The f-number by RayCrafter's definition, from Zemax's data alone."""
        return self.focal_length_mm / self.diameter_mm


def axial_row(folder: Path) -> dict:
    """The row of ``fields.csv`` of the field on the axis."""
    for field in zemax.read_table(folder / "fields.csv"):
        places = [value for key, value in field.items() if key.startswith(("field_x_", "field_y_"))]
        if places and all(value == 0 for value in places):
            return field
    raise NotKnown("the run has no field on the axis")


def axial_rays(folder: Path, field: dict) -> dict[str, np.ndarray]:
    """Zemax's rays of that field at the image, by column of ``rays_at_image.csv``."""
    path = folder / "rays_at_image.csv"
    if not path.exists():
        raise NotKnown("the run has no rays")
    rays = [ray for ray in zemax.read_table(path) if ray["field"] == field["field"]]
    if len(rays) < FEWEST_RAYS:
        raise NotKnown(f"Zemax traced only {len(rays)} rays on the axis")
    names = ("px", "py", "X", "Y", "Z", "L", "M", "N", "ErrorCode", "vignetteCode")
    return {name: np.array([ray[name] for ray in rays], dtype=float) for name in names}


def gaussian_radius(system: dict) -> float | None:
    """The 1/e² radius of the beam in Zemax's pupil radii; None for a beam with no Gaussian
    apodization. Zemax's intensity is exp(-2 G ρ²), which is 1/e² at ρ = 1/√G."""
    factor = system.get("apodization_factor")
    if system.get("apodization") != "Gaussian" or not factor or factor <= 0:
        return None
    return 1.0 / math.sqrt(factor)


def raycrafter_definition_beam(folder: Path) -> Beam:
    """The on-axis beam's width by RayCrafter's definition, from a system folder of the Zemax
    output (``fields.csv``, ``system.json``, ``rays_at_image.csv``, and ``surfaces.csv`` or
    ``saved_by_zemax.zmx``).

    Raises
    ------
    NotKnown
        If the output does not show it, or the system is none of the three cases.
    """
    try:
        system = json.loads((folder / "system.json").read_text(encoding="utf-8"))
        field = axial_row(folder)
        if system["surfaces"][0]["thickness_mm"] is not None:
            raise NotKnown("the object is at a finite distance, so the light is no beam")
        rays = axial_rays(folder, field)
        gaussian = gaussian_radius(system)
        pupil_mm = float(field["entrance_pupil_diameter_mm"])
        if gaussian is not None:
            fans = axial_ray_fans(folder, field)
            kind, width_mm = GAUSSIAN, _gaussian_width_mm(rays, fans, gaussian, pupil_mm)
        elif np.any(rays["ErrorCode"] != 0):
            raise NotKnown("Zemax could not trace all of its rays on the axis")
        elif np.any(rays["vignetteCode"] != 0):
            kind, width_mm = CUT, _cut_width_mm(folder, system, rays)
        elif str(system.get("ray_aiming", "")).lower() == "real":
            kind, width_mm = FILLED_STOP, _filled_stop_width_mm(folder, field, rays)
        else:
            raise NotKnown("nothing cuts the beam and no stop is filled by real rays")
    except (FileNotFoundError, KeyError) as error:
        raise NotKnown(f"missing from Zemax's output: {error}") from error
    return Beam(kind, width_mm, pupil_mm, abs(float(field["effective_focal_length_mm"])))


def axial_ray_fans(folder: Path, field: dict) -> np.ndarray | None:
    """Zemax's two ray fans of that field: pupil coordinate and aberration (NaN where the ray is
    lost), one row per ray; None if the run made none. They are 0.02 of the pupil's radius apart,
    where the rings of ``rays_at_image.csv`` are 0.1 apart."""
    unit = next(key for key in field if key.startswith("field_y_")).removeprefix("field_y_")
    path = folder / f"field_{zemax.angle_label(0.0)}_{unit}" / "ray_fan_curves.csv"
    if not path.exists():
        return None
    return np.hstack([np.vstack(curve) for curve in zemax.curves(path).values()]).T


def _gaussian_width_mm(
    rays: dict[str, np.ndarray], fans: np.ndarray | None, radius: float, pupil_mm: float
) -> float:
    """The 1/e² diameter; refused where a ray within it is stopped (RayCrafter's width is then a
    smaller one), or where the pupil does not reach it. What happens to rays outside it does not
    matter.

    Where rays are lost farther out, the last ring within the 1/e² width may be well inside it, so
    the ray fans are asked for too: a cut that both miss makes the beam narrower by one step of
    the fans at most.
    """
    within = np.hypot(rays["px"], rays["py"]) <= radius
    lost = (rays["vignetteCode"] != 0) | (rays["ErrorCode"] != 0)
    if radius > 1 or np.any(lost[within]):
        raise NotKnown("the Gaussian beam is cut within its 1/e² width")
    if np.any(lost):
        if fans is None:
            raise NotKnown("rays are lost outside the 1/e² width, and no ray fan shows how near")
        if np.any(np.isnan(fans[np.abs(fans[:, 0]) <= radius, 1])):
            raise NotKnown("the Gaussian beam is cut within its 1/e² width")
    return radius * pupil_mm


def _filled_stop_width_mm(folder: Path, field: dict, rays: dict[str, np.ndarray]) -> float:
    """Twice the height of Zemax's outermost real ray at the first surface: the light of an
    axial field is parallel to the axis there."""
    first = next(
        (
            each
            for each in zemax.read_table(folder / "surfaces.csv")
            if each["field"] == field["field"] and each["surface"] == 1
        ),
        None,
    )
    if first is None or first["vignetted"] or abs(first["chief_L"]) + abs(first["chief_M"]) > 0:
        raise NotKnown("the first surface does not show the whole beam, parallel to the axis")
    if not math.isclose(np.hypot(rays["px"], rays["py"]).max(), 1.0, abs_tol=1e-9):
        raise NotKnown("no ray was traced at the pupil's edge")
    return 2.0 * float(first["max_radius_mm"])


def _cut_width_mm(folder: Path, system: dict, rays: dict[str, np.ndarray]) -> float:
    """The diameter of the circle with the area of the light that gets through, measured before
    the first surface.

    Guards: the rays, taken back, are parallel; every ray Zemax stopped, and no other, meets a
    closed part of an aperture; the polynomials go through the rays; no obstruction stands in the
    light (RayCrafter's f-number leaves obstructions out).
    """
    if not only_clear_apertures(system):
        raise NotKnown("an obstruction stands in the light")
    if np.any(rays["Z"] != 0):
        raise NotKnown("the image is not flat")
    try:
        light = Light.read(folder / "saved_by_zemax.zmx", system)
    except NotFollowed as error:
        raise NotKnown(f"its rays cannot be taken back ({error})") from error
    points = np.column_stack([rays["X"], rays["Y"], rays["Z"]])
    directions = np.column_stack([rays["L"], rays["M"], rays["N"]])
    if not light.source_spread(points, directions, math.inf) <= SOURCE_SPREAD:
        raise NotKnown("its rays, taken back, are not parallel")
    gap, places, _ = light.back(points, directions)
    stopped = rays["vignetteCode"] != 0
    if np.any(((gap > 0) == stopped) & (np.abs(gap) > EDGE_MM)):
        raise NotKnown("its saved apertures do not stop the rays Zemax stopped")
    fit = Polynomials.fit(
        rays["px"],
        rays["py"],
        np.column_stack([points[:, :2], directions, places[:, :2]]),
        FIT_DEGREE,
    )
    if fit.residual.max() > FIT_MM:
        raise NotKnown("no smooth surface goes through its rays")

    angle = 2 * np.pi * np.arange(HALF_LINES) / HALF_LINES

    def at(radius: np.ndarray) -> np.ndarray:
        return fit(radius * np.cos(angle), radius * np.sin(angle))

    def is_through(radius: np.ndarray) -> np.ndarray:
        found = at(radius)
        there = np.column_stack([found[:, :2], np.zeros(HALF_LINES)])
        return light.back(there, found[:, 2:5])[0] >= 0

    if not is_through(np.zeros(HALF_LINES)).all():
        raise NotKnown("the middle of the beam is stopped")
    inside, outside = np.zeros(HALF_LINES), np.ones(HALF_LINES)
    still_light = np.ones(HALF_LINES, dtype=bool)
    for radius in np.linspace(0, 1, STEPS + 1)[1:]:
        through = is_through(np.full(HALF_LINES, radius))
        outside[still_light & ~through] = radius
        still_light &= through
        inside[still_light] = radius
    for _ in range(HALVINGS):
        middle = (inside + outside) / 2
        through = is_through(middle)
        inside, outside = np.where(through, middle, inside), np.where(through, outside, middle)
    edge = at(inside)[:, 5:] - at(np.zeros(HALF_LINES))[:, 5:]
    return 2.0 * float(np.sqrt(np.mean(np.sum(edge**2, axis=1))))


def zemax_f_number_is_as_defined(folder: Path, f_number: float, basis: str) -> float:
    """How far (a ratio less 1) Zemax's printed f-number is from what its definition gives on
    Zemax's own numbers: for ``basis`` "image_space" the focal length over the entrance pupil's
    diameter, for "working" 1 / (2 n sin θ) of its real ray from the pupil's edge at the image."""
    field = axial_row(folder)
    if basis == "working":
        system = json.loads((folder / "system.json").read_text(encoding="utf-8"))
        rays = axial_rays(folder, field)
        edge = np.argmax(np.hypot(rays["px"], rays["py"]))
        sine = float(np.hypot(rays["L"][edge], rays["M"][edge]))
        expected = 1.0 / (2.0 * abs(system["surfaces"][-1]["index"]) * sine)
    else:
        focal_length_mm = abs(float(field["effective_focal_length_mm"]))
        expected = focal_length_mm / float(field["entrance_pupil_diameter_mm"])
    return abs(abs(f_number) / expected - 1.0)


def zernike_inside_circle(listing: Path, radius: float) -> tuple[np.ndarray, bool]:
    """Zernike Standard terms (waves, Z1 on) of Zemax's own wavefront inside a circle about the
    pupil's middle, and whether they are from its Wavefront Map.

    Zemax's 37 printed terms leave part of its wavefront out, so they do not say exactly what it is
    inside a smaller circle. Its Wavefront Map (``wavefront_map_grid.csv``) is the wavefront itself.
    37 terms are fitted to the map's points inside the circle, though RayCrafter gives 21: with 21
    alone, what they leave out gets into them, as the points do not fill the circle to its edge. On a
    plain trace of the Diesel2p, whose exact terms are known, 21 are wrong by 1.6e-4 waves and 37 by
    1.5e-6 (``tests/test_unit/test_zernike_inside_circle.py``).

    The map is used only if it is the wavefront of the printed terms: at each of its points inside
    the circle the two may differ by what Zemax prints as its terms' "Maximum fit error", no more.
    Off the axis Zemax spaces the map's columns differently (``wavefront_map_nodes``) and this does
    not hold. The printed terms are then read inside the circle (``zernike_on_smaller_circle``).

    Parameters
    ----------
    listing : pathlib.Path
        A field's ``zernike_standard.txt``; its map is beside it.
    radius : float
        The circle's radius, in Zemax's pupil radii.
    """
    printed = zemax.zernike_coefficients(listing)
    from_terms = zernike_on_smaller_circle(printed, radius)
    path = listing.parent / "wavefront_map_grid.csv"
    most = _MAXIMUM_FIT_ERROR.search(listing.read_text(encoding="utf-8"))
    if most is None or not path.exists():
        return from_terms, False
    values = zemax.grid(path)
    middle = len(values) // 2  # the chief ray's node; the pupil's edge is middle - 1 nodes away
    places = (np.arange(len(values)) - middle) / (middle - 1)
    x, y = np.meshgrid(places, places)
    inside = np.hypot(x, y) <= radius * (1 + 1e-9)
    x, y, waves = x[inside], y[inside], values[inside]
    apart = np.abs(waves - zernike_wave(printed)(x, y))
    if not np.all(apart <= float(most.group(1)) + PRINTED_WAVES):  # also where a point has no light
        return from_terms, False
    x, y = x / radius, y / radius
    terms = np.column_stack([zernike_wave(each)(x, y) for each in np.eye(ZERNIKE_TERMS)])
    return np.linalg.lstsq(terms, waves, rcond=None)[0], True


def zernike_on_smaller_circle(coefficients: np.ndarray, radius: float) -> np.ndarray:
    """Zernike Standard terms (waves, Z1 on) of the same wavefront over a smaller circle about
    the same middle, ``radius`` of the first one's.

    The wavefront the terms describe is read at points inside the smaller circle and all of the
    terms are fitted to it there. Zemax's 37 terms lose nothing: a smaller circle only mixes a
    term with those of lower order and the same angle, which are all among them.
    """
    terms = len(coefficients)
    rho, angle = np.meshgrid(np.sqrt((np.arange(20) + 0.5) / 20), 2 * np.pi * np.arange(40) / 40)
    x, y = (rho * np.cos(angle)).ravel(), (rho * np.sin(angle)).ravel()
    basis = np.column_stack([zernike_wave(one_term)(x, y) for one_term in np.eye(terms)])
    wavefront = zernike_wave(np.asarray(coefficients, dtype=float))(radius * x, radius * y)
    return np.linalg.lstsq(basis, wavefront, rcond=None)[0]
