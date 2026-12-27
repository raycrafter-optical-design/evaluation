"""Wavefront and Strehl ratio of light that leaves a design made in Zemax parallel (raycrafter #596).

Such light has no image. RayCrafter measures its wavefront from a plane and gives its PSF as an
angle (``Bench.psf``'s ``far_field``). Zemax does the same only with "Afocal Image Space" ticked,
so the reference is its run of the same file with that box ticked (``own_fields_afocal``,
``"also_afocal": true`` in the design's settings), never its run of the file as saved, whose
wavefront is measured from a sphere about the image plane.

A file with several configurations is compared in the one it is saved in, as every other row is. The
others are set beside Zemax's afocal run of each (``own_fields_afocal_configurations``).

The rows are in ``pages/parallel_light_rows.py``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from raycrafter import Bench

from evaluation_tools.from_raycrafter.blocked_rays import through
from evaluation_tools.from_raycrafter.strehl_evidence import (
    converged_evidence,
    equal_amplitude_rays,
)
from evaluation_tools.from_zemax import zemax_reference as zemax
from evaluation_tools.from_zemax.black_box_splice import read_zmx_text

AFOCAL_SYSTEM = "own_fields_afocal"
AFOCAL_CONFIGURATIONS = "own_fields_afocal_configurations"
PARALLEL = (
    "the light leaves parallel, so Zemax's focal image space is no reference for its wavefront"
)
NO_AFOCAL_RUN = "Zemax was not run with Afocal Image Space ticked"
NO_AFOCAL_RUN_THERE = f"{NO_AFOCAL_RUN} in the file's other configuration"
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
        number = next((row for row in numbers if float(row[f"field_y_{unit}"]) == field), None)
        traced = rays[number["field"]] if number else None
        details = zemax.field_folder(design_dir, AFOCAL_SYSTEM, float(field), unit)
        entries.append(
            {"field": float(field)} | compare_beam(bench, index, number, traced, details)
        )
    return entries


def compare_other_configurations(
    zmx: Path, fields: list[float], unit: str, design_dir: Path
) -> list[dict[str, Any]]:
    """The entries of ``compare_parallel_light`` for each configuration of the file but the one it
    is saved in, each with its number (``configuration``); empty if the file has one only.

    RayCrafter opens the file in each. A field that it does not have there, or whose light does not
    leave parallel, is left out: there is nothing to set beside an afocal run.
    """
    count, saved = configurations_of(zmx)
    folder = zemax.reference_folder(design_dir) / AFOCAL_CONFIGURATIONS
    has_run = (folder / "configurations.csv").exists()
    numbers = zemax.read_table(folder / "configurations.csv") if has_run else []
    traced_rays = zemax.read_table(folder / "rays_at_image.csv") if has_run else []

    entries = []
    for configuration in range(1, count + 1):
        if configuration == saved:
            continue
        bench = Bench.from_zmx(zmx, configuration=configuration)
        for index, field in enumerate(fields[: len(bench.fields)]):
            if not leaves_parallel(bench, index):
                continue
            mine = [row for row in numbers if row["configuration"] == configuration]
            number = next((row for row in mine if float(row[f"field_y_{unit}"]) == field), None)
            rays = [
                ray
                for ray in traced_rays
                if number
                and (ray["configuration"], ray["field"]) == (configuration, number["field"])
            ]
            traced = {"vignetteCode": zemax.column(rays, "vignetteCode")} if rays else None
            in_folder = zemax.field_folder(design_dir, AFOCAL_CONFIGURATIONS, field, unit).name
            details = folder / f"configuration_{configuration}" / in_folder
            found = compare_beam(bench, index, number, traced, details, NO_AFOCAL_RUN_THERE)
            entries.append({"field": float(field), "configuration": configuration} | found)
    return entries


def configurations_of(zmx: Path) -> tuple[int, int]:
    """How many configurations a ``.zmx`` has, and which it is saved in (its ``MNUM`` line)."""
    found = re.search(r"(?m)^MNUM\s+(\d+)\s+(\d+)", read_zmx_text(zmx))
    return (int(found[1]), int(found[2])) if found else (1, 1)


def compare_beam(
    bench: Bench,
    index: int,
    number: dict[str, Any] | None,
    traced: dict[str, Any] | None,
    details: Path,
    no_run: str = NO_AFOCAL_RUN,
) -> dict[str, Any]:
    """The numbers of one beam, but for its field (``compare_parallel_light``): RayCrafter's field
    ``index`` beside a row of Zemax's operands, its rays and its folder of analysis windows.
    ``number`` is None where Zemax has not been run, and ``no_run`` then says so."""
    psf = bench.psf(index)
    rms: dict[str, Any] = {"raycrafter": float(psf.rms_wavefront_waves)}
    strehl: dict[str, Any] = {"raycrafter": float(psf.strehl)}
    if number is None:
        rms["waits"] = strehl["waits"] = no_run
    else:
        if traced is not None and through(traced).all():
            rms["zemax"] = float(number["rms_wavefront_centroid_waves"])
        else:  # the operand counts the rays that apertures stop (evaluation #72)
            rms["waits"] = "Zemax's apertures stop rays that its RMS operand counts"
        if (details / "huygens_psf.txt").exists():
            strehl["zemax"] = zemax.huygens_strehl(details / "huygens_psf.txt")
            strehl |= converged_evidence(details, between_pixels=True)
            with equal_amplitude_rays():  # as Zemax sums them: evidence only
                strehl["raycrafter_equal_amplitude"] = float(bench.psf(index).strehl)
        else:
            strehl["waits"] = NO_HUYGENS_PSF
    return {
        "rms_wavefront_waves": rms,
        "strehl": strehl,
        "strehl_refocused": float(psf.far_field.strehl_refocused),
        "airy_radius_urad": float(psf.far_field.airy_radius_urad),
    }
