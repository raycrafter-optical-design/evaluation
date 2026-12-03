"""Prepare a Zemax design and load it into Optiland, with the local patches Optiland needs.

The .ZMX is UTF-16; Optiland's reader expects UTF-8, so the prepared copy is UTF-8.

Surfaces that Zemax is set to ignore are taken out of the file (see ``load``).

**The patch of Optiland itself** (issue 1 in ``upstream/optiland_issues_found.md``, tracked in
evaluation#21; upstream: optiland/optiland PR #1109 fixes it on main for real rays, #1210 is
the paraxial path). In Optiland 0.6.3, ``ThinLensInteractionModel.interact_real_rays`` forces
the outgoing ray to have local N > 0. After a fold mirror (Zemax's negative thicknesses) rays
travel with N < 0, so an ideal (paraxial) lens sends them back the way they came.
``use_thin_lens_patch`` swaps in a version that keeps the direction of travel. Delete the patch
once a released Optiland has the fix.
"""

from __future__ import annotations

import re
from pathlib import Path

from optiland import backend as be
from optiland.fileio import load_zemax_file
from optiland.interactions.thin_lens_interaction_model import ThinLensInteractionModel

from evaluation_tools.from_zemax.zemax_glass import ignored_surfaces, zmx_text
from evaluation_tools.from_zemax.zemax_text import (
    drop_ignored_surfaces,
    expand_surface_tilts,
    set_galvo_angle,
)

# Optiland's own method, kept so that the patch can be switched off again.
_ORIGINAL_INTERACT_REAL_RAYS = ThinLensInteractionModel.interact_real_rays


def _interact_real_rays_fixed(self, rays):
    """Thin-lens refraction that works for rays travelling in either z sense.

    Optiland's version, with the sign of the ray's direction along z (``travel_sign``) kept
    instead of forced positive. L, M and N are the direction cosines, as in Optiland.
    """
    height_squared = rays.x**2 + rays.y**2
    # The optical path of an ideal lens: the path to its focus, less the axial one.
    rays.opd = rays.opd + self.f - be.copysign(be.sqrt(height_squared + self.f**2), self.f)
    index_before = self.material_pre.n(rays.w)
    index_after = self.material_post.n(rays.w)
    travel_sign = be.copysign(be.ones_like(rays.N), rays.N)
    L, M = rays.L / be.abs(rays.N), rays.M / be.abs(rays.N)
    if not be.isinf(self.f):
        # The ray heads for the point (L, M)*f in the back focal plane.
        L = L * self.f * index_before - rays.x
        M = M * self.f * index_before - rays.y
        N = travel_sign * self.f * index_after
        if self.f < 0:
            L, M, N = -L, -M, -N
    else:
        N = travel_sign * index_after / index_before
    rays.update()
    rays.L, rays.M, rays.N = L, M, N
    rays.normalize()
    return rays


def use_thin_lens_patch(patched: bool = True) -> None:
    """Switch the thin-lens patch on (or off, back to Optiland's own method) for every Optic.

    It replaces a method of Optiland's class, so it holds for the whole process, not for one
    loaded system.
    """
    ThinLensInteractionModel.interact_real_rays = (
        _interact_real_rays_fixed if patched else _ORIGINAL_INTERACT_REAL_RAYS
    )


def unfold_text(text: str) -> str:
    """Replace the 45-degree fold (COORDBRK, MIRROR, COORDBRK) by straight-through
    propagation. The mirror is planar, so this is optically identical, but it lets
    optiland's paraxial engine (pupils, ideal image height) work.

    Surfaces after the fold get their thickness sign flipped; the mirror becomes a
    dummy plane carrying the thickness of the second coordinate break.
    """
    head, *blocks = re.split(r"(?m)^(?=SURF \d+)", text)
    tail_split = re.split(r"(?m)^(?=DMFS|BLNK|MNCA|TOL |MNUM)", blocks[-1], maxsplit=1)
    blocks[-1] = tail_split[0]
    tail = tail_split[1] if len(tail_split) > 1 else ""

    def thickness(surface: str) -> float:
        """The surface's thickness (Zemax's DISZ, mm)."""
        return float(re.search(r"(?m)^\s+DISZ (\S+)", surface).group(1))

    def with_thickness(surface: str, thickness_mm: float) -> str:
        return re.sub(r"(?m)^(\s+DISZ )\S+", lambda m: f"{m.group(1)}{thickness_mm!r}", surface)

    kept, after_fold = [], False
    for surface in blocks:
        if re.search(r"(?m)^\s+TYPE COORDBRK", surface):
            if after_fold:  # second coordinate break: carry its thickness onto the mirror dummy
                kept[-1] = with_thickness(kept[-1], abs(thickness(surface)))
            continue
        if re.search(r"(?m)^\s+GLAS MIRROR", surface):
            surface = re.sub(r"(?m)^\s+GLAS MIRROR.*\n", "", surface)
            surface = re.sub(r"(?m)^(\s+COMM).*\n", "", surface)
            surface = surface.replace(
                "  TYPE STANDARD", "  COMM fold mirror (unfolded)\n  TYPE STANDARD", 1
            )
            after_fold = True
            kept.append(surface)
            continue
        if after_fold:
            # After the mirror Zemax's thicknesses are negative; straight through, positive.
            surface = with_thickness(surface, -thickness(surface) or 0.0)
        kept.append(surface)
    kept = [re.sub(r"^SURF \d+", f"SURF {number}", surface) for number, surface in enumerate(kept)]
    return head + "".join(kept) + tail


def load(
    zmx_source: Path,
    work_dir: Path,
    patched: bool = True,
    unfolded: bool = False,
    galvo_angle_deg: float | None = None,
    suffix: str = "",
):
    """Load ``zmx_source`` into Optiland; intermediate .zmx files are written to ``work_dir``.

    Parameters
    ----------
    zmx_source : pathlib.Path
        The design's ``.ZMX``, as Zemax saved it (UTF-16).
    work_dir : pathlib.Path
        Where the prepared copies go.
    patched : bool
        Use the thin-lens patch (see the module's docstring); False runs Optiland as released.
    unfolded : bool
        Replace the fold mirror by straight-through propagation (``unfold_text``).
    galvo_angle_deg : float, optional
        Write this galvo tilt (degrees) into the file, with its pickups, before loading.
        Optiland reads multi-configuration files as configuration 1 only.
    suffix : str
        Appended to the intermediate file names, so several configurations can coexist.

    ``SCBD`` surface tilts are always expanded into coordinate breaks, and surfaces set to be
    ignored are always taken out (see ``zemax_text``).
    """
    use_thin_lens_patch(patched)
    prepared = prepare_zmx(zmx_source, work_dir, unfolded, galvo_angle_deg, suffix)
    # Optiland traces surfaces that Zemax is set to ignore (evaluation#48), so they are taken
    # out here, and not in prepare_zmx: RayCrafter reads the flag itself.
    text = prepared.read_text(encoding="utf-8")
    ignored = ignored_surfaces(text.encode("utf-8"))
    if ignored:
        prepared.write_text(drop_ignored_surfaces(text, ignored), encoding="utf-8")
    return load_zemax_file(str(prepared))


def prepare_zmx(
    zmx_source: Path,
    work_dir: Path,
    unfolded: bool = False,
    galvo_angle_deg: float | None = None,
    suffix: str = "",
) -> Path:
    """Write the copy of a Zemax file that gets loaded, into ``work_dir``, and return it.

    The copy is UTF-8, with ``SCBD`` surface tilts expanded into coordinate breaks, a galvo
    angle set if asked for, and the fold mirror removed if ``unfolded``. Both Optiland
    (``load``) and RayCrafter (``analyze_raycrafter``) read files prepared here, so the
    preparation is written only once. Parameters are as for ``load``.
    """
    stem = zmx_source.stem
    text = zmx_text(zmx_source.read_bytes())  # UTF-16 from Zemax; the lens_vault files are ASCII
    if galvo_angle_deg is not None:
        text = set_galvo_angle(text, galvo_angle_deg)
    text = expand_surface_tilts(text)
    path = work_dir / f"{stem}{suffix}_utf8.zmx"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if unfolded:
        unfolded_path = path.with_name(f"{stem}{suffix}_unfolded.zmx")
        unfolded_path.write_text(unfold_text(path.read_text(encoding="utf-8")), encoding="utf-8")
        path = unfolded_path
    return path
