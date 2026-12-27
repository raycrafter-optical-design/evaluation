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

A file made in Zemax with configurations of its own (a zoom's positions, a lens at two foci;
raycrafter #524) asks for ``"also_each_configuration": true`` under ``own_fields``: the system
``own_fields_configurations`` (``zemax_settings.EACH_OWN_CONFIGURATION``,
:func:`read_back_each_configuration`) reads the whole system back from the lens data in every
configuration, as the fields, the aperture and the wavelengths change too, and writes:

``configuration_<n>/system.json``
    What ``system.json`` holds (aperture, fields, wavelengths, every surface), as Zemax has it in
    configuration ``n``, and each coordinate break's six parameters
    (``coordinate_break_parameters``).
``configurations.csv``, ``rays_at_image.csv``
    As above, at that configuration's own fields, with its primary wavelength
    (``wavelength_um``).

Where such a file's light leaves parallel (``"also_afocal": true`` too), the system
``own_fields_afocal_configurations`` (``zemax_settings.EACH_AFOCAL_CONFIGURATION``) goes through its
configurations with "Afocal Image Space" ticked and writes what ``as_exported_configurations`` does,
the analysis windows included (raycrafter #596).

Beside them, ``saved_by_zemax.zmx`` is the file as Zemax writes it again, unchanged, so that
Zemax's own rows of the multi-configuration editor can be read with RayCrafter's parser
(``configuration_import.py``).

Run, like the script, on the Windows PC that has OpticStudio; it imports no Zemax module itself,
so it can be tested anywhere with a stand-in for the run.
"""

from __future__ import annotations

from collections.abc import Callable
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
    operands: list[dict[str, Any]] | None = None,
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
    operands : list of dict, optional
        The file's multi-configuration operands (``system.json``'s ``configurations``). Each
        ``PRAM`` one (a scanner's break tilt) is read back from the lens data in every
        configuration, written as ``surface_<n>_parameter_<p>`` in ``configurations.csv``, and a
        warning is given if it is not the operand's value, or is the same in every
        configuration (were the configurations switched?).

    Returns
    -------
    int
        How many configurations there were.
    """
    count = run.oss.MCE.NumberOfConfigurations
    tilts = [each for each in operands or [] if each["operand"] == "PRAM"]
    read_back: dict[str, list[float]] = {}
    numbers: list[dict[str, Any]] = []
    rays: list[dict[str, Any]] = []
    for configuration in range(1, count + 1):
        run.oss.MCE.SetCurrentConfiguration(configuration)
        parameters = {}
        for operand in tilts:
            surface, parameter = (int(value) for value in operand["parameters"])
            column = f"surface_{surface}_parameter_{parameter}"
            parameters[column] = read_parameter(run, surface, parameter)
            read_back.setdefault(column, []).append(parameters[column])
            wanted = as_number(operand["values"][configuration - 1])
            if wanted is None or abs(parameters[column] - wanted) > 1e-9:
                run.warn(
                    f"{name} configuration {configuration}: surface {surface} parameter "
                    f"{parameter} is {parameters[column]}, not the operand's {wanted}"
                )
        for number, (x, y, hx, hy) in fields:
            label = {
                **parameters,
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
    for column, values in read_back.items():
        if count > 1 and len(set(values)) == 1:
            run.warn(f"{name}: {column} is the same in every configuration: were they switched?")
    run.attempt(f"{name} numbers", lambda: run.write_csv(f"{name}/configurations.csv", numbers))
    run.attempt(f"{name} rays", lambda: run.write_csv(f"{name}/rays_at_image.csv", rays))
    return count


COORDINATE_BREAK_PARAMETERS = range(1, 7)  # decentre x and y, tilts about x, y and z, order


def read_back_each_configuration(
    run: Run,
    name: str,
    read_system: Callable[[Run], dict[str, Any]],
    numbered_fields: Callable[[dict[str, Any]], list[tuple[int, tuple[float, ...]]]],
    unit: str,
) -> int:
    """Go through every configuration of a file made in Zemax and write, for each, the system
    as Zemax holds it then and the numbers and rays of its own fields (module docstring).

    Parameters
    ----------
    run : make_zemax_reference.Run
        The run, with the file loaded.
    name : str
        The system's folder, ``own_fields_configurations``.
    read_system : callable
        ``make_zemax_reference.read_system``: the system as it is now.
    numbered_fields : callable
        ``make_zemax_reference.numbered_fields``: ``(number, (x, y, Hx, Hy))`` of each distinct
        field of a system.
    unit : str
        The fields' unit in column names: ``deg`` or ``mm``.

    Returns
    -------
    int
        How many configurations there were.
    """
    count = run.oss.MCE.NumberOfConfigurations
    numbers: list[dict[str, Any]] = []
    rays: list[dict[str, Any]] = []
    held: list[str] = []
    for configuration in range(1, count + 1):
        run.oss.MCE.SetCurrentConfiguration(configuration)
        system = read_system(run)
        system["coordinate_break_parameters"] = coordinate_break_parameters(run, system)
        run.write_json(f"{name}/configuration_{configuration}/system.json", system)
        held.append(repr([system["surfaces"], system["fields"], system["wavelengths_um"]]))
        primary = next(
            (each["wavelength"] for each in system["wavelengths_um"] if each["primary"]), None
        )
        for number, (x, y, hx, hy) in numbered_fields(system):
            label = {
                "configuration": configuration,
                "field": number,
                f"field_x_{unit}": x,
                f"field_y_{unit}": y,
                "wavelength_um": primary,
            }
            step = f"{name} configuration {configuration} field {number}"
            row = {**label, **beam_numbers(run, hx, hy)}
            numbers.append(row)
            traced = run.attempt(
                f"{step} rays", lambda hx=hx, hy=hy: trace_pupil(run, hx, hy, "Image")
            )
            if traced:
                check_same_ray(run, step, row, traced)
                rays += [{**label, **ray} for ray in traced]
    if count > 1 and len(set(held)) == 1:
        run.warn(f"{name}: the system is the same in every configuration: were they switched?")
    run.attempt(f"{name} numbers", lambda: run.write_csv(f"{name}/configurations.csv", numbers))
    run.attempt(f"{name} rays", lambda: run.write_csv(f"{name}/rays_at_image.csv", rays))
    return count


def coordinate_break_parameters(run: Run, system: dict[str, Any]) -> dict[str, list[Any]]:
    """Each coordinate break's six parameters as the lens data holds them now, by surface
    number (as text, the keys of a JSON object); one that cannot be read says why."""
    found = {}
    for surface in system["surfaces"]:
        if surface["type"] != "Coordinate Break":
            continue
        number = surface["surface"]
        values: list[Any] = []
        for parameter in COORDINATE_BREAK_PARAMETERS:
            try:
                values.append(read_parameter(run, number, parameter))
            except Exception as error:  # noqa: BLE001 (one cell: the others are still read)
                values.append(f"unreadable: {error}")
        found[str(number)] = values
    return found


def read_parameter(run: Run, surface: int, parameter: int) -> float:
    """A surface's parameter (``Par<parameter>``: a coordinate break's tilt about x is 3) as the
    lens data holds it now, in the current configuration."""
    column = getattr(run.zos.ZOSAPI.Editors.LDE.SurfaceColumn, f"Par{parameter}")
    return float(run.oss.LDE.GetSurfaceAt(surface).GetSurfaceCell(column).DoubleValue)


def as_number(value: Any) -> float | None:
    """A value of the multi-configuration editor as a number (Zemax may give it as text), or
    None if it is not one."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
