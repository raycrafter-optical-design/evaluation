"""A made-up Zemax run for the evaluation plane tests: RayCrafter's own numbers at the plane,
written as the files ``make_zemax_reference.py`` writes, so that every difference is zero.

If a comparison here gave a difference, it was not at the plane (it would have been at the image).
"""

import csv
import json
import shutil
from pathlib import Path

import numpy as np
from latest_zemax_output import latest_zemax_output
from raycrafter import Bench

from evaluation_tools.from_raycrafter.compare_zemax import drawn_rays
from evaluation_tools.from_zemax.zemax_settings import (
    EVALUATION_PLANE,
    EVALUATION_PLANE_WHOLE,
    hexapolar_pupil,
)

REPO = Path(__file__).resolve().parents[2]
DESIGN = REPO / "designs/from_raycrafter/4f_scan_system"
RINGS = 10


def write_rows(path: Path, rows: list[dict]) -> None:
    """A CSV of rows with the same keys."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def raycrafter_rays(bench: Bench) -> list[list[dict]]:
    """For each field, RayCrafter's rays as the rows of a Zemax ``rays_at_image.csv``."""
    pupil_x, pupil_y = hexapolar_pupil(RINGS)
    fields = []
    for spot in bench.spots(rings=RINGS):
        rays = drawn_rays(spot)
        down = 1 / np.sqrt(1 + rays[:, 2] ** 2 + rays[:, 3] ** 2)
        fields.append(
            [
                {
                    "px": pupil_x[i],
                    "py": pupil_y[i],
                    "X": rays[i, 0],
                    "Y": rays[i, 1],
                    "Z": 0.0,
                    "L": rays[i, 2] * down[i],
                    "M": rays[i, 3] * down[i],
                    "N": down[i],
                    "opd": 0.0,
                    "ErrorCode": 0,
                    "vignetteCode": 0,
                }
                for i in range(len(rays))
            ]
        )
    return fields


def make_run(tmp_path: Path, plane_mm: float, system: str = EVALUATION_PLANE) -> Path:
    """A copy of the 4f scan system with a made-up Zemax run of one evaluation plane system, whose
    rays and numbers are RayCrafter's at ``plane_mm``; return the copy."""
    design = tmp_path / "4f_scan_system"
    design.mkdir()
    for name in ("4f_scan_system.raycrafter", "zmx_export.json"):
        shutil.copy(DESIGN / name, design / name)
    settings = json.loads((DESIGN / "zemax_analyses.json").read_text())
    settings["sampling"]["ray_rings"] = RINGS
    (design / "zemax_analyses.json").write_text(json.dumps(settings))
    output = design / "Zemax_reference_output"
    (output / system).mkdir(parents=True)
    run = {"versions": {"opticstudio": "fake"}, "date": "2026-12-05", "warnings": []}
    run |= {"failed_steps": [], "settings": settings}
    (output / "run.json").write_text(json.dumps(run))
    description = json.loads((latest_zemax_output(DESIGN) / "as_exported/system.json").read_text())
    description["afocal_image_space"] = False
    (output / system / "system.json").write_text(json.dumps(description))

    bench = Bench(empty=True)
    bench.load_project(design / "4f_scan_system.raycrafter")
    bench.evaluation_plane = plane_mm
    per_field = raycrafter_rays(bench)
    numbers, rays = [], []
    for number, (angle, traced) in enumerate(zip([0.0, 2.5, 5.0], per_field), start=1):
        spot = bench.spots(rings=RINGS)[number - 1]
        numbers.append(
            {
                "field": number,
                "field_x_deg": 0.0,
                "field_y_deg": angle,
                "chief_y_mm": traced[0]["Y"],
                "rms_spot_centroid_mm": spot.rms_radius,
                "rms_wavefront_centroid_waves": bench.psf(number - 1).rms_wavefront_waves,
                "exit_pupil_position_mm": -1.0,
            }
        )
        label = {"field": number, "field_x_deg": 0.0, "field_y_deg": angle}
        rays += [{**label, **ray} for ray in traced]
    write_rows(output / system / "fields.csv", numbers)
    write_rows(output / system / "rays_at_image.csv", rays)
    return design


__all__ = ["make_run", "EVALUATION_PLANE", "EVALUATION_PLANE_WHOLE"]
