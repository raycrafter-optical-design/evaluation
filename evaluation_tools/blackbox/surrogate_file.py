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
# A file with separate wavelength bands (``Surrogate.bands``) is version 2, so that a reader of
# version 1 refuses it instead of interpolating across the gap between the bands
FORMAT_VERSION_BANDS = 2
WAVELENGTH_TOLERANCE_UM = 1e-6  # closer than this is the file's own wavelength
# Between the file's wavelengths each coefficient is a least-squares sum of these powers of the
# wavelength in um, the shape of a glass's dispersion. Held-out wavelengths came out as well as
# fitted ones (261204); splines and polynomials in 1 / wavelength did not
INTERPOLATION_POWERS = (-8, -6, -4, -2, 0, 2, 4, 6)
INTERPOLATION_FEWEST = 12  # wavelengths a file needs before anything is interpolated
# For a file whose wavelengths are fitted in separate bands (``Band``): the wider basis a band
# may use, which follows a flint glass's dispersion towards the blue to about 100 times better
# (evaluation #26: a synthetic Sellmeier test in ``tests/test_unit/test_blackbox_bands.py``)
INTERPOLATION_POWERS_WIDE = (-12, -10, -8, -6, -4, -2, 0, 2, 4, 6, 8)


@dataclass(frozen=True)
class Band:
    """A run of wavelengths, ``low_um`` to ``high_um``, interpolated on their own with ``powers``.

    A wavelength between two bands is in neither: the file cannot give it.
    """

    low_um: float
    high_um: float
    powers: tuple[int, ...] = INTERPOLATION_POWERS

    def holds(self, wavelength_um: float) -> bool:
        """Whether ``wavelength_um`` is within the band (the ends included)."""
        return (
            self.low_um - WAVELENGTH_TOLERANCE_UM
            <= wavelength_um
            <= (self.high_um + WAVELENGTH_TOLERANCE_UM)
        )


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
    # None: one band of every wavelength with ``INTERPOLATION_POWERS`` (what a file without
    # an ``interpolation`` block means, and what RayCrafter reads at present)
    bands: list[Band] | None = None

    def band_wavelengths(self, wavelength_um: float) -> tuple[list[Wavelength], tuple[int, ...]]:
        """The wavelengths of the band that holds ``wavelength_um``, and its powers; an empty
        list if no band does (a gap between bands)."""
        if self.bands is None:
            return self.wavelengths, INTERPOLATION_POWERS
        for band in self.bands:
            if band.holds(wavelength_um):
                inside = [w for w in self.wavelengths if band.holds(w.um)]
                return inside, band.powers
        return [], INTERPOLATION_POWERS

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
        in_band, powers = self.band_wavelengths(wavelength_um)
        held = [entry.um for entry in in_band]
        if len(held) < INTERPOLATION_FEWEST or not min(held) < wavelength_um < max(held):
            listed = ", ".join(f"{entry.um:g}" for entry in self.wavelengths)
            raise ValueError(
                f"{self.name} has no wavelength {wavelength_um:g} um and cannot interpolate it "
                f"(it has {listed})"
            )
        return interpolate(in_band, wavelength_um, powers)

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
            "version": FORMAT_VERSION if self.bands is None else FORMAT_VERSION_BANDS,
            "name": self.name,
            "provenance": self.provenance,
            "source": self.source,
            "domain": {"radius_mm": self.invariants.radius_mm, "sine": self.invariants.sine},
            "geometry": {
                "lens_front_z_mm": self.lens_front_z_mm,
                "output_plane_z_mm": self.output_plane_z_mm,
                "image_z_mm": self.image_z_mm,
            },
            **self._interpolation_block(),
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

    def _interpolation_block(self) -> dict[str, Any]:
        """The ``interpolation`` entry of the file: only where there are bands, so that a file
        of one band is the file of format version 1 it always was."""
        if self.bands is None:
            return {}
        return {
            "interpolation": {
                "bands": [
                    {"um": [band.low_um, band.high_um], "powers": list(band.powers)}
                    for band in self.bands
                ]
            }
        }


def interpolate(
    wavelengths: list[Wavelength],
    wavelength_um: float,
    interpolation_powers: tuple[int, ...] = INTERPOLATION_POWERS,
) -> Wavelength:
    """The ray transfer between sampled wavelengths; the clipping is the nearest one's.

    Each coefficient is the least-squares sum of ``um**p`` for ``p`` in ``interpolation_powers``.
    The solve is done as RayCrafter does it (``raycrafter.core.black_box``, columns unscaled), so
    that the leave-one-out error measured here is the one a RayCrafter user gets.
    """

    def powers(um: np.ndarray) -> np.ndarray:
        return np.column_stack([um**p for p in interpolation_powers])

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
    if content.get("format") != FORMAT_NAME or content.get("version") not in (
        FORMAT_VERSION,
        FORMAT_VERSION_BANDS,
    ):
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
    bands = None
    if "interpolation" in content:
        bands = [
            Band(band["um"][0], band["um"][1], tuple(band["powers"]))
            for band in content["interpolation"]["bands"]
        ]
    return Surrogate(
        name=content["name"],
        provenance=content["provenance"],
        source=content["source"],
        invariants=invariants,
        wavelengths=wavelengths,
        bands=bands,
        **content["geometry"],
    )
