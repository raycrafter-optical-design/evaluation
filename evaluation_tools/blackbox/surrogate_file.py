"""The black box surrogate file (evaluation #30): writing and reading it.

The format is described in ``FORMAT.md`` beside this module.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.blackbox.ray_transfer import Clipping, Invariants, RayTransfer

FORMAT_NAME = "blackbox-ray-transfer"
FORMAT_VERSION = 1
WAVELENGTH_TOLERANCE_UM = 1e-6  # closer than this is the file's own wavelength
# Between the file's wavelengths each coefficient is a least-squares sum of these powers of the
# wavelength in um, the shape of a glass's dispersion. Held-out wavelengths came out as well as
# fitted ones (261204); splines and polynomials in 1 / wavelength did not
INTERPOLATION_POWERS = (-8, -6, -4, -2, 0, 2, 4, 6)
INTERPOLATION_FEWEST = 12  # wavelengths a file needs before anything is interpolated


@dataclass
class Wavelength:
    """The surrogate at one wavelength."""

    um: float
    transfer: RayTransfer
    clipping: Clipping
    fit_error: dict[str, Any]


@dataclass
class Surrogate:
    """A black box lens as read from, or to be written to, a surrogate file.

    ``z`` positions are measured along the axis from the input plane.
    """

    name: str
    provenance: str
    source: dict[str, Any]
    invariants: Invariants
    output_plane_z_mm: float
    lens_front_z_mm: float
    image_z_mm: float
    wavelengths: list[Wavelength]

    def at(self, wavelength_um: float) -> Wavelength:
        """The surrogate at ``wavelength_um``: the file's own entry, or one interpolated.

        Raises
        ------
        ValueError
            If the file has no such wavelength and cannot interpolate it: it lies outside the
            file's wavelengths, or the file has fewer than ``INTERPOLATION_FEWEST``.
        """
        for entry in self.wavelengths:
            if abs(entry.um - wavelength_um) <= WAVELENGTH_TOLERANCE_UM:
                return entry
        held = [entry.um for entry in self.wavelengths]
        if len(held) < INTERPOLATION_FEWEST or not min(held) < wavelength_um < max(held):
            listed = ", ".join(f"{um:g}" for um in held)
            raise ValueError(
                f"{self.name} has no wavelength {wavelength_um:g} um and cannot interpolate it "
                f"(it has {listed})"
            )
        return interpolate(self.wavelengths, wavelength_um)

    def trace(
        self, rays: np.ndarray, wavelength_um: float
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Take ``rays`` (n, 4: x_mm, y_mm, l, m) from the input plane to the output plane.

        Returns
        -------
        tuple of numpy.ndarray
            The rays there (n, 4), the optical path in mm (n,), and which rays are good (n,):
            inside the sampled domain and not blocked. The numbers of the others are NaN.
        """
        entry = self.at(wavelength_um)
        good = self.invariants.inside(rays)
        good[good] = ~entry.clipping.blocked(rays[good])
        out = np.full((len(rays), 4), np.nan)
        path = np.full(len(rays), np.nan)
        if good.any():
            out[good], path[good] = entry.transfer(rays[good])
        return out, path, good

    def paraxial(self, wavelength_um: float) -> dict[str, float]:
        """First-order numbers at ``wavelength_um``, from the fit's own on-axis matrix."""
        (a, b), (c, d) = self.at(wavelength_um).transfer.paraxial_matrix()
        efl = -1.0 / c
        back_focus_z = self.output_plane_z_mm - a / c
        front_focus_z = d / c
        return {
            "effective_focal_length_mm": float(efl),
            "back_focal_point_z_mm": float(back_focus_z),
            "front_focal_point_z_mm": float(front_focus_z),
            "rear_principal_plane_z_mm": float(back_focus_z - efl),
            "front_principal_plane_z_mm": float(front_focus_z + efl),
            # The image of the input plane, which is the entrance pupil of the file sampled
            "exit_pupil_z_mm": float(self.output_plane_z_mm - b / d),
        }

    def write(self, path: Path) -> None:
        """Write the surrogate file."""
        content = {
            "format": FORMAT_NAME,
            "version": FORMAT_VERSION,
            "name": self.name,
            "provenance": self.provenance,
            "source": self.source,
            "domain": {"radius_mm": self.invariants.radius_mm, "sine": self.invariants.sine},
            "geometry": {
                "lens_front_z_mm": self.lens_front_z_mm,
                "output_plane_z_mm": self.output_plane_z_mm,
                "image_z_mm": self.image_z_mm,
            },
            "wavelengths": [
                {
                    "um": entry.um,
                    "transfer": {
                        "order": entry.transfer.order,
                        **{k: v.tolist() for k, v in entry.transfer.coefficients.items()},
                    },
                    "clipping": {
                        "order": entry.clipping.order,
                        "coefficients": entry.clipping.coefficients.tolist(),
                        "floor": entry.clipping.floor.tolist(),
                    },
                    "paraxial": self.paraxial(entry.um),
                    "fit_error": entry.fit_error,
                }
                for entry in self.wavelengths
            ],
        }
        path.write_text(json.dumps(content, indent=1), encoding="utf-8")


def interpolate(wavelengths: list[Wavelength], wavelength_um: float) -> Wavelength:
    """The ray transfer between sampled wavelengths; the clipping is the nearest one's."""

    def powers(um: np.ndarray) -> np.ndarray:
        return np.column_stack([um**p for p in INTERPOLATION_POWERS])

    sampled = np.array([entry.um for entry in wavelengths])
    wanted = powers(np.array([wavelength_um]))[0]
    first = wavelengths[0].transfer
    coefficients = {}
    for key in first.coefficients:
        table = np.array([entry.transfer.coefficients[key] for entry in wavelengths])
        coefficients[key] = wanted @ np.linalg.lstsq(powers(sampled), table, rcond=None)[0]
    nearest = wavelengths[int(np.argmin(np.abs(sampled - wavelength_um)))]
    transfer = RayTransfer(first.invariants, first.order, coefficients)
    return Wavelength(wavelength_um, transfer, nearest.clipping, {})


def read(path: Path) -> Surrogate:
    """Read a surrogate file.

    Raises
    ------
    ValueError
        If the file is not a surrogate file of a version this reads.
    """
    content = json.loads(path.read_text(encoding="utf-8"))
    if content.get("format") != FORMAT_NAME or content.get("version") != FORMAT_VERSION:
        raise ValueError(f"{path} is not a {FORMAT_NAME} file of version {FORMAT_VERSION}")
    invariants = Invariants(content["domain"]["radius_mm"], content["domain"]["sine"])
    wavelengths = []
    for entry in content["wavelengths"]:
        transfer, clipping = entry["transfer"], entry["clipping"]
        coefficients = {k: np.array(transfer[k]) for k in ("position", "direction", "path")}
        wavelengths.append(
            Wavelength(
                um=entry["um"],
                transfer=RayTransfer(invariants, transfer["order"], coefficients),
                clipping=Clipping(
                    invariants,
                    clipping["order"],
                    np.array(clipping["coefficients"]),
                    np.array(clipping["floor"]),
                ),
                fit_error=entry["fit_error"],
            )
        )
    return Surrogate(
        name=content["name"],
        provenance=content["provenance"],
        source=content["source"],
        invariants=invariants,
        wavelengths=wavelengths,
        **content["geometry"],
    )
