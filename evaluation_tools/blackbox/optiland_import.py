"""Put a black box surrogate into a pure Optiland system (evaluation #32).

The lens is one Optiland surface: a flat plane at the surrogate's input plane whose
*interaction model* is the surrogate. It hands on the emerging ray **referred back to its own
plane** (the point from which a straight line gives the ray on the output plane), with the optical
path reduced to match, so that Optiland's ordinary propagation to the next surface, an output
plane in air, arrives at the right point with the right path. Paraxial rays are treated the same
way, with the fit's on-axis matrix. No part of Optiland is patched.

Limits: the lens can only be traced forwards, and only at the surrogate's own wavelengths.
"""

from __future__ import annotations

import numpy as np
from optiland.interactions.base import BaseInteractionModel
from optiland.optic import Optic

from evaluation_tools.blackbox.surrogate_file import Surrogate


class BlackBoxInteraction(BaseInteractionModel):
    """What a black box surrogate does to a ray arriving at its input plane.

    A ray the lens blocks keeps the numbers of the polynomials with its intensity set to zero, as
    an Optiland aperture does. A ray outside the sampled domain, about which the surrogate says
    nothing, becomes NaN.
    """

    def __init__(self, parent_surface, surrogate: Surrogate) -> None:
        super().__init__(parent_surface=parent_surface, is_reflective=False)
        self.surrogate = surrogate

    def interact_real_rays(self, rays):
        """Replace each ray by the emerging one, referred to this surface's plane."""
        length = self.surrogate.output_plane_z_mm
        incoming = np.column_stack([rays.x, rays.y, rays.L, rays.M]).astype(float)
        wavelengths = np.broadcast_to(np.asarray(rays.w, dtype=float), len(incoming))
        if np.any(np.asarray(rays.N)[np.isfinite(rays.N)] <= 0):
            raise ValueError("a black box surrogate can only be traced forwards")
        out = np.full_like(incoming, np.nan)
        path = np.full(len(incoming), np.nan)
        blocked = np.ones(len(incoming), bool)
        inside = self.surrogate.invariants.inside(incoming)
        for um in np.unique(wavelengths[inside]):
            chosen = inside & (wavelengths == um)
            entry = self.surrogate.at(float(um))
            out[chosen], path[chosen] = entry.transfer(incoming[chosen])
            blocked[chosen] = entry.clipping.blocked(incoming[chosen])
        cos_z = np.sqrt(1.0 - (out[:, 2:] ** 2).sum(1))
        rays.x = out[:, 0] - length * out[:, 2] / cos_z
        rays.y = out[:, 1] - length * out[:, 3] / cos_z
        rays.L, rays.M, rays.N = out[:, 2], out[:, 3], cos_z
        rays.opd = rays.opd + path - length / cos_z
        rays.i = np.where(blocked, 0.0, rays.i)
        return rays

    def interact_paraxial_rays(self, rays):
        """The fit's on-axis matrix, referred to this surface's plane in the same way."""
        um = float(np.ravel(rays.w)[0]) if np.size(rays.w) else rays.w
        (a, b), (c, d) = self.surrogate.at(um).transfer.paraxial_matrix()
        length = self.surrogate.output_plane_z_mm
        height, slope = rays.y, rays.u
        rays.u = c * height + d * slope
        rays.y = a * height + b * slope - length * rays.u
        return rays

    def flip(self) -> None:
        """Not available: the surrogate is fitted in one direction only."""
        raise NotImplementedError("a black box surrogate can only be traced forwards")


def build_optic(
    surrogate: Surrogate,
    entrance_pupil_mm: float,
    field_angles_deg: list[float],
    primary_um: float,
) -> Optic:
    """The lens alone, object at infinity, with the stop on the input plane.

    Surfaces: 0 object, 1 the black box (stop, on the input plane), 2 the output plane, 3 image.
    """
    optic = Optic()
    optic.surfaces.add(index=0, thickness=np.inf)
    optic.surfaces.add(index=1, thickness=surrogate.output_plane_z_mm, is_stop=True)
    optic.surfaces.add(index=2, thickness=surrogate.image_z_mm - surrogate.output_plane_z_mm)
    optic.surfaces.add(index=3)
    box = optic.surfaces[1]
    box.interaction_model = BlackBoxInteraction(box, surrogate)
    box.comment = f"black box: {surrogate.name}"

    optic.set_aperture("EPD", entrance_pupil_mm)
    optic.fields.set_type("angle")
    for angle in field_angles_deg:
        optic.fields.add(y=angle)
    for entry in surrogate.wavelengths:
        optic.wavelengths.add(entry.um, is_primary=abs(entry.um - primary_um) < 1e-6)
    return optic
