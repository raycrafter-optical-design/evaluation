"""Optiland's wavefront, PSF and MTF against our own Zemax run (part of ``compare_optiland``).

Optiland's default reference for a wavefront is the chief ray's sphere about the exit pupil.
Where it refuses a system (an exit pupil at infinity), the refusal is recorded and the numbers
are taken with ``strategy="centroid"``, which a user can ask for.

With an apodized pupil (a Gaussian beam), Zemax weights its RMS wavefront (``RWCE``) by the
amplitude at each pupil point and its RMS spot (``RSCE``) by the intensity, and takes the Strehl
ratio against the diffraction-limited PSF of the same apodized pupil (checked on the black-box
lenses' own rays, 2026-12-05). The numbers worked out here from Optiland's rays and OPD do the
same; Optiland's own Strehl ratio is kept as it comes beside one with Zemax's meaning.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
from optiland.distribution import BaseDistribution
from optiland.mtf import FFTMTF
from optiland.psf import FFTPSF, HuygensPSF
from optiland.wavefront import Wavefront, ZernikeOPD

from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.optiland_output import to_np


class GivenPoints(BaseDistribution):
    """A pupil distribution of points given from outside: the ones Zemax traced."""

    def __init__(self, px: np.ndarray, py: np.ndarray) -> None:
        self.x, self.y = px, py

    def generate_points(self, num_points: int) -> None:
        """Nothing to do: the points are given."""


def attempt(function: Callable[[], Any]) -> Any:
    """The value, or ``{"error": ...}``: that Optiland cannot do something is a result here."""
    try:
        return function()
    except Exception as error:  # noqa: BLE001
        return {"error": f"{type(error).__name__}: {str(error).splitlines()[0][:160]}"}


def trace(
    op: Any, hy: float, px: np.ndarray, py: np.ndarray, wavelength: float | None = None
) -> None:
    """Trace these pupil points of one field, at the primary wavelength unless told (µm)."""
    zeros = np.zeros_like(px)
    op.trace_generic(zeros, zeros + hy, px, py, wavelength or op.primary_wavelength)


def quadrature_pupil(rings: int = 6, arms: int = 12) -> dict[str, np.ndarray]:
    """Gaussian quadrature over a uniformly lit pupil, as Zemax's RMS operands use.

    Returns ``px``, ``py`` and the ``weight`` of each point; the weights add up to 1. The rays of
    the Zemax run are hexapolar, which is right for comparing rays one by one, but averaged
    with equal weights they count the pupil's rim too much.
    """
    nodes, weights = np.polynomial.legendre.leggauss(rings)
    radius = np.sqrt((nodes + 1) / 2)  # equal steps in radius squared are equal areas
    angle = 2 * np.pi * (np.arange(arms) + 0.5) / arms
    return {
        "px": np.outer(radius, np.cos(angle)).ravel(),
        "py": np.outer(radius, np.sin(angle)).ravel(),
        "weight": np.repeat(weights / 2 / arms, arms),
    }


QUADRATURE = quadrature_pupil()
# Points across the pupil for the Strehl ratio of a perfect apodized pupil
APODIZATION_GRID_POINTS = 512


def apodization_intensity(op: Any, px: np.ndarray, py: np.ndarray) -> np.ndarray:
    """The intensity the system's apodization gives each pupil point: 1 where it has none."""
    apodization = getattr(op, "apodization", None)
    if apodization is None:
        return np.ones_like(np.asarray(px, dtype=float))
    from optiland import backend as be

    intensity = to_np(apodization.get_intensity(be.array(px), be.array(py)))
    return np.broadcast_to(intensity, np.shape(px)).astype(float)


def apodization_strehl_reference(op: Any, hy: float = 0.0) -> float:
    """The Strehl ratio Optiland gives a perfect pupil with the system's apodization: 1 without.

    Optiland normalises its PSFs by a uniform pupil of unit amplitude (``FFTPSF``), Zemax by the
    perfect pupil of the same apodization. The peak of a perfect pupil is the square of the sum of
    its amplitudes, so the ratio of the two references is the square of the mean amplitude over
    the pupil. Dividing Optiland's Strehl ratio by it gives Zemax's meaning.

    Both programs take the reference over the part of the pupil that is lit, so rays stopped at
    the normalised field ``hy`` are left out of the mean: FTH100-1064's rims stop a fifth of the
    beam at 20 deg, at its weak edge, and the mean over the whole pupil gave 0.768 for 0.699.
    """
    if getattr(op, "apodization", None) is None:
        return 1.0
    steps = np.linspace(-1.0, 1.0, APODIZATION_GRID_POINTS)
    px, py = np.meshgrid(steps, steps)
    inside = px**2 + py**2 <= 1.0
    px, py = px[inside], py[inside]
    amplitude = np.sqrt(apodization_intensity(op, px, py))
    op.trace_generic(np.zeros_like(px), np.full_like(px, hy), px, py, op.primary_wavelength)
    lit = to_np(op.surfaces[-1].intensity).ravel() > 0
    return float(np.mean(amplitude[lit]) ** 2) if lit.any() else float("nan")


def same_ray_opd(
    op: Any,
    hy: float,
    rays: dict[str, np.ndarray],
    wavelength: float | None = None,
    strategy: str = "chief_ray",
    afocal: bool = False,
) -> np.ndarray:
    """Optiland's OPD (waves) of the rays Zemax traced."""
    wavefront = Wavefront(
        op,
        fields=[(0, hy)],
        wavelengths=[wavelength or op.primary_wavelength],
        distribution=GivenPoints(rays["px"], rays["py"]),
        strategy=strategy,
        afocal=afocal,
    )
    return to_np(next(iter(wavefront.data.values())).opd)


def wavefront_strategy(
    op: Any, rays: dict[str, np.ndarray], wavelength: float
) -> tuple[str, str | None]:
    """The reference strategy to use, and Optiland's refusal of its default (None if it works)."""
    tried = attempt(lambda: same_ray_opd(op, 0.0, rays, wavelength))
    if isinstance(tried, dict):
        return "centroid", tried["error"]
    return "chief_ray", None


def rms_wavefront(
    op: Any,
    hy: float,
    wavelength: float | None = None,
    strategy: str = "chief_ray",
    afocal: bool = False,
) -> float:
    """RMS of Optiland's OPD (waves), piston and tilt removed (Zemax's "centroid"), each point
    weighted by its share of the pupil and, as Zemax does, by the apodization's amplitude."""
    px, py, weight = QUADRATURE["px"], QUADRATURE["py"], QUADRATURE["weight"]
    weight = weight * np.sqrt(apodization_intensity(op, px, py))
    weight = weight / weight.sum()
    opd = same_ray_opd(op, hy, QUADRATURE, wavelength, strategy, afocal)
    return float(np.sqrt(weight @ zemax.without_piston_and_tilt(opd, px, py, weight) ** 2))


def compare_diffraction(
    op: Any,
    hy: float,
    wavelength: float,
    details: Path,
    data: dict,
    field: float,
    strategy: str = "chief_ray",
) -> dict:
    """Zernikes, Strehl ratios, MTF and PSF of one field: those Zemax was asked for."""
    if not (details / "zernike_standard.txt").exists():
        return {}
    row: dict[str, Any] = {}
    strehl_asked = (details / "huygens_psf.txt").exists()
    if strehl_asked:
        fft_strehl = attempt(
            lambda: float(
                FFTPSF(
                    op, (0, hy), wavelength, num_rays=128, grid_size=1024, strategy=strategy
                ).strehl_ratio()
            )
        )
        op.trace_generic(0.0, hy, 0.0, 0.0, wavelength)
        transmission = float(to_np(op.surfaces[-1].intensity).ravel()[0])
        row["glass_transmission_optiland"] = transmission
        # The reference of the Strehl ratio: Zemax's has the same absorption and apodization
        reference = apodization_strehl_reference(op, hy)
        if reference < 1.0:
            row["strehl_apodization_reference"] = reference
        row["strehl_optiland_fft_over_transmission"] = (
            fft_strehl / (transmission * reference) if isinstance(fft_strehl, float) else None
        )

    coefficients = zemax.zernike_coefficients(details / "zernike_standard.txt")
    ours = attempt(
        lambda: to_np(
            ZernikeOPD(
                op,
                (0, hy),
                wavelength,
                zernike_type="noll",
                num_terms=len(coefficients),
                strategy=strategy,
            ).coeffs
        )
    )
    if isinstance(ours, dict):
        row["zernike_error"] = ours["error"]
    else:
        # With another reference point than Zemax's, piston and tilt (the first three) differ.
        first = 0 if strategy == "chief_ray" else 3
        row["zernike_worst_difference_waves"] = float(np.max(np.abs(ours - coefficients)[first:]))
        row["zemax_largest_zernike_waves"] = zemax.largest_zernike_waves(coefficients)
    if strehl_asked:
        row["strehl_zemax_huygens"] = zemax.huygens_strehl(details / "huygens_psf.txt")
        row["strehl_optiland_fft"] = fft_strehl
    if (details / "fft_mtf_curves.csv").exists():
        row["mtf_worst_difference"] = compare_mtf(
            op, hy, wavelength, details, data, field, strategy
        )
    if strehl_asked:
        row["strehl_optiland_huygens"] = compare_huygens(
            op, hy, wavelength, details, data, field, strategy
        )
    return row


def compare_mtf(
    op: Any, hy: float, wavelength: float, details: Path, data: dict, field: float, strategy: str
) -> dict:
    """Optiland's FFT MTF against Zemax's: the worst difference of each direction."""
    # Zemax's printed table where it is its plotted series, only finer (#263, #275)
    zemax_mtf = zemax.mtf_to_compare(details, "fft")[0]
    mtf = FFTMTF(
        op,
        fields=[(0, hy)],
        wavelength=wavelength,
        num_rays=128,
        grid_size=1024,
        strategy=strategy,
    )
    worst = {}
    for index, name in enumerate(("Tangential", "Sagittal")):
        frequency = to_np(mtf.freq_tang[0] if index == 0 else mtf.freq_sag[0])
        values = to_np(mtf.mtf[0][index])
        zemax_frequency, zemax_values = zemax_mtf[name]
        worst[name.lower()] = float(
            np.max(np.abs(np.interp(zemax_frequency, frequency, values) - zemax_values))
        )
        data["mtf"][(field, name)] = (zemax_frequency, zemax_values, frequency, values)
    return worst


def compare_huygens(
    op: Any, hy: float, wavelength: float, details: Path, data: dict, field: float, strategy: str
) -> float | dict:
    """Optiland's Huygens Strehl ratio, or its error; the PSFs are kept for the figure."""
    zemax_psf = zemax.grid(details / "huygens_psf_grid.csv")
    pitch_mm = float(zemax.grid_header(details / "huygens_psf_grid.csv", "dx")) / 1000
    # Zemax's grid has an even number of points with the chief ray on one of them. An odd number
    # puts it on a point in Optiland too, whose points span the whole width, edge to edge.
    size = len(zemax_psf)
    psf = attempt(
        lambda: HuygensPSF(
            op,
            (0, hy),
            wavelength,
            num_rays=128,
            image_size=size + 1,
            pixel_pitch=pitch_mm * size / (size + 1),
            strategy=strategy,
        )
    )
    if isinstance(psf, dict):
        return psf
    data["psf"][field] = (zemax_psf, to_np(psf.psf) / 100, pitch_mm * 1000)
    return float(psf.strehl_ratio())
