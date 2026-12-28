"""Remote focusing at three positions of its mirror (raycrafter #603), so it can be rebuilt.

RayCrafter's example "Remote focusing": a 6 mm beam at 920 nm goes straight through a polarising
cube and a quarter-wave plate, a 354240-B asphere focuses it on a small mirror, and it comes back
through all of them, out of the cube's side, through a 1:1 relay of two AC254-100-B and a second
354240-B that stands still. When the mirror moves, the focus of the second lens moves twice as far,
and one lens undoes the spherical aberration the other has away from its focus.

One design for each position of the mirror, named by the gap between the first lens's window and the
mirror:

- ``remote_focusing``: the mirror as in the example, at the lens's focus (0.697 mm);
- ``remote_focusing_mirror_0p60mm``, ``remote_focusing_mirror_0p80mm``: the mirror nearer and
  farther.

The beam is evenly bright, as the example's was when Zemax was run; the example's is Gaussian since
raycrafter commit 0b3a81ad, so ``remote_focusing`` sets it.

They cannot be configurations of one file: RayCrafter writes a Zemax configuration only for each
scan position, and an exported file is never edited by hand. The image is at the smallest spot in
each, where RayCrafter's autofocus puts it.

Run from the repository root to write each ``.raycrafter`` and its ``zemax_analyses.json`` (then
``export_zmx`` writes the ``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.remote_focusing_designs
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from raycrafter import Bench
from raycrafter.core.model import OpticalModel

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
EXAMPLE = "Remote focusing"
WINDOW_BEFORE_MIRROR = 3  # its place among the elements
# By design: the gap between the first lens's window and the mirror (mm); None leaves the example's
MIRROR_GAPS_MM = {
    "remote_focusing": None,
    "remote_focusing_mirror_0p60mm": 0.6,
    "remote_focusing_mirror_0p80mm": 0.8,
}
# From the smallest spot to the least RMS wavefront (mm), where Zemax's Huygens PSF is asked for
# too: RayCrafter's own two best focuses, rounded to 10 nm.
TO_WAVEFRONT_FOCUS_MM = {
    "remote_focusing": -0.00046,
    "remote_focusing_mirror_0p60mm": 0.00091,
    "remote_focusing_mirror_0p80mm": 0.00119,
}
BEAM_DIAMETER_MM = 6.0
WAVELENGTH_UM = 0.92
HUYGENS_PIXEL_UM = 0.05  # the first dark ring is 1.5 um from the peak


def remote_focusing(mirror_gap_mm: float | None) -> Bench:
    """The example, evenly lit, with the mirror this far behind the first lens's window (None: as in
    the example), the image at the smallest spot."""
    model = OpticalModel()
    model.new_design_from_example(EXAMPLE)
    with tempfile.TemporaryDirectory() as folder:
        path = str(Path(folder) / "example.raycrafter")
        model.save_project(path)
        bench = Bench.from_project(path)
    bench.set_beam_profile("uniform")
    if mirror_gap_mm is not None:
        bench.set_gap(WINDOW_BEFORE_MIRROR, mirror_gap_mm)
    bench.autofocus()
    return bench


def zemax_settings(name: str) -> dict[str, Any]:
    """What Zemax is asked for (``zemax_analyses.json``; ``zemax_analyses.md`` says why)."""
    return {
        "zmx": f"{name}.zmx",
        "as_exported": {
            "field_type": "Angle",
            "fields_y": [0.0],
            "afocal_image_space": False,
            "wavelengths_um": [WAVELENGTH_UM],
            "aperture_type": "EntrancePupilDiameter",
            "aperture_value": BEAM_DIAMETER_MM,
            "also_quick_focus": True,
        },
        "sampling": {
            "ray_rings": 40,
            "fft_pupil": "S_256x256",
            "wavefront_map": "S_128x128",
            "huygens_pupil": "S_256x256",
            "huygens_image": "S_128x128",
            "huygens_image_delta_um": HUYGENS_PIXEL_UM,
            "mtf_max_per_mm": 800.0,
            "focus_range_mm": 0.02,
            "fft_psf": True,
            "skip": [
                "field_curvature_distortion_f_tan",
                "field_curvature_distortion_f_theta",
                "grid_distortion",
                "rms_spot_vs_field",
                "rms_wavefront_vs_field",
                "strehl_vs_field",
            ],
        },
        "footprint": [
            {
                "surface": 13,
                "label": "354240-B on the way back, its curved face",
                "raycrafter": {"element": 6, "surface": 1},
            },
            {
                "surface": 27,
                "label": "354240-B over the sample, its curved face",
                "raycrafter": {"element": 11, "surface": 0},
            },
        ],
        "huygens_defocus": {
            "field": 1,
            "defocus_mm": [0, TO_WAVEFRONT_FOCUS_MM[name]],
            "variants": {"auto": {}, "planar": {"huygens_integral": "ForcePlanar"}},
            "huygens_pupil": "S_256x256",
            "huygens_image": "S_128x128",
            "huygens_image_delta_um": HUYGENS_PIXEL_UM,
            "reason": "The Strehl ratio at the smallest spot and at the least RMS wavefront, summed "
            "over the exit pupil's sphere and over a plane (raycrafter #603).",
        },
    }


def main() -> None:
    """Write each design's project and Zemax settings."""
    for name, mirror_gap_mm in MIRROR_GAPS_MM.items():
        folder = FROM_RAYCRAFTER / name
        folder.mkdir(exist_ok=True)
        bench = remote_focusing(mirror_gap_mm)
        bench.save_project(str(folder / f"{name}.raycrafter"))
        settings = json.dumps(zemax_settings(name), indent=1)
        (folder / "zemax_analyses.json").write_text(settings + "\n", encoding="utf-8")
        print(f"{name}: image {bench.image_z_mm - bench.elements[-1].back_z_mm:.5f} mm behind")


if __name__ == "__main__":
    main()
