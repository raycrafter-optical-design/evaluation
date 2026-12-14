"""Run Zemax's analysis windows for ``make_zemax_reference.py`` and write what they give.

``run`` is that script's ``Run``. ZOSPy is not imported here, and NumPy only when a plot is
written, so this module can be imported and tested anywhere.
"""

from __future__ import annotations

import logging
import math
from typing import Any

from evaluation_tools.from_zemax.zemax_settings import without_folder

LOG = logging.getLogger("make_zemax_reference")


def plain(value: Any) -> Any:
    """A .NET value as something JSON and CSV can hold; numbers that are not finite are None."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (bool, int, str)) or value is None:
        return value
    return str(value)


def set_setting(settings: Any, name: str, value: Any) -> None:
    """Set one setting of an analysis.

    ``Field`` and ``Wavelength`` take a number (``"all"`` for every one), and ``Surface`` a number
    (set through ``SetSurfaceNumber`` where the setting is an object that has it). Text is a
    member of the setting's own enumeration, unless the setting itself is text (a file name, as
    Geometric Image Analysis's ``File``). A setting this version does not have is an error,
    so nothing runs with a setting silently missing.
    """
    if not hasattr(settings, name):
        raise AttributeError(f"the analysis has no setting {name!r}")
    current = getattr(settings, name)
    if name == "Field":
        current.UseAllFields() if value == "all" else current.SetFieldNumber(value)
    elif name == "Wavelength":
        current.UseAllWavelengths() if value == "all" else current.SetWavelengthNumber(value)
    elif name == "Surface" and hasattr(current, "SetSurfaceNumber"):
        current.SetSurfaceNumber(value)  # an IAS_Surface object, not a number
        if hasattr(current, "GetSurfaceNumber") and current.GetSurfaceNumber() != value:
            raise RuntimeError(
                f"the analysis's surface is {current.GetSurfaceNumber()}, not {value}"
            )
    elif isinstance(value, str) and not isinstance(current, str):
        setattr(settings, name, getattr(type(current), value))
    else:
        setattr(settings, name, value)


def run_analysis(run: Any, relative: str, analysis_name: str, values: dict[str, Any]) -> None:
    """Run one analysis window; write its text, and its curves and grids if it has any.

    Files: ``<relative>.txt``, ``<relative>_curves.csv``, ``<relative>_grid.csv``.
    """
    kind = getattr(run.zos.ZOSAPI.Analysis.AnalysisIDM, analysis_name)
    analysis = run.oss.Analyses.New_Analysis_SettingsFirst(kind)
    try:
        settings = analysis.GetSettings()
        for name, value in values.items():
            set_setting(settings, name, value)
        analysis.ApplyAndWaitForCompletion()
        results = analysis.GetResults()
        for i in range(results.NumberOfMessages):
            run.warn(f"{relative}: Zemax says {results.GetMessageAt(i).Text!r}")
        write_text(run, relative, results)
        write_curves(run, relative, results)
        write_grid(run, relative, results)
    finally:
        analysis.Close()


def write_text(run: Any, relative: str, results: Any) -> None:
    """Write the text of an analysis as UTF-8 (Zemax writes UTF-16), without its folder."""
    path = run.path(f"{relative}.txt")
    if not results.GetTextFile(str(path.resolve())):
        run.warn(f"{relative}: Zemax reports that the text was not written")
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16")
    else:
        text = raw.decode("utf-8-sig", errors="replace")
    text = without_folder(text.replace("\r\n", "\n"))
    path.write_text(text, encoding="utf-8", newline="\n")


def write_curves(run: Any, relative: str, results: Any) -> None:
    """Write every curve of a plot, in full precision, one point per row."""
    import numpy as np

    rows = []
    for index in range(results.NumberOfDataSeries):
        series = results.GetDataSeries(index)
        x = np.array(list(series.XData.Data), dtype=float)
        y = np.array(list(series.YData.Data), dtype=float)
        y = y.reshape(series.YData.Rows, series.YData.Cols)
        for column, label in enumerate(series.SeriesLabels):
            for point, x_value in enumerate(x):
                rows.append(
                    {
                        "plot": index,
                        "description": series.Description,
                        "curve": label,
                        "x_label": series.XLabel,
                        "x": plain(float(x_value)),
                        "y": plain(float(y[point, column])),
                    }
                )
    if rows:
        run.write_csv(f"{relative}_curves.csv", rows)


def write_grid(run: Any, relative: str, results: Any) -> None:
    """Write the first grid of a map: lines starting ``#`` give its axes, then one line per row."""
    import numpy as np

    if results.NumberOfDataGrids == 0:
        return
    grid = results.GetDataGrid(0)
    values = np.array(grid.Values, dtype=float)
    header = {
        "description": grid.Description,
        "x_label": grid.XLabel,
        "y_label": grid.YLabel,
        "value_label": grid.ValueLabel,
        "min_x": grid.MinX,
        "min_y": grid.MinY,
        "dx": grid.Dx,
        "dy": grid.Dy,
        "nx": grid.Nx,
        "ny": grid.Ny,
    }
    with run.path(f"{relative}_grid.csv").open("w", newline="\n", encoding="utf-8") as stream:
        for key, value in header.items():
            stream.write(f"# {key}: {value}\n")
        for row in values:
            stream.write(",".join(f"{value:.12g}" for value in row) + "\n")


def write_analyses(run: Any, folder: str, analyses: list[tuple[str, str, dict[str, Any]]]) -> None:
    """Run a list of analyses into a folder."""
    for name, zemax_name, values in analyses:
        relative = f"{folder}/{name}"
        run.attempt(
            f"{relative} ({zemax_name})",
            lambda r=relative, z=zemax_name, v=values: run_analysis(run, r, z, v),
        )
        LOG.info("  %s", relative)
