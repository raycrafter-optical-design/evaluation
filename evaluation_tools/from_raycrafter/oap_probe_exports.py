"""Write the probe exports of ``parabolic_scan_engine`` (raycrafter #367)::

    uv run python -m evaluation_tools.from_raycrafter.oap_probe_exports

Each is the design's export with the collimating parabola's off-axis angle moved from 90 degrees
by a tiny amount, so that a ray no longer runs exactly parallel to the mirror's vertex plane and
the two points where it meets the paraboloid differ in z. RayCrafter has no such setting, so its
ZMX writer is given an altered mirror here. Delete this module once the export is settled.
"""

from __future__ import annotations

import warnings
from dataclasses import replace

from raycrafter.api import Bench
from raycrafter.core import zmx_fold_export

from evaluation_tools.designs import DESIGNS_FOLDER, FROM_RAYCRAFTER, REPO_ROOT

DESIGN = REPO_ROOT / DESIGNS_FOLDER / FROM_RAYCRAFTER / "parabolic_scan_engine"
OFFSETS_DEG = {"minus1e-6": -1e-6, "plus1e-6": 1e-6, "minus1e-3": -1e-3, "plus1e-3": 1e-3}


def main() -> None:
    """Write ``probes/pse_<tag>.zmx`` for each offset."""
    original = zmx_fold_export.off_axis_blocks
    (DESIGN / "probes").mkdir(exist_ok=True)
    for tag, offset_deg in OFFSETS_DEG.items():

        def tilted(mirror, *args, offset_deg=offset_deg):
            if mirror.collimates:
                mirror = replace(mirror, off_axis_deg=mirror.off_axis_deg + offset_deg)
            return original(mirror, *args)

        zmx_fold_export.off_axis_blocks = tilted
        try:
            with warnings.catch_warnings():  # what a ZMX file cannot hold: known
                warnings.simplefilter("ignore")
                bench = Bench.from_project(DESIGN / "parabolic_scan_engine.raycrafter")
                bench.save_zmx(DESIGN / "probes" / f"pse_{tag}.zmx")
        finally:
            zmx_fold_export.off_axis_blocks = original


if __name__ == "__main__":
    main()
