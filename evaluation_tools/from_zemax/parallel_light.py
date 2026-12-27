"""Wavefront and Strehl ratio of light that leaves a design made in Zemax parallel (raycrafter #596).

Such light has no image. RayCrafter measures its wavefront from a plane and gives its PSF as an
angle (``Bench.psf``'s ``far_field``). Zemax does the same only with "Afocal Image Space" ticked,
so the reference is its run of the same file with that box ticked (``own_fields_afocal``,
``"also_afocal": true`` in the design's settings), never its run of the file as saved, whose
wavefront is measured from a sphere about the image plane.

The rows are in ``pages/parallel_light_rows.py``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from raycrafter import Bench

from evaluation_tools.from_raycrafter.blocked_rays import through
from evaluation_tools.from_raycrafter.strehl_evidence import (
    converged_evidence,
    equal_amplitude_rays,
)
from evaluation_tools.from_zemax import zemax_reference as zemax

AFOCAL_SYSTEM = "own_fields_afocal"
PARALLEL = "the light leaves parallel, so Zemax's focal image space is no reference for its wavefront"
NO_AFOCAL_RUN = "Zemax was not run with Afocal Image Space ticked"
NO_HUYGENS_PSF = "Zemax has not made its Huygens PSF with Afocal Image Space ticked"


def leaves_parallel(bench: Bench, index: int) -> bool:
    """Whether RayCrafter gives the PSF of a field as an angle: its light leaves parallel."""
    return bench.psf(index).far_field is not None


def compare_parallel_light(
    bench: Bench, indices: list[int], fields: list[float], unit: str, design_dir: Path
) -> list[dict[str, Any]]:
    """RMS wavefront and Strehl ratio of each field beside those of Zemax's afocal run.

    Parameters
    ----------
    bench : Bench
        RayCrafter with the design loaded.
    indices : list of int
        RayCrafter's index of each field.
    fields, unit
        Zemax's fields, in the same order, and their unit.
    design_dir : pathlib.Path
        The design's folder.

    Returns
    -------
    list of dict
        For each field: ``field``, ``rms_wavefront_waves`` and ``strehl`` (each with ``raycrafter``
        and either ``zemax`` or ``waits``, why there is no number of Zemax's yet),
        ``strehl_refocused`` and ``airy_radius_urad``.
    """
    folder = zemax.reference_folder(design_dir) / AFOCAL_SYSTEM
    has_run = (folder / "fields.csv").exists()
    numbers = zemax.read_table(folder / "fields.csv") if has_run else []
    rays = zemax.rays_by(folder / "rays_at_image.csv", "field") if has_run else {}

    entries = []
    for index, field in zip(indices, fields, strict=True):
        psf = bench.psf(index)
        rms: dict[str, Any] = {"raycrafter": float(psf.rms_wavefront_waves)}
        strehl: dict[str, Any] = {"raycrafter": float(psf.strehl)}
        number = next((row for row in numbers if float(row[f"field_y_{unit}"]) == field), None)
        if number is None:
            rms["waits"] = strehl["waits"] = NO_AFOCAL_RUN
        else:
            if through(rays[number["field"]]).all():
                rms["zemax"] = float(number["rms_wavefront_centroid_waves"])
            else:  # the operand counts the rays that apertures stop (evaluation #72)
                rms["waits"] = "Zemax's apertures stop rays that its RMS operand counts"
            details = zemax.field_folder(design_dir, AFOCAL_SYSTEM, float(field), unit)
            if (details / "huygens_psf.txt").exists():
                strehl["zemax"] = zemax.huygens_strehl(details / "huygens_psf.txt")
                strehl |= converged_evidence(details, between_pixels=True)
                with equal_amplitude_rays():  # as Zemax sums them: evidence only
                    strehl["raycrafter_equal_amplitude"] = float(bench.psf(index).strehl)
            else:
                strehl["waits"] = NO_HUYGENS_PSF
        entries.append(
            {
                "field": float(field),
                "rms_wavefront_waves": rms,
                "strehl": strehl,
                "strehl_refocused": float(psf.far_field.strehl_refocused),
                "airy_radius_urad": float(psf.far_field.airy_radius_urad),
            }
        )
    return entries
