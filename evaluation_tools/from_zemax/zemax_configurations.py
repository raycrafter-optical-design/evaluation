"""Every configuration of an exported file, for ``make_zemax_reference.py`` (raycrafter #387).

RayCrafter exports a scanning mirror part way along the path as Zemax files of the TWINKLE kind
hold a galvo: one configuration per scan position, whose ``PRAM`` rows set the mirror's tilt. The
file is saved in the configuration nearest to rest, which is all that ``as_exported`` analyses.
Where the settings ask for it (``"also_each_configuration": true`` under ``as_exported``), the
system ``as_exported_configurations`` (``zemax_settings.EACH_CONFIGURATION``) goes through every
configuration in turn and, at each of the file's fields, writes what ``as_exported`` writes of a
field:

``configurations.csv``
    One row per configuration and field: the configuration's number, the field, and the
    first-order, chief-ray and whole-beam numbers (``zemax_rays.beam_numbers``).
``rays_at_image.csv``
    The hexapolar pupil grid traced to the image, labelled the same way.
``configuration_<n>/field_<angle>_<unit>/``
    The analysis windows of one beam (``zemax_settings.beam_analyses``): spot, fans, wavefront,
    MTF, PSF.

Which scan angles a configuration holds is in ``system.json`` (``configurations``: every
multi-configuration operand and its value in each). RayCrafter writes the configurations in the
order of its own scan points (raycrafter ``scanners.scan_points``), so configuration ``n`` is
RayCrafter's ``n``-th scan point.

Run, like the script, on the Windows PC that has OpticStudio; it imports no Zemax module itself,
so it can be tested anywhere with a stand-in for the run.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from evaluation_tools.from_zemax.zemax_rays import beam_numbers, check_same_ray, trace_pupil
from evaluation_tools.from_zemax.zemax_settings import angle_label, beam_analyses
from evaluation_tools.from_zemax.zemax_windows import write_analyses

if TYPE_CHECKING:
    from evaluation_tools.from_zemax.make_zemax_reference import Run


def configuration_folder(name: str, configuration: int, field_y: float, unit: str) -> str:
    """The folder of one beam's analysis windows in one configuration."""
    return f"{name}/configuration_{configuration}/field_{angle_label(field_y)}_{unit}"


def trace_each_configuration(
    run: Run,
    name: str,
    fields: list[tuple[int, tuple[float, float, float, float]]],
    unit: str,
    afocal: bool,
) -> int:
    """Go through every configuration of the loaded system, and write the numbers, rays and
    analysis windows of each field in each (module docstring).

    Parameters
    ----------
    run : make_zemax_reference.Run
        The run, with the exported file loaded.
    name : str
        The system's folder, ``as_exported_configurations``.
    fields : list
        ``(file's field number, (x, y, Hx, Hy))`` of each distinct field
        (``make_zemax_reference.numbered_fields``).
    unit : str
        The fields' unit in column and folder names: ``deg`` or ``mm``.
    afocal : bool
        Whether the file has Afocal Image Space ticked (for ``check_same_ray``).

    Returns
    -------
    int
        How many configurations there were.
    """
    count = run.oss.MCE.NumberOfConfigurations
    numbers: list[dict[str, Any]] = []
    rays: list[dict[str, Any]] = []
    for configuration in range(1, count + 1):
        run.oss.MCE.SetCurrentConfiguration(configuration)
        for number, (x, y, hx, hy) in fields:
            label = {
                "configuration": configuration,
                "field": number,
                f"field_x_{unit}": x,
                f"field_y_{unit}": y,
            }
            step = f"{name} configuration {configuration} field {number}"
            row = {**label, **beam_numbers(run, hx, hy)}
            numbers.append(row)
            traced = run.attempt(
                f"{step} rays", lambda hx=hx, hy=hy: trace_pupil(run, hx, hy, "Image")
            )
            if traced:
                check_same_ray(run, step, row, traced, afocal)
                rays += [{**label, **ray} for ray in traced]
            write_analyses(
                run,
                configuration_folder(name, configuration, y, unit),
                beam_analyses(run.settings["sampling"], number),
            )
    run.attempt(f"{name} numbers", lambda: run.write_csv(f"{name}/configurations.csv", numbers))
    run.attempt(f"{name} rays", lambda: run.write_csv(f"{name}/rays_at_image.csv", rays))
    return count
