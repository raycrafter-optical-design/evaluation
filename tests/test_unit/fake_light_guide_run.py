"""A made-up Zemax run of a light-guide design, for the tests of its comparison and page.

The files are those ``make_zemax_reference.py`` writes (``system.json``, ``run.json`` and
``light_guide_rays_traced.npz``), with the rays' fates and positions RayCrafter's own optic gives,
so that every difference is zero, unless the test changes them. A difference in a comparison made
on this run is then the test's doing, and the run says nothing of what Zemax does.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
from raycrafter import Bench
from raycrafter.core.optic_builder import build_optic

from evaluation_tools.from_raycrafter import light_guide_throughput as throughput
from evaluation_tools.from_raycrafter.light_guide_rays import file_sha256, load_rays
from evaluation_tools.from_zemax.zemax_light_guide import NO_ERROR, TIR_CODE, counts_of

REPO = Path(__file__).resolve().parents[2]
FROM_RAYCRAFTER = REPO / "designs" / "from_raycrafter"
DESIGN = "light_guide_5mm_NA059_two_condensers"
COPIED = (
    "design.json",
    "zemax_analyses.json",
    "zmx_export.json",
    "light_guide_rays.npz",
)


def system_from_zmx(text: str, bench: Bench) -> dict[str, Any]:
    """What Zemax's ``system.json`` holds of an exported file: its surfaces (radius, thickness,
    glass, conic, semi-diameter and stop) and its settings; indices are RayCrafter's."""
    blocks = [block for block in text.split("SURF ")[1:]]
    optic = build_optic(bench.state())
    indices = [
        float(np.ravel(surface.material_post.n(0.555))[0]) for surface in optic.surfaces.surfaces
    ]
    surfaces = []
    for number, block in enumerate(blocks):
        values = {
            line.split()[0]: line.split()[1:] for line in block.splitlines()[1:] if line.split()
        }
        curvature = float(values["CURV"][0]) if "CURV" in values else 0.0
        glass = values["GLAS"][0] if "GLAS" in values else ""
        semi = float(values["DIAM"][0]) if "DIAM" in values else None
        surfaces.append(
            {
                "surface": number,
                "type": "Even Asphere" if values["TYPE"][0] == "EVENASPH" else "Standard",
                "comment": "",
                "radius_mm": None if curvature == 0.0 else 1.0 / curvature,
                "thickness_mm": float(values["DISZ"][0]),
                "conic": float(values["CONI"][0]) if "CONI" in values else 0.0,
                "material": glass,
                "material_catalogue": "SCHOTT.AGF",
                "semi_diameter_mm": semi,
                "is_stop": "STOP" in values,
                "index": indices[number],
            }
        )
    return {
        "aperture_type": "ObjectSpaceNA",
        "field_type": "ObjectHeight",
        "afocal_image_space": False,
        "ray_aiming": "Off",
        "wavelengths_um": [{"wavelength": 0.555, "primary": True}],
        "surfaces": surfaces,
    }


def traced_like_raycrafter(
    bench: Bench, settings: dict[str, Any], folder: Path, image_surface: int
) -> dict:
    """Zemax's raw results for the design's ray set, as RayCrafter's optic gives them: a ray lost
    at a lens is vignetted at its first surface, one at the image surface has an error (TIR), a
    ray that reaches the image is clear at the place RayCrafter puts it."""
    rays = load_rays(folder / settings["file"])
    lenses = throughput.lens_places(bench.state())
    ours = throughput.raycrafter_places(bench, rays, lenses)
    count = ours["place"].size
    table = {
        "ok": np.ones(count, dtype=bool),
        "ray_number": (np.arange(count) % 10_000 + 1).astype(np.int32),
        "error_code": np.zeros(count, dtype=np.int32),
        "vignette_code": np.zeros(count, dtype=np.int32),
        "x": np.nan_to_num(ours["x"]),
        "y": np.nan_to_num(ours["y"]),
        "z": np.zeros(count),
        "L": np.zeros(count),
        "M": np.zeros(count),
        "N": np.ones(count),
        "normal_l": np.zeros(count),
        "normal_m": np.zeros(count),
        "normal_n": np.ones(count),
        "intensity": np.ones(count),
        "first_error_surface": np.full(count, NO_ERROR, dtype=np.int32),
    }
    for lens in lenses:
        table["vignette_code"][ours["place"] == lens.label] = lens.first_surface
    at_image = ours["place"] == throughput.IMAGE_SURFACE
    table["error_code"][at_image] = TIR_CODE
    table["first_error_surface"][at_image] = image_surface
    return table


def make_run(tmp_path: Path, name: str = DESIGN, change: Any = None) -> Path:
    """A copy of a light-guide design with a made-up Zemax run; ``change(table)`` may alter the
    raw results first. Returns the copy."""
    source = FROM_RAYCRAFTER / name
    design = tmp_path / name
    design.mkdir()
    for each in (*COPIED, f"{name}.raycrafter", f"{name}.zmx"):
        shutil.copy(source / each, design / each)
    settings = json.loads((design / "zemax_analyses.json").read_text(encoding="utf-8"))
    entry = settings["light_guide_rays"]
    bench = Bench(empty=True)
    bench.load_project(design / f"{name}.raycrafter")
    system = system_from_zmx((design / f"{name}.zmx").read_text(encoding="utf-8"), bench)
    table = traced_like_raycrafter(bench, entry, design, len(system["surfaces"]) - 1)
    if change is not None:
        change(table)
    output = design / "Zemax_reference_output"
    (output / "as_exported").mkdir(parents=True)
    np.savez_compressed(output / "as_exported" / "light_guide_rays_traced.npz", **table)
    (output / "as_exported" / "system.json").write_text(json.dumps(system), encoding="utf-8")
    counts = counts_of(table, entry["detector_diameter_mm"])
    run = {
        "versions": {"zospy": "fake", "opticstudio": "fake"},
        "date": "2026-12-14",
        "warnings": [],
        "failed_steps": [],
        "settings": settings,
        "light_guide_rays": {
            "file": entry["file"],
            "sha256": file_sha256(design / entry["file"]),
            "rays": entry["rays"],
            "image_surface": len(system["surfaces"]) - 1,
            "counts": counts,
        },
        "zmx_export": json.loads((design / "zmx_export.json").read_text(encoding="utf-8")),
    }
    (output / "run.json").write_text(json.dumps(run), encoding="utf-8")
    return design
