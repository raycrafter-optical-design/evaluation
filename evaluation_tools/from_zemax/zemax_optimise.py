"""Zemax's optimiser started from a design RayCrafter made, for ``make_zemax_reference.py``
(raycrafter #420, #421).

RayCrafter designs a refractor's objective itself (``raycrafter.core.objective_design``). This
step asks how much better Zemax can make it: the exported file is given to Zemax's local
optimiser (damped least squares, automatic cycles) with the radii of its lenses and the distance
to the image as variables, the thicknesses and glasses kept, and a merit function from Zemax's
own wizard (RMS about the centroid, every field and wavelength of the file), with the focal
length held and the chosen wavelengths kept at one focus, as RayCrafter's design does. If Zemax
barely improves on it, RayCrafter's design is near a local optimum of that merit.

The merit functions are not the same: RayCrafter's makes small the on-axis spot of C, d and F
and the coma at 0.5 degrees; Zemax's the RMS spot (or wavefront) of every field of the file. So
the numbers to compare are those written before and after: the merit, and each field's RMS spot
and wavefront, the focal length and the axial colour.

NOT YET RUN IN ZEMAX: written on 2026-12-18 without OpticStudio at hand, from ZOSPy 2.2.0's
stubs of the ZOS-API (``MFE.SEQOptimizationWizard``, ``Tools.OpenLocalOptimization``,
``IEditorCell.MakeSolveVariable``). The wizard's settings are integers whose meaning the stubs do
not give; those used are those of Zemax's own ZOS-API examples (Type 0 = RMS, Data 0 = wavefront
and 1 = spot radius, Reference 0 = centroid), and each is read back and written to
``optimise_run.json``, so a run shows what was set. The run of 2026-12-18 confirmed them. The
number of rings is found by its label in the wizard's own list (``GetRingAt``).

Opt-in, in a design's ``zemax_analyses.json`` (and added to a run that exists with
``--only optimise``)::

    "optimise": {"focal_length_mm": 1016.0, "same_focus_wavelengths": [2, 3],
                 "merit_wavelengths": [1], "criteria": ["spot", "wavefront"], "reason": "..."}

``focal_length_mm`` is held (``EFFL`` at the primary wavelength); ``same_focus_wavelengths``
are the two Zemax wavelength numbers whose paraxial foci are kept together (``AXCL`` = 0), or
null for none (a Schmidt-Cassegrain, raycrafter #421, holds no colour focus);
``merit_wavelengths`` (default: all) the wavelengths the wizard's spot or wavefront rows are
made for: the others are given weight 0 while the wizard runs, then their weights are put back.
RayCrafter makes small the d line's aberrations only, with C and F at one focus: an achromat
cannot bring C and F to the d focus, so a merit over all three would mostly move the image.
``criteria`` are the wizard's data, each optimised from the file as exported.

Two optional keys choose the variables, for a design where not every curved surface is free (the
SCT's primary sets its focal ratio, an input): ``radius_surfaces``, the surface numbers whose
radius is varied (default: every curved one, ``lens_surfaces``), and ``asphere_terms``, pairs
[surface, parameter] of even-asphere coefficients varied (Zemax's ``Par`` numbers: 2 is the r^4
term, 3 the r^6, ...), whose values are also written before and after. The cells are reached as
the configurations step reaches them (``LDE.SurfaceColumn.Par<n>``, run in Zemax).

Two more optional keys keep the optimiser to designs that can be made and measured
(evaluation #217). Without them, the run of 2026-12-18 bent the triplet's surfaces to radii
of -96 mm across 101.6 mm, through one another, and flattened the wavefront at exactly the 3
rings of rays the merit traced while it grew between them (0.018 waves by the merit, 0.229 read
back with 6 rings):

``rings`` (default ``DEFAULT_RINGS``)
    The rings of Gaussian quadrature in the wizard's merit, per field and wavelength.
``boundaries``
    Zemax's glass and air boundaries, in mm, each optional: ``glass_min_mm`` and
    ``glass_edge_mm`` (glass thickness at the centre and at the edge), ``air_min_mm`` and
    ``air_edge_mm`` (likewise for the air between). They are the wizard's own (``MNCG``,
    ``MNEG``, ``MNCA``, ``MNEA``), penalties only where a surface breaks them; the largest
    thicknesses are left free. Give a design the limits RayCrafter's own design keeps to. Air
    limits are not for a design with mirrors, whose thicknesses after a mirror are negative.

Written into ``optimise/<criterion>/``:

``before.json``, ``after.json``
    Each surface's radius and thickness; the merit; the focal length; ``AXCL`` of the two
    wavelengths; each field's numbers at the primary wavelength and with all wavelengths together
    (``zemax_rays.beam_numbers``: RMS spot and wavefront, about centroid and chief ray).
``merit_function.csv``
    The merit function's rows after the optimisation: operand, its parameters, target, weight
    and value.
``system.zmx``
    The optimised system, for RayCrafter to load and analyse.
``optimise_run.json``
    The wizard's settings as read back, the variables, the optimiser's merit before and after,
    and any step that failed.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from evaluation_tools.from_zemax.zemax_rays import beam_numbers
from evaluation_tools.from_zemax.zemax_settings import OPTIMISE as OPTIMISE_FOLDER
from evaluation_tools.from_zemax.zemax_windows import plain

LOG = logging.getLogger("make_zemax_reference")

# The wizard's settings (see the module docstring for where the numbers come from).
WIZARD_TYPE_RMS = 0
WIZARD_DATA = {"wavefront": 0, "spot": 1}
WIZARD_REFERENCE_CENTROID = 0
DEFAULT_RINGS = 6  # the merit's rings: as many as the read-back numbers (``QUADRATURE_RINGS``)
UNBOUNDED_MM = 1e6  # the largest glass or air thickness: no limit
BOUNDARY_KEYS = ("glass_min_mm", "glass_edge_mm", "air_min_mm", "air_edge_mm")
POLYCHROMATIC = 0  # Zemax's wavelength number for all wavelengths together
CONSTRAINT_WEIGHT = 1.0
PARAMETER_COLUMNS = ("Param1", "Param2", "Param3", "Param4")


def optimise_plan(settings: dict[str, Any]) -> dict[str, Any]:
    """The design's ``optimise`` settings, checked.

    Raises
    ------
    SystemExit
        If the focal length, the two wavelengths or the criteria are missing or wrong.
    """
    plan = settings["optimise"]
    focal_length_mm = plan.get("focal_length_mm")
    if not (isinstance(focal_length_mm, int | float) and focal_length_mm > 0):
        raise SystemExit("optimise: 'focal_length_mm' must be a number above 0.")
    pair = plan.get("same_focus_wavelengths")
    if pair is not None and not (
        isinstance(pair, list)
        and len(pair) == 2
        and all(isinstance(number, int) and number >= 1 for number in pair)
    ):
        raise SystemExit(
            "optimise: 'same_focus_wavelengths' must be two wavelength numbers, or null."
        )
    radius_surfaces = plan.get("radius_surfaces")
    if radius_surfaces is not None and not (
        isinstance(radius_surfaces, list)
        and all(isinstance(number, int) and number >= 1 for number in radius_surfaces)
    ):
        raise SystemExit("optimise: 'radius_surfaces' must be a list of surface numbers.")
    asphere_terms = plan.get("asphere_terms", [])
    if not (
        isinstance(asphere_terms, list)
        and all(
            isinstance(term, list)
            and len(term) == 2
            and all(isinstance(number, int) and number >= 1 for number in term)
            for term in asphere_terms
        )
    ):
        raise SystemExit("optimise: 'asphere_terms' must be [surface, parameter] pairs.")
    criteria = plan.get("criteria", ["spot"])
    if not (criteria and all(criterion in WIZARD_DATA for criterion in criteria)):
        raise SystemExit(f"optimise: 'criteria' must be some of {sorted(WIZARD_DATA)}.")
    merit_wavelengths = plan.get("merit_wavelengths")
    if merit_wavelengths is not None and not (
        isinstance(merit_wavelengths, list)
        and merit_wavelengths
        and all(isinstance(number, int) and number >= 1 for number in merit_wavelengths)
    ):
        raise SystemExit("optimise: 'merit_wavelengths' must be a list of wavelength numbers.")
    rings = plan.get("rings", DEFAULT_RINGS)
    if not (isinstance(rings, int) and 1 <= rings <= 20):
        raise SystemExit("optimise: 'rings' must be a whole number from 1 to 20.")
    boundaries = plan.get("boundaries", {})
    if not (
        isinstance(boundaries, dict)
        and set(boundaries) <= set(BOUNDARY_KEYS)
        and all(isinstance(value, int | float) and value >= 0 for value in boundaries.values())
    ):
        raise SystemExit(f"optimise: 'boundaries' takes numbers of mm for {BOUNDARY_KEYS}.")
    return {
        "rings": rings,
        "boundaries": {key: float(value) for key, value in boundaries.items()},
        "focal_length_mm": float(focal_length_mm),
        "pair": pair,
        "merit_wavelengths": merit_wavelengths,
        "criteria": criteria,
        "radius_surfaces": radius_surfaces,
        "asphere_terms": [tuple(term) for term in asphere_terms],
    }


def weights_for_merit(run: Any, merit_wavelengths: list[int] | None) -> list[float]:
    """Give every wavelength not in ``merit_wavelengths`` weight 0; return the weights there
    were, in Zemax's order, to be put back by ``restore_weights``."""
    wavelengths = run.oss.SystemData.Wavelengths
    weights = []
    for number in range(1, wavelengths.NumberOfWavelengths + 1):
        wavelength = wavelengths.GetWavelength(number)
        weights.append(plain(wavelength.Weight))
        if merit_wavelengths is not None and number not in merit_wavelengths:
            wavelength.Weight = 0.0
    return weights


def restore_weights(run: Any, weights: list[float]) -> None:
    """Put back the wavelengths' weights ``weights_for_merit`` returned."""
    wavelengths = run.oss.SystemData.Wavelengths
    for number, weight in enumerate(weights, start=1):
        wavelengths.GetWavelength(number).Weight = weight


def lens_surfaces(run: Any) -> list[int]:
    """The surfaces whose radius is varied: every curved surface between the object and the
    image (a flat one, such as a dummy, stays flat)."""
    numbers = []
    for number in range(1, run.oss.LDE.NumberOfSurfaces - 1):
        radius = plain(run.oss.LDE.GetSurfaceAt(number).Radius)
        if radius is not None and radius != 0.0:  # Zemax writes a flat surface as 0 or infinity
            numbers.append(number)
    return numbers


def asphere_cell(run: Any, surface: int, parameter: int) -> Any:
    """The editor cell of an even asphere's coefficient (``Par<parameter>`` of ``surface``)."""
    column = getattr(run.zos.ZOSAPI.Editors.LDE.SurfaceColumn, f"Par{parameter}")
    return run.oss.LDE.GetSurfaceAt(surface).GetSurfaceCell(column)


def state(run: Any, plan: dict[str, Any], fields: list[tuple[float, float]]) -> dict[str, Any]:
    """The numbers written before and after: the prescription, merit and each field's beam."""
    surfaces = []
    for number in range(run.oss.LDE.NumberOfSurfaces):
        surface = run.oss.LDE.GetSurfaceAt(number)
        surfaces.append(
            {
                "surface": number,
                "radius_mm": plain(surface.Radius),
                "thickness_mm": plain(surface.Thickness),
                "material": plain(surface.Material),
            }
        )
    beams = []
    for field_number, (hx, hy) in enumerate(fields, start=1):
        for wavelength in (run.wavelength, POLYCHROMATIC):
            numbers = beam_numbers(run, hx, hy, wavelength)
            beams.append({"field": field_number, "wavelength": wavelength, **numbers})
    numbers = {
        "merit": run.attempt("optimise merit", lambda: plain(run.oss.MFE.CalculateMeritFunction())),
        "effective_focal_length_mm": run.attempt(
            "optimise EFFL", lambda: run.operand("EFFL", 0, run.wavelength)
        ),
        "surfaces": surfaces,
        "beams": beams,
    }
    if plan["pair"] is not None:
        first, second = plan["pair"]
        numbers["axcl_mm"] = run.attempt(
            "optimise AXCL", lambda: run.operand("AXCL", first, second, 0.0)
        )
    if plan["asphere_terms"]:
        numbers["asphere_terms"] = [
            {
                "surface": surface,
                "parameter": parameter,
                "value": plain(asphere_cell(run, surface, parameter).DoubleValue),
            }
            for surface, parameter in plan["asphere_terms"]
        ]
    return numbers


def ring_index(wizard: Any, rings: int) -> int:
    """The index of ``rings`` in the wizard's list of ring counts, found by its label.

    Raises
    ------
    ValueError
        If no entry of the list reads as that number (the error lists those there are).
    """
    labels = [str(wizard.GetRingAt(index)) for index in range(wizard.NumberOfRings)]
    for index, label in enumerate(labels):
        if label.strip() == str(rings):
            return index
    raise ValueError(f"the wizard offers no {rings} rings; it offers {labels}")


def set_wizard(run: Any, criterion: str, plan: dict[str, Any]) -> dict[str, Any]:
    """Replace the merit function by the wizard's, for ``criterion``, with the plan's rings and
    boundaries; return its settings as read back."""
    run.oss.MFE.DeleteAllRows()
    wizard = run.oss.MFE.SEQOptimizationWizard
    wizard.Type = WIZARD_TYPE_RMS
    wizard.Data = WIZARD_DATA[criterion]
    wizard.Reference = WIZARD_REFERENCE_CENTROID
    wizard.Ring = ring_index(wizard, plan["rings"])
    boundaries = plan["boundaries"]
    wizard.IsGlassUsed = "glass_min_mm" in boundaries or "glass_edge_mm" in boundaries
    if wizard.IsGlassUsed:
        wizard.GlassMin = boundaries.get("glass_min_mm", 0.0)
        wizard.GlassMax = UNBOUNDED_MM
        wizard.GlassEdge = boundaries.get("glass_edge_mm", 0.0)
    wizard.IsAirUsed = "air_min_mm" in boundaries or "air_edge_mm" in boundaries
    if wizard.IsAirUsed:
        wizard.AirMin = boundaries.get("air_min_mm", 0.0)
        wizard.AirMax = UNBOUNDED_MM
        wizard.AirEdge = boundaries.get("air_edge_mm", 0.0)
    wizard.CommonSettings.OK()
    names = ("Type", "Data", "Reference", "PupilIntegrationMethod", "Ring", "Arm")
    names += ("IsGlassUsed", "GlassMin", "GlassMax", "GlassEdge")
    names += ("IsAirUsed", "AirMin", "AirMax", "AirEdge")
    read_back = {name: plain(getattr(wizard, name)) for name in names}
    read_back["rings"] = plan["rings"]
    return read_back


def add_operand(
    run: Any, row_number: int, name: str, parameters: tuple[int, ...], target: float
) -> None:
    """Insert one operand at ``row_number`` with integer parameters, target and weight."""
    row = run.oss.MFE.InsertNewOperandAt(row_number)
    row.ChangeType(getattr(run.zos.ZOSAPI.Editors.MFE.MeritOperandType, name))
    columns = run.zos.ZOSAPI.Editors.MFE.MeritColumn
    for column_name, value in zip(PARAMETER_COLUMNS, parameters):
        row.GetOperandCell(getattr(columns, column_name)).IntegerValue = value
    row.Target = target
    row.Weight = CONSTRAINT_WEIGHT


def merit_rows(run: Any) -> list[dict[str, Any]]:
    """Every row of the merit function: operand, parameters, target, weight and value."""
    columns = run.zos.ZOSAPI.Editors.MFE.MeritColumn
    rows = []
    for number in range(1, run.oss.MFE.NumberOfOperands + 1):
        row = run.oss.MFE.GetOperandAt(number)
        entry = {"row": number, "operand": plain(row.TypeName)}
        for column_name in PARAMETER_COLUMNS:
            # As the editor shows it: a cell may hold an integer, a number or text (a heading
            # row's), and asking for the wrong one raises (Zemax run of 2026-12-18).
            cell = row.GetOperandCell(getattr(columns, column_name))
            entry[column_name] = plain(cell.Value)
        entry.update(target=plain(row.Target), weight=plain(row.Weight), value=plain(row.Value))
        rows.append(entry)
    return rows


def optimise_once(
    run: Any,
    plan: dict[str, Any],
    criterion: str,
    open_file: Callable[[], dict[str, Any]],
    fields: Callable[[dict[str, Any]], list[tuple[float, float]]],
) -> None:
    """Open the exported file afresh, optimise it for ``criterion`` and write
    ``optimise/<criterion>/`` (see the module docstring)."""
    folder = f"{OPTIMISE_FOLDER}/{criterion}"
    LOG.info("==== %s", folder)
    system = open_file()
    beam_fields = fields(system)
    record: dict[str, Any] = {"criterion": criterion}
    weights = weights_for_merit(run, plan["merit_wavelengths"])
    try:
        record["wizard"] = set_wizard(run, criterion, plan)
    finally:
        restore_weights(run, weights)
    record["merit_wavelengths"] = plan["merit_wavelengths"] or "all"
    record["wavelength_weights"] = weights
    add_operand(run, 1, "EFFL", (0, run.wavelength), plan["focal_length_mm"])
    if plan["pair"] is not None:
        first, second = plan["pair"]
        add_operand(run, 2, "AXCL", (first, second), 0.0)

    variables = plan["radius_surfaces"] or lens_surfaces(run)
    for number in variables:
        run.oss.LDE.GetSurfaceAt(number).RadiusCell.MakeSolveVariable()
    for surface, parameter in plan["asphere_terms"]:
        asphere_cell(run, surface, parameter).MakeSolveVariable()
    record["variable_asphere_terms"] = [list(term) for term in plan["asphere_terms"]]
    to_image = run.oss.LDE.NumberOfSurfaces - 2  # the surface whose thickness reaches the image
    run.oss.LDE.GetSurfaceAt(to_image).ThicknessCell.MakeSolveVariable()
    record["variable_radii_surfaces"] = variables
    record["variable_thickness_surface"] = to_image

    run.write_json(f"{folder}/before.json", state(run, plan, beam_fields))
    tool = run.oss.Tools.OpenLocalOptimization()
    try:
        optimization = run.zos.ZOSAPI.Tools.Optimization
        tool.Algorithm = optimization.OptimizationAlgorithm.DampedLeastSquares
        tool.Cycles = optimization.OptimizationCycles.Automatic
        tool.NumberOfCores = tool.MaxCores
        record["initial_merit"] = plain(tool.InitialMeritFunction)
        tool.RunAndWaitForCompletion()
        record["final_merit"] = plain(tool.CurrentMeritFunction)
        record["targets"] = plain(tool.Targets)
        record["variables"] = plain(tool.Variables)
    finally:
        tool.Close()
    run.oss.update_status()
    run.write_json(f"{folder}/after.json", state(run, plan, beam_fields))
    run.attempt(
        f"{folder} merit_function.csv",
        lambda: run.write_csv(f"{folder}/merit_function.csv", merit_rows(run)),
    )
    run.oss.save_as(run.path(f"{folder}/system.zmx").resolve())
    run.write_json(f"{folder}/optimise_run.json", record)
    LOG.info("  merit %s -> %s", record.get("initial_merit"), record.get("final_merit"))


def do_optimise(
    run: Any,
    plan: dict[str, Any],
    open_file: Callable[[], dict[str, Any]],
    fields: Callable[[dict[str, Any]], list[tuple[float, float]]],
) -> None:
    """Optimise the exported file once for each criterion of ``plan``, each from the file as
    exported (``open_file`` opens it and returns the system read from it; ``fields`` gives its
    fields' normalised (hx, hy))."""
    for criterion in plan["criteria"]:
        run.attempt(
            f"{OPTIMISE_FOLDER} {criterion}",
            lambda criterion=criterion: optimise_once(run, plan, criterion, open_file, fields),
        )
