"""Whether a vendor's black-box file for a lens turned round is the inverse of the lens's surrogate.

A bench with a lens turned round (``two_LSM54_850_back_to_back``) has the inverse of the surrogate in
RayCrafter and the vendor's "Reverse" file in Zemax. Zemax's probe of that file
(``probe_blackbox.py``: ``blackbox_files/probe_output/``, not in git) traced rays from the object
through it. Here the same rays go through the inverse, and are compared where they leave: position,
slope and optical path. That also says where the vendor's planes are, as a plane taken to be in the wrong
place moves the points.

Run from the repository root::

    uv run python -m evaluation_tools.blackbox.turned_round_check
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from raycrafter.core.black_box_inverse import solve_input_ray
from raycrafter.lenscatalog import whitebox

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_raycrafter.black_box_export import PLANE_BEFORE_LENS_MM

PART = "Thorlabs LSM54-850"
PROBE = REPO_ROOT / (
    "blackbox_files/probe_output/LSM54-850-Zemax-ZAR---Reverse-Black-Box/probe.json"
)
WAVELENGTH_UM = 0.85  # the vendor's file's own


def largest_differences(probe: Path, plane_beyond_lens_mm: float) -> dict[str, float]:
    """Zemax's rays through the turned-round file against the surrogate's inverse.

    Parameters
    ----------
    probe : pathlib.Path
        ``probe.json`` of the vendor's file: the object, the box and the plane it ends at.
    plane_beyond_lens_mm : float
        How far that plane is taken to be beyond the lens.

    Returns
    -------
    dict
        ``rays``, and the largest difference in ``position_mm``, ``slope`` and ``path_waves`` (from
        that of the first ray).
    """
    found = json.loads(probe.read_text(encoding="utf-8"))["found"]
    surrogate = whitebox.surrogate(PART)
    to_box_mm = found["surfaces"][0]["thickness"]
    launched = np.array(found["ray agreement"]["launched"])
    plane = str(found["box surface"] + 1)
    left = found["ray agreement"]["by_field_and_pupil"][plane]
    points = np.array([[ray["x"], ray["y"]] for ray in left])
    cosines = np.array([[ray["l"], ray["m"], ray["n"]] for ray in left])

    at_box = launched[:, :2] + launched[:, 3:5] / launched[:, 5:] * to_box_mm
    backwards = np.column_stack([at_box, -launched[:, 3:5]])
    inverse, path_mm, _ = solve_input_ray(surrogate.at(WAVELENGTH_UM).transfer, backwards)

    # Zemax's rays carried on to the plane where the surrogate was fitted
    onwards_mm = surrogate.lens_front_z_mm - plane_beyond_lens_mm
    points = points + cosines[:, :2] / cosines[:, 2:] * onwards_mm
    zemax_path_mm = np.array(
        [row[f"opth_{plane}"] - row["opth_0"] for row in found["optical path"]]
    )
    paths_mm = to_box_mm / launched[:, 5] + path_mm - zemax_path_mm - onwards_mm / cosines[:, 2]
    return {
        "rays": len(points),
        "position_mm": float(np.abs(points - inverse[:, :2]).max()),
        "slope": float(np.abs(cosines[:, :2] + inverse[:, 2:]).max()),
        "path_waves": float(np.abs(paths_mm - paths_mm[0]).max() * 1000.0 / WAVELENGTH_UM),
    }


def main() -> None:
    """Print the differences, with the vendor's plane where it is and with it on the lens."""
    for beyond_mm in (PLANE_BEFORE_LENS_MM[PART], 0.0):
        print(f"last plane {beyond_mm} mm beyond the lens: {largest_differences(PROBE, beyond_mm)}")


if __name__ == "__main__":
    main()
