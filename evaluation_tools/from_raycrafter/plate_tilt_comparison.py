"""A tilted flat plate in a converging beam: RayCrafter against Zemax (raycrafter #425).

For a design whose ``design.json`` has ``"compare_plate_tilt": true``
(``plate_tilt_45deg_about_y`` and ``plate_tilt_30deg_about_x``). Zemax's side is the ordinary run
of ``make_zemax_reference.py`` (nothing is added to it): ``fields.csv`` (the chief ray's landing
point on the image), ``rays_at_image.csv`` (every ray's position) and the field's
``zernike_standard.txt``. What is compared, for the one on-axis field:

* **The chief ray's landing point** (x, y; mm): the plate's sideways shift. The ordinary rows read
  y only, and a plate tilted about y shifts the beam in x.
* **The RMS spot radius and the x and y widths** (RMS about the centroid, mm), over Zemax's
  hexapolar grid of rays and RayCrafter's own hexapolar spot of the same rings, so that both tools
  weigh the pupil alike. The two widths differ because of the plate's astigmatism.
* **The Zernike coefficients of defocus (Z4) and astigmatism (Z5, Z6)**, in waves, in Zemax's
  Standard ordering. RayCrafter gives no Zernike coefficients of its own: they are Optiland's fit
  (``ZernikeOPD``, Noll ordering, which is Zemax's for these terms) to the Optiland system
  RayCrafter builds from the bench. Each is also given with its sign turned, so that a sign
  convention shows as such and not as a wrong wavefront.

Nothing is reimplemented: RayCrafter's numbers are ``Bench.summary``'s and ``Bench.spots``'s.
"""

from __future__ import annotations

import contextlib
import warnings
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
from optiland.paraxial_path import ParaxialDomainWarning
from optiland.wavefront import ZernikeOPD
from raycrafter import Bench
from raycrafter.core.optic_builder import build_optic

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.blocked_rays import through
from evaluation_tools.from_zemax import zemax_reference as zemax

SYSTEM = "as_exported"
DEFAULT_RINGS = 20  # the rings of ``zemax_analyses.json``
ZERNIKE_TERMS = 37  # as many as Zemax's file lists
# Zemax's Standard ordering (1-based): defocus, then astigmatism at 45 degrees and at 0.
ZERNIKE_NAMES = {4: "Z4 (defocus)", 5: "Z5 (astigmatism, sin 2A)", 6: "Z6 (astigmatism, cos 2A)"}


@contextlib.contextmanager
def first_order_warning_ignored() -> Iterator[None]:
    """Ignore Optiland's warning that its scalar first-order results take a tilted plate as
    straight. They are the paraxial values (RayCrafter's own docs say so for its readouts) and,
    for the Zernike fit, the exit pupil that places the reference sphere; the rays themselves are
    traced exactly. How far the reference sphere matters is what the comparison with Zemax's
    coefficients shows."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ParaxialDomainWarning)
        yield


def asks_for_plate_tilt(design_dir: Path) -> bool:
    """Whether the design's ``design.json`` asks for the comparison (``"compare_plate_tilt"``)."""
    path = design_dir / "design.json"
    return path.exists() and bool(load_json(path).get("compare_plate_tilt"))


def spot_widths_mm(x_mm: np.ndarray, y_mm: np.ndarray) -> dict[str, float]:
    """The RMS radius and the RMS x and y widths about the centroid, of rays of equal weight."""
    x_mm, y_mm = x_mm - x_mm.mean(), y_mm - y_mm.mean()
    return {
        "rms_radius_mm": float(np.sqrt(np.mean(x_mm**2 + y_mm**2))),
        "x_width_mm": float(np.sqrt(np.mean(x_mm**2))),
        "y_width_mm": float(np.sqrt(np.mean(y_mm**2))),
    }


def zemax_rings(design_dir: Path) -> int:
    """The hexapolar rings of Zemax's spot diagram (20 before a run), as the run was made."""
    path = zemax.reference_folder(design_dir) / "run.json"
    if not path.exists():
        return DEFAULT_RINGS
    return int(load_json(path)["settings"]["sampling"]["ray_rings"])


def zemax_numbers(design_dir: Path) -> dict[str, Any] | None:
    """What Zemax gives for the on-axis field, or None before a run.

    Returns
    -------
    dict or None
        ``chief_x_mm``, ``chief_y_mm``, the spot's ``rms_radius_mm``, ``x_width_mm`` and
        ``y_width_mm`` (of the rays it traced, all of which must get through), ``rings`` (those
        of the grid), ``zernike`` ({term number: waves}) and ``source`` (the files read).
    """
    folder = zemax.reference_folder(design_dir) / SYSTEM
    if not (folder / "fields.csv").exists():
        return None
    numbers = zemax.read_table(folder / "fields.csv")
    if len(numbers) != 1 or zemax.field_values(numbers)[0] != 0:
        raise NotImplementedError("the plate comparison handles one field, on the axis")
    traced = zemax.rays_by(folder / "rays_at_image.csv", "field")[numbers[0]["field"]]
    if not through(traced).all():
        raise ValueError("Zemax stopped rays: the plate comparison expects a beam that is not cut")
    details = zemax.field_folder(design_dir, SYSTEM, 0.0, zemax.field_unit(numbers))
    coefficients = zemax.zernike_coefficients(details / "zernike_standard.txt")
    return {
        "chief_x_mm": numbers[0]["chief_x_mm"],
        "chief_y_mm": numbers[0]["chief_y_mm"],
        **spot_widths_mm(traced["X"], traced["Y"]),
        "rings": zemax_rings(design_dir),
        "zernike": {term: float(coefficients[term - 1]) for term in ZERNIKE_NAMES},
        "source": f"{SYSTEM}/fields.csv, rays_at_image.csv and {details.name}/zernike_standard.txt",
    }


def raycrafter_zernike(bench: Bench) -> dict[int, float]:
    """Optiland's Zernike fit (waves) to the system RayCrafter builds for the bench, as
    ``{term number: coefficient}`` for the terms of ``ZERNIKE_NAMES``."""
    optic = build_optic(bench.state())
    with first_order_warning_ignored():
        fit = ZernikeOPD(
            optic, (0, 0), optic.primary_wavelength, zernike_type="noll", num_terms=ZERNIKE_TERMS
        )
    coefficients = np.asarray(fit.coeffs, dtype=float)
    return {term: float(coefficients[term - 1]) for term in ZERNIKE_NAMES}


def compare_plate_tilt(design_dir: Path, bench: Bench) -> dict[str, Any] | None:
    """RayCrafter's numbers for the tilted plate, beside Zemax's; None if the design does not ask.

    Parameters
    ----------
    design_dir : pathlib.Path
        A design made in RayCrafter.
    bench : raycrafter.Bench
        Its bench, with its one on-axis field.

    Returns
    -------
    dict or None
        ``raycrafter`` (the numbers described in the module docstring), ``zemax`` (the same, with
        ``source``) unless Zemax has not been run (``not_run`` says so), and the worst
        differences: ``chief_ray_worst_mm``, ``chief_ray_sign_turned_worst_mm`` (RayCrafter's
        landing point with its sign turned: a sign slip, not a different shift), the relative
        differences ``rms_radius_percent``, ``x_width_percent`` and ``y_width_percent``, and for
        the Zernike terms ``zernike_worst_waves`` and ``zernike_sign_turned_worst_waves``.
    """
    if not asks_for_plate_tilt(design_dir):
        return None
    plate = next(element for element in bench.elements if element.is_window)
    with first_order_warning_ignored():
        chief_x_mm, chief_y_mm = bench.summary().chief_ray_image_mm[0]
        spot = bench.spots(rings=zemax_rings(design_dir))[0]  # the drawn rays, about the centroid
    theirs = zemax_numbers(design_dir)
    ours: dict[str, Any] = {
        "chief_x_mm": float(chief_x_mm),
        "chief_y_mm": float(chief_y_mm),
        **spot_widths_mm(np.asarray(spot.x), np.asarray(spot.y)),
        "rings": zemax_rings(design_dir),
        "zernike": raycrafter_zernike(bench),
    }
    result: dict[str, Any] = {
        "plate": {
            "tilt_x_deg": plate.tilt_x_deg,
            "tilt_y_deg": plate.tilt_y_deg,
            "thickness_mm": plate.thickness_mm,
            "material": plate.window_material,
        },
        "raycrafter": ours,
    }
    if theirs is None:
        result["not_run"] = "Zemax has not been run on this design"
        return result
    result["zemax"] = theirs
    chief_ours = np.array([ours["chief_x_mm"], ours["chief_y_mm"]])
    chief_theirs = np.array([theirs["chief_x_mm"], theirs["chief_y_mm"]])
    result["chief_ray_worst_mm"] = float(np.max(np.abs(chief_ours - chief_theirs)))
    result["chief_ray_sign_turned_worst_mm"] = float(np.max(np.abs(-chief_ours - chief_theirs)))
    for name in ("rms_radius", "x_width", "y_width"):
        result[f"{name}_percent"] = float(
            100 * abs(ours[f"{name}_mm"] - theirs[f"{name}_mm"]) / theirs[f"{name}_mm"]
        )
    terms = list(ZERNIKE_NAMES)
    mine = np.array([ours["zernike"][term] for term in terms])
    others = np.array([theirs["zernike"][term] for term in terms])
    result["zernike_worst_waves"] = float(np.max(np.abs(mine - others)))
    result["zernike_sign_turned_worst_waves"] = float(np.max(np.abs(-mine - others)))
    return result
