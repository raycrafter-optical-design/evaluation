"""Compare a surrogate in Optiland with what Zemax gave through the box in the probe (#33).

Run on any computer::

    uv run python -m evaluation_tools.blackbox.compare_probe <surrogate.json> <probe.json>

The probe holds, at the file's own fields and primary wavelength, a few rays traced by field and
pupil coordinates, the RMS spot (``RSCE``) and RMS wavefront (``RWCE``) operands, both by
Gaussian quadrature with 6 rings about the centroid, and some first-order operands. The surrogate
took none of these rays to fit.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
from optiland.distribution import BaseDistribution
from optiland.wavefront import Wavefront

from evaluation_tools.blackbox import surrogate_file
from evaluation_tools.blackbox.optiland_import import build_optic

QUADRATURE_RINGS = 6
QUADRATURE_ARMS = 6


class Quadrature(BaseDistribution):
    """Gaussian quadrature over the pupil (Forbes): rings and equally spaced arms."""

    def __init__(self) -> None:
        nodes, weights = np.polynomial.legendre.leggauss(QUADRATURE_RINGS)
        radius = np.sqrt((nodes + 1) / 2)  # Gauss points in radius squared
        angle = (np.arange(QUADRATURE_ARMS) + 0.5) * 2 * np.pi / QUADRATURE_ARMS
        self.x = np.outer(radius, np.cos(angle)).ravel()
        self.y = np.outer(radius, np.sin(angle)).ravel()
        self.weights = np.repeat(weights / 2 / QUADRATURE_ARMS, QUADRATURE_ARMS)

    def generate_points(self, num_points: int | None = None) -> None:
        """The points are fixed."""


def rms_spot_mm(optic: Any, hy: float, um: float, pupil: Quadrature) -> float:
    """RMS spot radius about the centroid on the image."""
    rays = optic.trace_generic(0.0, hy, pupil.x, pupil.y, um)
    x, y = np.asarray(rays.x), np.asarray(rays.y)
    x, y = x - pupil.weights @ x, y - pupil.weights @ y
    return float(np.sqrt(pupil.weights @ (x**2 + y**2)))


def rms_wavefront_waves(optic: Any, hy: float, um: float, pupil: Quadrature) -> float:
    """RMS of Optiland's wavefront with piston and tilt over the pupil taken out."""
    wavefront = Wavefront(optic, fields=[(0.0, hy)], wavelengths=[um], distribution=pupil)
    opd = np.asarray(wavefront.get_data((0.0, hy), um).opd, dtype=float)
    terms = np.column_stack([np.ones_like(opd), pupil.x, pupil.y])
    root = np.sqrt(pupil.weights)
    plane = np.linalg.lstsq(terms * root[:, None], opd * root, rcond=None)[0]
    return float(np.sqrt(pupil.weights @ (opd - terms @ plane) ** 2))


def compare(surrogate_path: Path, probe_path: Path) -> dict[str, Any]:
    """Every number of the probe that the surrogate in Optiland can also give."""
    surrogate = surrogate_file.read(surrogate_path)
    found = json.loads(probe_path.read_text(encoding="utf-8"))["found"]
    settings = found["settings"]
    um = settings["wavelengths_um"][settings["primary_wavelength"] - 1]
    angles = [field["y"] for field in settings["fields"]]
    optic = build_optic(surrogate, settings["aperture_value"], angles, um)

    box, agreement = found["box surface"], found["ray agreement"]
    zemax = agreement["by_field_and_pupil"][str(box + 1)]
    hx, hy, px, py = np.array(agreement["rays"]).T
    optic.trace_generic(hx, hy, px, py, um)
    output = 2  # the output plane in the Optiland system
    mine = {
        "x": optic.surfaces.x[output],
        "y": optic.surfaces.y[output],
        "l": optic.surfaces.L[output],
        "m": optic.surfaces.M[output],
    }
    rays = {
        f"largest_{key}_difference": float(
            max(abs(mine[key][i] - ray[key]) for i, ray in enumerate(zemax))
        )
        for key in mine
    }

    pupil = Quadrature()
    fields = []
    for row in found["wavefront"]:
        fields.append(
            {
                "hy": row["hy"],
                "rms_spot_mm": {
                    "zemax": row["RSCE"],
                    "surrogate": rms_spot_mm(optic, row["hy"], um, pupil),
                },
                "rms_wavefront_waves": {
                    "zemax": row["RWCE"],
                    "surrogate": rms_wavefront_waves(optic, row["hy"], um, pupil),
                },
            }
        )
    image_z = surrogate.image_z_mm
    first_order = {
        "effective_focal_length_mm": {
            "zemax": found["operand EFFL"],
            "surrogate": float(np.ravel(optic.paraxial.f2())[0]),
        },
        "exit_pupil_from_image_mm": {
            "zemax": found["operand EXPP"],
            "surrogate": float(np.ravel(optic.paraxial.XPL())[0]),
        },
    }
    return {
        "um": um,
        "image_z_mm": image_z,
        "rays": rays,
        "fields": fields,
        "first_order": first_order,
    }


def main() -> None:
    """Print the comparison, and write it if asked."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("surrogate", type=Path)
    parser.add_argument("probe", type=Path)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    result = compare(arguments.surrogate, arguments.probe)
    print(f"{arguments.surrogate.stem} at {result['um']} um")
    print("  rays at the output plane:", {k: f"{v:.1e}" for k, v in result["rays"].items()})
    for name, values in result["first_order"].items():
        print(f"  {name}: Zemax {values['zemax']:.6f}  surrogate {values['surrogate']:.6f}")
    for field in result["fields"]:
        spot, wave = field["rms_spot_mm"], field["rms_wavefront_waves"]
        print(
            f"  hy {field['hy']:.3f}  RMS spot um {1000 * spot['zemax']:.6f} / "
            f"{1000 * spot['surrogate']:.6f}   RMS wavefront waves {wave['zemax']:.6f} / "
            f"{wave['surrogate']:.6f}  (Zemax / surrogate)"
        )
    if arguments.output:
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        arguments.output.write_text(json.dumps(result, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
