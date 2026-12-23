"""Optiland's plane-reference wavefront against Zemax's afocal image space (part of
``compare_optiland``).

``own_fields_afocal`` is the design's own file with "Afocal Image Space" ticked. Optiland has no
such setting on the system; its wavefront analyses take ``afocal=True``.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from optiland.wavefront import ZernikeOPD

from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.compare_optiland_wavefront import rms_wavefront, same_ray_opd
from evaluation_tools.from_zemax.load_system import load
from evaluation_tools.from_zemax.optiland_output import save, to_np
from evaluation_tools.plot_style import OPTILAND_COLOUR, OPTILAND_SECOND_COLOUR, ZEMAX_MARKS

SYSTEM = "own_fields_afocal"


def compare_afocal(design_dir: Path, source: Path, work: Path) -> tuple[dict, str]:
    """The numbers for the JSON, and the figure's path.

    Every difference is given twice: as Optiland comes, and with its sign turned, which tells a
    sign convention from a wrong wavefront. Only a design on axis alone can be compared so far.
    """
    folder = zemax.reference_folder(design_dir) / SYSTEM
    numbers = zemax.read_table(folder / "fields.csv")
    if len(numbers) != 1 or zemax.field_values(numbers)[0] != 0:
        raise NotImplementedError("the afocal comparison handles one field, on the axis")
    op = load(source, work, suffix=f"_{SYSTEM}")
    description = json.loads((folder / "system.json").read_text(encoding="utf-8"))
    if not description["afocal_image_space"]:
        raise ValueError(f"{folder} is not afocal")
    wavelength = op.primary_wavelength
    rays = zemax.rays_by(folder / "rays_at_image.csv", "field")[numbers[0]["field"]]
    details = zemax.field_folder(design_dir, SYSTEM, 0.0, zemax.field_unit(numbers))
    coefficients = zemax.zernike_coefficients(details / "zernike_standard.txt")

    opd = same_ray_opd(op, 0.0, rays, afocal=True)
    zernikes = to_np(
        ZernikeOPD(
            op, (0, 0), wavelength, zernike_type="noll", num_terms=len(coefficients), afocal=True
        ).coeffs
    )
    result = {
        "opd_worst_difference_waves": float(np.max(np.abs(opd - rays["opd"]))),
        "opd_sign_turned_worst_difference_waves": float(np.max(np.abs(-opd - rays["opd"]))),
        "zernike_worst_difference_waves": float(np.max(np.abs(zernikes - coefficients))),
        "zernike_sign_turned_worst_difference_waves": float(
            np.max(np.abs(-zernikes - coefficients))
        ),
        "zemax_opd_rms_waves": zemax.rms_opd_waves(rays),
        "zemax_largest_zernike_waves": zemax.largest_zernike_waves(coefficients),
        "rms_wavefront_zemax_waves": numbers[0]["rms_wavefront_centroid_waves"],
        "rms_wavefront_optiland_waves": rms_wavefront(op, 0.0, afocal=True),
    }
    default = same_ray_opd(op, 0.0, rays)
    return result, figure(rays, default, opd)


def figure(rays: dict[str, np.ndarray], default: np.ndarray, afocal: np.ndarray) -> str:
    """OPD of Zemax's rays against their distance from the pupil's centre."""
    radius = np.hypot(rays["px"], rays["py"])
    order = np.argsort(radius)
    figure_, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    axes[0].plot(
        radius[order], default[order], color=OPTILAND_COLOUR, lw=2, label="Optiland, default"
    )
    axes[0].plot(
        radius[order],
        -afocal[order],
        color=OPTILAND_SECOND_COLOUR,
        lw=2,
        ls="--",
        label="Optiland, afocal, sign turned",
    )
    axes[0].plot(
        radius[order][::12],
        rays["opd"][order][::12],
        **ZEMAX_MARKS,
        label="Zemax, afocal",
    )
    axes[0].set_ylabel("OPD (waves)")
    axes[1].plot(radius[order], (default - rays["opd"])[order], color=OPTILAND_COLOUR, lw=2)
    axes[1].set_ylabel("Optiland default - Zemax (waves)")
    for ax in axes:
        ax.set_xlabel("Pupil radius")
        ax.grid(color="#e5e5e5", lw=0.8)
    axes[0].legend(fontsize=8, frameon=False)
    figure_.tight_layout()
    return save(figure_, "zemax_afocal_wavefront")
