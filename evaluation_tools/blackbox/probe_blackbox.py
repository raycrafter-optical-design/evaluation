# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["zospy==2.2.0", "numpy"]
# ///
"""Find out what OpticStudio's API gives through a vendor black box (evaluation #26, #29).

Run on the Windows PC that has OpticStudio::

    uv run probe_blackbox.py                 # every .zar in the repository's blackbox_files/
    uv run probe_blackbox.py --only SL50     # only archives whose name contains "SL50"
    uv run probe_blackbox.py --design Cousa  # a design in designs/blackbox/ (archive or loose files)
    uv run probe_blackbox.py --design Cousa --transmission   # only what Zemax says of its loss

For each archive it restores the files, loads the system and records:

- the surfaces and system settings,
- first-order and pupil operands,
- whether rays traced from given positions and directions (what a surrogate would be sampled
  with) agree with rays traced from field and pupil coordinates,
- which surfaces report ray data, and what optical path and wavefront numbers come through,
- which rays beyond the file's own fields and scanner position still get through,
- how fast rays are traced.

With ``--transmission`` nothing else is probed: ``transmission_probe.py`` traces rays through the box
polarised and unpolarised, at the wavelengths its surrogate is sampled at, to find out whether
Zemax models any loss in the box (RayCrafter #289); the result is ``transmission.json``.

Nothing here reads or alters the contents of a black box: it only asks Zemax to trace through it.
Every step is tried on its own, so one that fails is recorded and the run goes on. Results are
written to ``probe_output/<archive>/probe.json``.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import time
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

# This is run as a script, so the repository is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation_tools.blackbox.box_groups import (  # noqa: E402
    black_box_surfaces,
    group_of,
    isolate_group,
    lens_names,
)
from evaluation_tools.blackbox.boxes_as_one import make_one  # noqa: E402
from evaluation_tools.from_zemax import zemax_replaced_glass  # noqa: E402
from evaluation_tools.from_zemax.zemax_archive import (  # noqa: E402
    black_box_folder,
    black_boxes_for_zemax,
    lens_file_in,
    opened_lens_file,
    restore_archive,
)
from evaluation_tools.from_zemax.zemax_settings import (  # noqa: E402
    BOX_GROUPS,
    BOXES_AS_ONE,
    find_design,
    load_settings,
)

OPERANDS = ["EFFL", "ISFN", "WFNO", "EPDI", "ENPP", "EXPD", "EXPP"]
PUPIL_POINTS = [(0.0, 0.0), (0.0, 1.0), (0.0, -1.0), (1.0, 0.0), (0.0, 0.5), (0.7, 0.7)]
# Rays launched at the surface before the box, well beyond the files' own fields and scanner
# position, to see where the box stops passing them.
DOMAIN_ANGLES_DEG = [0.0, 5.0, 10.0, 12.0, 15.0, 20.0, 25.0]
DOMAIN_HEIGHTS_MM = [-15.0, -10.0, -5.0, -2.0, 0.0, 2.0, 5.0, 10.0, 15.0]
TIMING_RAYS = 20000
RAY_COLUMNS = ["ray", "error", "vignette", "x", "y", "z", "l", "m", "n"]
RAY_COLUMNS += ["normal_l", "normal_m", "normal_n"]
# A trace from position and direction gives no optical path
NORMALISED_COLUMNS = [*RAY_COLUMNS, "opd", "intensity"]
DIRECT_COLUMNS = [*RAY_COLUMNS, "intensity"]


def plain(value: Any) -> Any:
    """A .NET value as something JSON can hold; numbers that are not finite become None."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (bool, int, str)) or value is None:
        return value
    return str(value)


def describe_overloads(method: Any) -> Any:
    """What a pythonnet method says about its overloads, as text (it never raises).

    pythonnet 3 has ``method.Overloads`` and pythonnet 2 ``method.__overloads__``; ``__doc__``
    lists the signatures in both. Whichever exists is recorded.
    """
    found: dict[str, Any] = {}
    for attribute in ("Overloads", "__overloads__", "__doc__"):
        try:
            value = getattr(method, attribute)
            found[attribute] = (
                str(value)
                if isinstance(value, str) or value is None
                else [str(item) for item in value]
            )
        except Exception as error:  # noqa: BLE001  (missing, or not iterable)
            found[attribute] = f"not available: {type(error).__name__}"
    return found


# The ways of calling ``IBatchRayTrace.CreateNormPol`` and the batch's ``AddRay``, in the order
# tried. ``create`` and ``add`` take the Jones vector (x, y) and give the arguments after the ray
# count and ray type (``create`` also takes the surface the rays are traced to).
# Sources (checked 2026-12-06; the pages are for 2025 R2, the 24.1 manual was not reachable):
#   the Zemax developer docs /docs/zos-api-interface-2025-r2/
#     interface_z_o_s_a_p_i_1_1_tools_1_1_ray_trace_1_1_i_batch_ray_trace.xhtml
#       CreateNormPol(int MaxRays, RaysType rayType, double Ex, double Ey, double phaX,
#                     double phaY, int toSurface) -> IRayTraceNormPolData
#     ..._i_ray_trace_norm_pol_data.xhtml
#       AddRay(int waveNumber, double Hx, double Hy, double Px, double Py,
#              double exr, double exi, double eyr, double eyi, double ezr, double ezi)
#       ReadNextResult(out int rayNumber, out int ErrorCode, out double exr, out double exi,
#              out double eyr, out double eyi, out double ezr, out double ezi, out double intensity)
#     (ReadNextResultFull adds the position and direction cosines.)
# The first run failed with ``CreateNormPol(int, RaysType, int)``, which has no Ex/Ey/phase.
POLARISED_CALLS: dict[str, dict[str, Callable[..., tuple]]] = {
    "documented: Ex, Ey, phases in Create; field components in AddRay": {
        "create": lambda jones, surface: (*jones, 0.0, 0.0, surface),
        "add": lambda jones: (jones[0], 0.0, jones[1], 0.0, 0.0, 0.0),
    },
    "Ex, Ey, phases in Create; AddRay with only the ray": {
        "create": lambda jones, surface: (*jones, 0.0, 0.0, surface),
        "add": lambda jones: (),
    },
    "Ex, Ey, phases in Create; AddRay with Ex, Ey and phases": {
        "create": lambda jones, surface: (*jones, 0.0, 0.0, surface),
        "add": lambda jones: (*jones, 0.0, 0.0),
    },
}


def polarised_result(values: list[Any]) -> dict[str, Any]:
    """A polarised ray's result from ``ReadNextResult``'s outputs after its success flag.

    The documented outputs are (ray, error, exr, exi, eyr, eyi, ezr, ezi, intensity); a version
    may add a vignetting code after the error, or (``ReadNextResultFull``) the position and
    direction cosines. The layout is chosen by length; the intensity is always last. A vignetting
    code that is not given reads as 0.
    """
    fields = ["exr", "exi", "eyr", "eyi", "ezr", "ezi"]
    layouts = {
        9: ["ray", "error", *fields, "intensity"],
        10: ["ray", "error", "vignette", *fields, "intensity"],
        15: ["ray", "error", "x", "y", "z", "l", "m", "n", *fields, "intensity"],
    }
    if len(values) not in layouts:
        raise RuntimeError(f"ReadNextResult gave {len(values)} outputs after its flag: {values}")
    result = {key: plain(v) for key, v in zip(layouts[len(values)], values)}
    result.setdefault("vignette", 0)
    return result


class Probe:
    """One loaded archive: the connection, what was found and what failed."""

    def __init__(self, zos: Any, oss: Any) -> None:
        self.zos, self.oss = zos, oss
        self.found: dict[str, Any] = {}
        self.failed: dict[str, str] = {}
        # Whether several black boxes are one lens (set by ``boxes_as_one.make_one``)
        self.boxes_as_one = False
        # How the polarised trace was called (see ``trace_polarised``); kept in the JSON
        self.polarised_choice: str | None = None
        self.polarised_calls: dict[str, str] = {}
        self.overloads: dict[str, Any] = {}
        self.found["polarised trace calls"] = self.polarised_calls
        self.found["method overloads"] = self.overloads

    def attempt(self, step: str, function: Callable[[], Any]) -> Any:
        """Run ``function`` and keep its result under ``step``; on failure keep the traceback."""
        try:
            result = function()
        except Exception:  # noqa: BLE001  (OpticStudio raises .NET exceptions of many kinds)
            print(f"    FAILED {step}")
            self.failed[step] = traceback.format_exc()
            return None
        self.found[step] = result
        print(f"    done {step}")
        return result

    def status(self) -> str:
        """Zemax's own message on the state of the system (empty when it can be traced)."""
        try:
            return str(self.oss.update_status())
        except Exception as error:  # noqa: BLE001  (a .NET exception)
            return f"could not be read: {error}"

    def operand(self, name: str, int1: int = 0, int2: int = 0, *data: float) -> Any:
        """The value of one merit function operand, without adding it to the merit function."""
        kind = getattr(self.zos.ZOSAPI.Editors.MFE.MeritOperandType, name)
        padded = [*data, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0][:6]
        return plain(float(self.oss.MFE.GetOperandValue(kind, int1, int2, *padded)))

    def trace(
        self,
        rays: list[tuple],
        to_surface: int,
        wavelength: int,
        from_surface: int | None = None,
    ) -> list[dict[str, Any]]:
        """Batch trace unpolarized real rays.

        With ``from_surface`` the rays are ``(x, y, z, l, m, n)`` in that surface's axes;
        without it they are ``(hx, hy, px, py)`` and the OPD against the chief ray is asked for.
        """
        tool = self.oss.Tools.OpenBatchRayTrace()
        try:
            tools = self.zos.ZOSAPI.Tools.RayTrace
            if from_surface is None:
                batch = tool.CreateNormUnpol(len(rays), tools.RaysType.Real, to_surface)
                for ray in rays:
                    batch.AddRay(wavelength, *ray, tools.OPDMode.CurrentAndChief)
            else:
                batch = tool.CreateDirectUnpol(
                    len(rays), tools.RaysType.Real, from_surface, to_surface
                )
                for ray in rays:
                    batch.AddRay(wavelength, *ray)
            tool.RunAndWaitForCompletion()
            batch.StartReadingResults()
            columns = NORMALISED_COLUMNS if from_surface is None else DIRECT_COLUMNS
            results = []
            missing = 0
            for _ in rays:
                values = list(batch.ReadNextResult())
                missing += not values[0]  # the first says whether there was a result
                results.append({key: plain(v) for key, v in zip(columns, values[1:])})
            if missing:
                # Zemax gives no result (all zeros, error code 0) when the system cannot be
                # traced at all; say so, with Zemax's own words, rather than return zeros.
                raise RuntimeError(
                    f"Zemax's batch ray trace gave no result for {missing} of {len(rays)} rays "
                    f"(to surface {to_surface}, wavelength {wavelength}); tool error: "
                    f"{getattr(tool, 'ErrorMessage', None)}; system status: {self.status()}"
                )
            return results
        finally:
            tool.Close()

    def trace_polarised(
        self,
        rays: list[tuple],
        to_surface: int,
        wavelength: int,
        jones: tuple[float, float],
    ) -> list[dict[str, Any]]:
        """Batch trace polarised real rays by field and pupil coordinates ``(hx, hy, px, py)``,
        with the Jones vector ``jones`` (x, y, no phase) going in: coatings and Fresnel losses
        apply to the intensity that comes out.

        The ZOS-API's signature for this has differed between versions, so the ways of calling it
        in ``POLARISED_CALLS`` are tried in order; the first that works is kept for later calls and
        every one's outcome is in ``self.polarised_calls`` (and so in the JSON), with the
        overloads the .NET method reports.

        Raises
        ------
        RuntimeError
            If every way of calling it failed (the message gives each one's error).
        """
        order = [self.polarised_choice] if self.polarised_choice else list(POLARISED_CALLS)
        errors = {}
        for name in order:
            try:
                results = self._polarised_with(name, rays, to_surface, wavelength, jones)
            except Exception as error:  # noqa: BLE001  (a .NET exception, or Zemax's own)
                errors[name] = f"{type(error).__name__}: {error}"
                self.polarised_calls[name] = errors[name]
                continue
            self.polarised_choice = name
            self.polarised_calls[name] = "worked"
            return results
        raise RuntimeError(f"every way of calling CreateNormPol failed: {errors}")

    def _polarised_with(
        self,
        name: str,
        rays: list[tuple],
        to_surface: int,
        wavelength: int,
        jones: tuple[float, float],
    ) -> list[dict[str, Any]]:
        """One trace with one of the ways of calling ``CreateNormPol`` (``POLARISED_CALLS``)."""
        tool = self.oss.Tools.OpenBatchRayTrace()
        try:
            tools = self.zos.ZOSAPI.Tools.RayTrace
            create = POLARISED_CALLS[name]["create"]
            self.overloads.setdefault("CreateNormPol", describe_overloads(tool.CreateNormPol))
            batch = tool.CreateNormPol(len(rays), tools.RaysType.Real, *create(jones, to_surface))
            self.overloads.setdefault("AddRay (polarised)", describe_overloads(batch.AddRay))
            self.overloads.setdefault(
                "ReadNextResult (polarised)", describe_overloads(batch.ReadNextResult)
            )
            for ray in rays:
                batch.AddRay(wavelength, *ray, *POLARISED_CALLS[name]["add"](jones))
            tool.RunAndWaitForCompletion()
            batch.StartReadingResults()
            results = []
            missing = 0
            for _ in rays:
                values = list(batch.ReadNextResult())
                missing += not values[0]
                results.append(polarised_result(values[1:]))
            if missing:
                raise RuntimeError(
                    f"Zemax's polarised batch ray trace gave no result for {missing} of "
                    f"{len(rays)} rays (to surface {to_surface}, wavelength {wavelength}); "
                    f"tool error: {getattr(tool, 'ErrorMessage', None)}; system status: "
                    f"{self.status()}"
                )
            return results
        finally:
            tool.Close()


def load_system(probe: Probe, folder: Path) -> str:
    """Load the restored lens file; return its name."""
    return load_lens_file(probe, lens_file_in(folder))


def load_lens_file(probe: Probe, source: Path) -> str:
    """Load a lens file and return its name (not None, which ``Probe.attempt`` reads as a
    failure). ZOSPy's ``load`` returns nothing and does not say if Zemax refused the file, so a
    system with no surfaces is taken as a failed load, as ``make_zemax_reference`` does.

    Raises
    ------
    RuntimeError
        If Zemax did not load it.
    """
    probe.oss.load(source)
    if probe.oss.LDE.NumberOfSurfaces < 3:
        raise RuntimeError(f"Zemax did not load {source}: it has no surfaces")
    return source.name


def read_surfaces(probe: Probe) -> list[dict[str, Any]]:
    """The Lens Data Editor, as far as it can be read."""
    rows = []
    for index in range(probe.oss.LDE.NumberOfSurfaces):
        surface = probe.oss.LDE.GetSurfaceAt(index)
        rows.append(
            {
                "surface": index,
                "type": plain(surface.TypeName),
                "comment": plain(surface.Comment),
                "radius": plain(surface.Radius),
                "thickness": plain(surface.Thickness),
                "material": plain(surface.Material),
                "semi_diameter": plain(surface.SemiDiameter),
                "is_stop": plain(surface.IsStop),
            }
        )
    return rows


def read_settings(probe: Probe) -> dict[str, Any]:
    """Aperture, fields and wavelengths."""
    data = probe.oss.SystemData
    fields = [data.Fields.GetField(i + 1) for i in range(data.Fields.NumberOfFields)]
    waves = [
        data.Wavelengths.GetWavelength(i + 1) for i in range(data.Wavelengths.NumberOfWavelengths)
    ]
    return {
        "aperture_type": plain(data.Aperture.ApertureType),
        "aperture_value": plain(data.Aperture.ApertureValue),
        "afocal_image_space": plain(data.Aperture.AFocalImageSpace),
        "ray_aiming": plain(data.RayAiming.RayAiming),
        "field_type": plain(data.Fields.GetFieldType()),
        "fields": [{"x": plain(f.X), "y": plain(f.Y)} for f in fields],
        "wavelengths_um": [plain(w.Wavelength) for w in waves],
        "primary_wavelength": next(i + 1 for i, w in enumerate(waves) if w.IsPrimary),
    }


def box_surface(surfaces: list[dict[str, Any]]) -> int:
    """The index of the black box surface."""
    found = [row["surface"] for row in surfaces if "black" in str(row["type"]).lower()]
    if len(found) != 1:
        raise RuntimeError(f"expected one black box surface, found {found}")
    return found[0]


def box_span(probe: Probe, surfaces: list[dict[str, Any]]) -> tuple[int, int]:
    """The surfaces of the lens's first and last black box: the same one twice, unless several
    boxes are one lens (``boxes_as_one.make_one``). Light enters at the surface before the first
    and is out at the surface after the last."""
    if not getattr(probe, "boxes_as_one", False):
        return (box_surface(surfaces),) * 2
    found = black_box_surfaces(surfaces)
    return found[0], found[-1]


def field_points(settings: dict[str, Any]) -> list[tuple[float, float]]:
    """The file's fields as normalised coordinates (radial normalisation, fields along x and y)."""
    largest = max(math.hypot(f["x"], f["y"]) for f in settings["fields"]) or 1.0
    return [(f["x"] / largest, f["y"] / largest) for f in settings["fields"]]


def ray_agreement(probe: Probe, box: int, last: int, settings: dict[str, Any]) -> dict[str, Any]:
    """Trace the same rays by field and pupil, and from their own position and direction, to each
    surface from the (first) box to the one after the ``last``, and to the image."""
    image = probe.oss.LDE.NumberOfSurfaces - 1
    wave = settings["primary_wavelength"]
    rays = [(hx, hy, px, py) for hx, hy in field_points(settings) for px, py in PUPIL_POINTS]
    at_launch = probe.trace(rays, box - 1, wave)
    launched = [tuple(r[key] for key in ("x", "y", "z", "l", "m", "n")) for r in at_launch]
    result: dict[str, Any] = {"by_field_and_pupil": {}, "from_position_and_direction": {}}
    for surface in sorted({*range(box, last + 2), image}):
        by_field = probe.trace(rays, surface, wave)
        direct = probe.trace(launched, surface, wave, from_surface=box - 1)
        result["by_field_and_pupil"][surface] = by_field
        result["from_position_and_direction"][surface] = direct
        differences = [
            abs(a[key] - b[key])
            for a, b in zip(by_field, direct)
            if a["error"] == 0 and b["error"] == 0
            for key in ("x", "y", "l", "m")
        ]
        result[f"largest_difference_surface_{surface}"] = max(differences, default=None)
        result[f"rays_compared_surface_{surface}"] = len(differences) // 4
    result["rays"] = rays
    result["launched"] = launched
    return result


def optical_path(
    probe: Probe, box: int, last: int, settings: dict[str, Any]
) -> list[dict[str, Any]]:
    """Zemax's optical path operand at the surfaces around the box, for a few rays."""
    image = probe.oss.LDE.NumberOfSurfaces - 1
    wave = settings["primary_wavelength"]
    rows = []
    for hx, hy in field_points(settings):
        for px, py in PUPIL_POINTS:
            row: dict[str, Any] = {"hx": hx, "hy": hy, "px": px, "py": py}
            for surface in sorted({*range(box - 1, last + 2), image}):
                row[f"opth_{surface}"] = probe.operand("OPTH", surface, wave, hx, hy, px, py)
            rows.append(row)
    return rows


def wavefront(probe: Probe, settings: dict[str, Any]) -> list[dict[str, Any]]:
    """RMS spot and wavefront operands for each field."""
    wave = settings["primary_wavelength"]
    rows = []
    for hx, hy in field_points(settings):
        row: dict[str, Any] = {"hx": hx, "hy": hy}
        for name in ("RSCE", "RWCE", "RWCH"):
            row[name] = probe.operand(name, 6, wave, hx, hy)
        rows.append(row)
    return rows


def zernike_text(probe: Probe, folder: Path) -> str:
    """The Zernike Standard Coefficients window's text for the first field."""
    ids = probe.zos.ZOSAPI.Analysis.AnalysisIDM
    analysis = probe.oss.Analyses.New_Analysis(ids.ZernikeStandardCoefficients)
    try:
        analysis.ApplyAndWaitForCompletion()
        target = folder / "zernike.txt"
        analysis.GetResults().GetTextFile(str(target))
        return target.read_text(encoding="utf-16")
    finally:
        analysis.Close()


def accepted_domain(
    probe: Probe, box: int, last: int, settings: dict[str, Any]
) -> list[dict[str, Any]]:
    """Which meridional rays, beyond the file's own, get through to the surface after the box."""
    rays, labels = [], []
    for angle in DOMAIN_ANGLES_DEG:
        for height in DOMAIN_HEIGHTS_MM:
            radians = math.radians(angle)
            rays.append((0.0, height, 0.0, 0.0, math.sin(radians), math.cos(radians)))
            labels.append({"angle_deg": angle, "height_mm": height})
    results = probe.trace(rays, last + 1, settings["primary_wavelength"], from_surface=box - 1)
    return [{**label, **result} for label, result in zip(labels, results)]


def timing(probe: Probe, box: int, last: int, settings: dict[str, Any]) -> dict[str, float]:
    """How long a large batch takes."""
    rays = [(0.0, 1e-4 * (i % 100), 0.0, 0.0, 0.0, 1.0) for i in range(TIMING_RAYS)]
    start = time.perf_counter()
    probe.trace(rays, last + 1, settings["primary_wavelength"], from_surface=box - 1)
    return {"rays": TIMING_RAYS, "seconds": time.perf_counter() - start}


def probe_loaded(probe: Probe, scratch: Path) -> None:
    """Everything asked of a system that is loaded; each step is tried on its own."""
    surfaces = probe.attempt("surfaces", lambda: read_surfaces(probe))
    settings = probe.attempt("settings", lambda: read_settings(probe))
    for name in OPERANDS:
        probe.attempt(f"operand {name}", lambda name=name: probe.operand(name, 0, 0))
    span = surfaces and probe.attempt("box span", lambda: box_span(probe, surfaces))
    if span and settings:
        box, last = span
        probe.found["box surface"] = box
        probe.attempt("ray agreement", lambda: ray_agreement(probe, box, last, settings))
        probe.attempt("optical path", lambda: optical_path(probe, box, last, settings))
        probe.attempt("wavefront", lambda: wavefront(probe, settings))
        probe.attempt("zernike text", lambda: zernike_text(probe, scratch))
        probe.attempt("accepted domain", lambda: accepted_domain(probe, box, last, settings))
        probe.attempt("timing", lambda: timing(probe, box, last, settings))


def probe_wanted(probe: Probe, scratch: Path, name_of_lens: str, transmission: bool) -> None:
    """Probe a loaded system: all of ``probe_loaded``, or with ``transmission`` only what Zemax
    says of the box's loss (``transmission_probe``)."""
    if not transmission:
        probe_loaded(probe, scratch)
        return
    from transmission_probe import probe_transmission_loaded  # a neighbour, run as a script

    surfaces = probe.attempt("surfaces", lambda: read_surfaces(probe))
    settings = probe.attempt("settings", lambda: read_settings(probe))
    if surfaces and settings:
        probe_transmission_loaded(probe, name_of_lens, surfaces, settings, scratch)


def write_probe(
    probe: Probe, archive_name: str, destination: Path, file_name: str = "probe.json"
) -> int:
    """Write ``probe.json`` (``file_name``) and return how many steps failed."""
    destination.mkdir(parents=True, exist_ok=True)
    content = {"archive": archive_name, "found": probe.found, "failed": probe.failed}
    (destination / file_name).write_text(json.dumps(content, indent=1), encoding="utf-8")
    return len(probe.failed)


def probe_archive(
    zos: Any, oss: Any, archive: Path, output: Path, transmission: bool = False
) -> int:
    """Probe one archive, write ``probe.json`` (``transmission.json`` with ``transmission``) and
    return how many steps failed."""
    print(archive.name)
    probe = Probe(zos, oss)
    # The restored files stay in a temporary folder: Zemax must be able to write beside them
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary) / "restored"
        scratch = Path(temporary) / "scratch"
        folder.mkdir()
        scratch.mkdir()
        restored = probe.attempt("restore", lambda: restore_archive(oss, archive, folder))
        listed = (restored or {}).get("files_in_archive", [])
        probe.attempt(
            "black boxes", lambda: black_boxes_for_zemax(folder, black_box_folder(zos), listed)
        )
        if probe.attempt("load", lambda: load_system(probe, folder)) is not None:
            probe_wanted(probe, scratch, archive.stem, transmission)
        oss.new()  # let go of the files before the temporary folder is removed
    file_name = "transmission.json" if transmission else "probe.json"
    return write_probe(probe, archive.name, output / archive.stem, file_name)


def probe_design(
    zos: Any, oss: Any, design_dir: Path, output: Path, transmission: bool = False
) -> int:
    """Probe a design's lens (opened as ``make_zemax_reference.py`` opens it: from its archive,
    or from its loose vendor files), write ``probe.json`` (``transmission.json`` with
    ``transmission``) and return how many steps failed.

    ``probe.json`` names the lens file as its ``archive``, as ``sample_blackbox.py`` does, so
    that ``fit_blackbox.py`` can check the two are of the same file.

    A design with several boxes (``box_groups``) is probed one box at a time, the file opened
    afresh for each, into a folder for each (``box_groups.lens_names``).
    """
    settings = load_settings(design_dir)
    return sum(
        probe_lens(zos, oss, design_dir, settings, lens_name, output, transmission)
        for lens_name in lens_names(design_dir.name, settings)
    )


def probe_lens(
    zos: Any,
    oss: Any,
    design_dir: Path,
    settings: dict[str, Any],
    lens_name: str,
    output: Path,
    transmission: bool,
) -> int:
    """``probe_design`` for its one lens, or for one of its ``box_groups``."""
    print(lens_name)
    probe = Probe(zos, oss)
    group = group_of(design_dir.name, settings, lens_name)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        scratch = Path(temporary)

        def run() -> None:
            with opened_lens_file(zos, oss, design_dir, settings) as (source, record):
                probe.found["vendor files"] = record
                if probe.attempt("load", lambda: load_lens_file(probe, source)) is None:
                    return
                if zemax_replaced_glass.SETTING in settings:  # as make_zemax_reference runs it
                    plan = settings[zemax_replaced_glass.SETTING]
                    replaced = probe.attempt(
                        "replaced glass",
                        lambda: zemax_replaced_glass.replace_glass(zos, probe.oss, plan),
                    )
                    if replaced is None:  # not the system Zemax's reference is made of
                        return
                    probe.found["replaced glass"] = replaced
                if group is not None:
                    isolated = probe.attempt(
                        "box group", lambda: isolate_group(probe, settings[BOX_GROUPS], group)
                    )
                    if isolated is None:
                        return
                if BOXES_AS_ONE in settings:
                    plan = settings[BOXES_AS_ONE]
                    if probe.attempt("boxes as one", lambda: make_one(probe, plan)) is None:
                        return
                probe_wanted(probe, scratch, lens_name, transmission)

        try:
            run()
        except SystemExit as error:  # a vendor file missing or changed: nothing was probed
            probe.failed["open vendor files"] = str(error)
    name = Path(settings.get("zar") or settings["zmx"]).name
    file_name = "transmission.json" if transmission else "probe.json"
    return write_probe(probe, name, output / lens_name, file_name)


def main() -> int:
    """Probe every archive."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--files", type=Path, default=Path(__file__).resolve().parents[2] / "blackbox_files"
    )
    parser.add_argument("--only", help="only archives whose name contains this")
    parser.add_argument(
        "--design", nargs="+", help="designs in designs/blackbox/ (instead of the archives)"
    )
    parser.add_argument(
        "--transmission",
        action="store_true",
        help="only ask what Zemax says of the box's loss: writes transmission.json",
    )
    arguments = parser.parse_args()
    designs = [find_design(name) for name in arguments.design or []]
    archives = []
    if not designs:
        archives = sorted(arguments.files.glob("*.zar"))
        if arguments.only:
            archives = [a for a in archives if arguments.only.lower() in a.name.lower()]
        if not archives:
            raise SystemExit(f"No .zar files to probe in {arguments.files}")
    if sys.platform != "win32":
        raise SystemExit("OpticStudio's API needs Windows: run this on the Zemax PC.")

    import zospy

    zos = zospy.ZOS()
    oss = zos.connect("standalone")
    versions = {"zospy": zospy.__version__, "opticstudio": str(zos.version)}
    print(versions)
    output = arguments.files / "probe_output"
    output.mkdir(exist_ok=True)
    (output / "versions.json").write_text(json.dumps(versions), encoding="utf-8")
    wanted = arguments.transmission
    failures = sum(probe_archive(zos, oss, archive, output, wanted) for archive in archives)
    failures += sum(probe_design(zos, oss, design, output, wanted) for design in designs)
    print(
        f"Finished: {len(archives) + len(designs)} lenses, {failures} failed steps. "
        f"Results in {output}"
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
