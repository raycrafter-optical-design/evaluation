"""Why some numbers of the remote focusing instruments differ from Zemax's: each cause put to a
test (``instrument_designs``, raycrafter #605).

- **The ray slopes.** The exported file holds water as a model glass, whose index in Zemax is
  1.5e-7 from RayCrafter's. The file is traced without RayCrafter or Zemax (``zmx_plain_trace``),
  once with RayCrafter's indices and once with Zemax's own: only the second gives Zemax's slopes.
- **The RMS wavefront.** Both programs measure it from the sphere of the exit pupil, but not of the
  same pupil. RayCrafter's is the image of the fast scanner, about 2 mm from the focus; Zemax's is
  that of its stop, the start of the beam, which is at infinity here. RayCrafter's number is worked
  out again with its pupil put at infinity, nothing else changed. The rest of the difference is
  what the cause does not explain.
- **The Strehl ratio**, at the scan position, and at the plane in or out of focus, that differ most.
  The same pupil at infinity, every ray counted the same, as Zemax does, and read at Zemax's pixels.
  It explains part of the larger differences only; what is left has no known cause.

Run from the repository root (about three minutes for all six), once Zemax has been run. It writes
``raycrafter_analysis/causes_check.json``, which the text of the pages quotes::

    uv run python -m evaluation_tools.from_raycrafter.instrument_causes [<design> ...]
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import numpy as np
from raycrafter import Bench
from raycrafter.core import wavefront

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter.compare_zemax import geometric_slopes
from evaluation_tools.from_raycrafter.instrument_check import (
    OUTPUT,
    PREDICTIONS,
    apart,
    at_rest_configuration,
    file_of,
    zemax_indices,
    zemax_numbers,
)
from evaluation_tools.from_raycrafter.instrument_designs import DESIGNS, FROM_RAYCRAFTER
from evaluation_tools.from_raycrafter.strehl_evidence import equal_amplitude_rays
from evaluation_tools.from_raycrafter.zmx_plain_trace import in_configuration, trace
from evaluation_tools.from_zemax import zemax_reference as zemax

CHECKED = "raycrafter_analysis/causes_check.json"
REMOTE_FOCUSING = [name for name in DESIGNS if name.startswith("remote_focusing")]


@contextmanager
def exit_pupil_at_infinity() -> Iterator[None]:
    """Make RayCrafter measure the wavefront from a plane, as from an exit pupil at infinity: the
    one change, so that the sum is RayCrafter's own."""
    original = wavefront._exit_pupil_to_image_mm
    wavefront._exit_pupil_to_image_mm = lambda _state: float("inf")
    try:
        yield
    finally:
        wavefront._exit_pupil_to_image_mm = original


def slope_differences(folder: Path, name: str, predicted: dict[str, Any]) -> dict[str, float]:
    """The worst difference of the ray slopes at the image between Zemax and the plain trace of
    the file, scanners at rest, with RayCrafter's indices and with Zemax's."""
    file = file_of(name)
    surfaces = in_configuration(
        file, at_rest_configuration(predicted["configurations"])["configuration"]
    )
    rays = zemax.rays_by(folder / "as_exported" / "rays_at_image.csv", "field")[1]
    theirs = np.column_stack(
        geometric_slopes(rays, load_json(folder / "as_exported" / "system.json"))
    )
    radius_mm = file.beam_mm / 2.0
    worst = {}
    for whose, indices in (
        ("raycrafter", predicted["glass_indices"]),
        ("zemax", zemax_indices(folder, name, predicted["glass_indices"])),
    ):
        traced = trace(
            surfaces,
            radius_mm * rays["px"],
            radius_mm * rays["py"],
            index_of=indices.__getitem__,
            into_image=False,
        )
        slopes = traced.directions[:, :2] / traced.directions[:, 2:]
        worst[f"with_{whose}_indices"] = float(np.linalg.norm(slopes - theirs, axis=1).max())
    return worst


def field_of(bench: Bench, configuration: dict[str, Any]) -> int:
    """The bench's field at a configuration's scan position."""
    angles = configuration["scan_angles_deg"]
    return next(field.index for field in bench.fields if np.allclose(field.scan_angles_deg, angles))


def strehl_summed_as_zemax(bench: Bench, folder: Path, field: int) -> float:
    """RayCrafter's Strehl ratio of a field, summed and read as Zemax's (module docstring)."""
    pixel_um = load_json(folder / "run.json")["settings"]["sampling"]["huygens_image_delta_um"]
    with exit_pupil_at_infinity(), equal_amplitude_rays():
        return float(bench.psf(field, pixel_um=pixel_um).strehl_on_grid)


def strehl_numbers(
    bench: Bench, folder: Path, name: str, predicted: dict[str, Any]
) -> dict[str, float]:
    """The Strehl ratio at the scan position that differs most: Zemax's, RayCrafter's, and
    RayCrafter's summed as Zemax's."""
    strehls = zemax_numbers(folder, name, predicted)[1]
    worst = max(
        predicted["configurations"],
        key=lambda each: apart(strehls[each["configuration"]], each["strehl"]),
    )
    return {
        "configuration": worst["configuration"],
        "zemax": strehls[worst["configuration"]],
        "raycrafter": worst["strehl"],
        "raycrafter_summed_as_zemax": strehl_summed_as_zemax(bench, folder, field_of(bench, worst)),
    }


def defocused_strehl_numbers(
    bench: Bench, folder: Path, name: str, predicted: dict[str, Any]
) -> dict[str, float]:
    """The same three, scanners at rest, of the plane that differs most: the image plane, or the
    one ``defocus_mm`` farther from the objective."""
    through_focus = zemax_numbers(folder, name, predicted)[2]
    expected = predicted["strehl_by_defocus_mm"]
    worst = max(expected, key=lambda each: apart(through_focus[each], expected[each]))
    image_z_mm = bench.image_z_mm
    bench.set_image_z(image_z_mm + float(worst))
    field = field_of(bench, at_rest_configuration(predicted["configurations"]))
    as_zemax = strehl_summed_as_zemax(bench, folder, field)
    bench.set_image_z(image_z_mm)
    return {
        "defocus_mm": float(worst),
        "zemax": through_focus[worst],
        "raycrafter": expected[worst],
        "raycrafter_summed_as_zemax": as_zemax,
    }


def wavefront_numbers(bench: Bench, folder: Path, predicted: dict[str, Any]) -> dict[str, float]:
    """The RMS wavefront (waves), scanners at rest: Zemax's, RayCrafter's, and RayCrafter's with
    its exit pupil at infinity; and where the two exit pupils are (mm in front of the image)."""
    field = field_of(bench, at_rest_configuration(predicted["configurations"]))
    row = zemax.read_table(folder / "as_exported" / "fields.csv")[0]
    ours = float(bench.psf(field).rms_wavefront_waves)
    with exit_pupil_at_infinity():
        from_infinity = float(bench.psf(field).rms_wavefront_waves)
    return {
        "zemax": float(row["rms_wavefront_centroid_waves"]),
        "raycrafter": ours,
        "raycrafter_exit_pupil_at_infinity": from_infinity,
        "raycrafter_exit_pupil_mm": float(wavefront._exit_pupil_to_image_mm(bench.state())),
        "zemax_exit_pupil_mm": float(row["exit_pupil_position_mm"]),
    }


def main() -> None:
    """Write and print the tests for each design."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("designs", nargs="*", metavar="design", help="all six if none is given")
    for name in parser.parse_args().designs or REMOTE_FOCUSING:
        folder = FROM_RAYCRAFTER / name / OUTPUT
        predicted = load_json(FROM_RAYCRAFTER / name / PREDICTIONS)
        bench = Bench(empty=True)
        bench.load_project(FROM_RAYCRAFTER / name / f"{name}.raycrafter")
        record = {
            "ray_slope_worst_difference": slope_differences(folder, name, predicted),
            "rms_wavefront_waves": wavefront_numbers(bench, folder, predicted),
            "strehl": strehl_numbers(bench, folder, name, predicted),
            "strehl_through_focus": defocused_strehl_numbers(bench, folder, name, predicted),
        }
        path = FROM_RAYCRAFTER / name / CHECKED
        path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
        print(name, json.dumps(record))


if __name__ == "__main__":
    main()
