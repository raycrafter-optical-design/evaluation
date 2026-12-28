"""Designs that are RayCrafter's instruments as a user gets them, so they can be rebuilt.

- ``twinkle``: the excitation path of the open-source two-photon microscope Twinkle (raycrafter
  #606), every input at its default. Schottdorf, M., Rich, P. D., Diamanti, E. M., Lin, A.,
  Tafazoli, S., Nieh, E. H. & Thiberge, S. Y., "TWINKLE: An open-source two-photon microscope for
  teaching and research", PLoS ONE 20(2), e0318924 (2025), doi 10.1371/journal.pone.0318924
  (CC BY 4.0). 5 x 5 scan points, each a Zemax configuration.
- ``remote_focusing_rupprecht_2x``, ``remote_focusing_same_objective`` and
  ``remote_focusing_matched_pair``: three of the systems of the instrument "Remote focusing"
  (raycrafter #605), the mirror at rest, 3 x 3 scan points. The first has the focal lengths of
  Rupprecht, P., Prendergast, A., Wyart, C. & Friedrich, R. W., Biomed. Opt. Express 7, 1656 (2016),
  doi 10.1364/BOE.7.001656.
- the same three names with ``_moved_<distance>``: the mirror that much nearer the lens in front of
  it. They are designs of their own, as those of ``remote_focusing_designs`` are: RayCrafter writes
  a Zemax configuration only for each scan position.

All are at 920 nm with a Gaussian beam, which RayCrafter writes as an entrance pupil 1.5 times its
1/e^2 width with Zemax's Gaussian apodization of factor 1.5^2.

Run from the repository root to write each ``.raycrafter`` and its ``zemax_analyses.json`` (then
``export_zmx`` writes the ``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.instrument_designs
"""

from __future__ import annotations

import json
from typing import Any, NamedTuple

from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
WAVELENGTH_UM = 0.92
BEAM_MM = 2.4  # 1/e^2, where the light enters: the instruments' own
PUPIL_OVER_BEAM = 1.5  # as RayCrafter exports a Gaussian beam on a scanner
# Where the index of each glass is asked for (um): the d line, the end of the range of the
# dispersion formula of E-FKH1 (0.4 to 0.7 um), and the laser, outside it.
INDEX_WAVELENGTHS_UM = [0.5875618, 0.7, WAVELENGTH_UM]


class InstrumentDesign(NamedTuple):
    """One design: RayCrafter's name for the instrument, the inputs that are not its defaults, how
    many scan positions it has, and how far from the image the PSF is asked for too (mm)."""

    kind: str
    inputs: dict[str, Any]
    configurations: int
    defocus_mm: float


def _remote(system: str, mirror_mm: float = 0.0) -> InstrumentDesign:
    return InstrumentDesign("remote_focusing", {"system": system, "mirror_mm": mirror_mm}, 9, 0.001)


DESIGNS = {
    "twinkle": InstrumentDesign("twinkle", {}, 25, 0.002),
    "remote_focusing_rupprecht_2x": _remote("rupprecht_2"),
    "remote_focusing_rupprecht_2x_moved_1p00mm": _remote("rupprecht_2", 1.0),
    "remote_focusing_same_objective": _remote("same_objective"),
    "remote_focusing_same_objective_moved_0p05mm": _remote("same_objective", 0.05),
    "remote_focusing_matched_pair": _remote("matched_pair"),
    "remote_focusing_matched_pair_moved_0p10mm": _remote("matched_pair", 0.1),
}


def instrument_bench(name: str) -> Bench:
    """The design's instrument on an empty bench, with the light and the image plane it brings."""
    design = DESIGNS[name]
    bench = Bench(empty=True)
    bench.add_instrument(design.kind, **design.inputs)
    return bench


def zemax_settings(name: str) -> dict[str, Any]:
    """What Zemax is asked for (``zemax_analyses.json``; ``zemax_analyses.md`` says why)."""
    design = DESIGNS[name]
    as_exported = {
        "field_type": "Angle",
        "fields_y": [0.0],
        "afocal_image_space": False,
        "wavelengths_um": [WAVELENGTH_UM],
        "aperture_type": "EntrancePupilDiameter",
        "aperture_value": PUPIL_OVER_BEAM * BEAM_MM,
        "apodization": {"type": "Gaussian", "factor": PUPIL_OVER_BEAM**2},
        "also_each_configuration": True,
        "configurations": design.configurations,
    }
    psf_grid = {
        "huygens_pupil": "S_256x256",
        "huygens_image": "S_256x256",
        "huygens_image_delta_um": 0.05,  # the spot is about 1 um wide
    }
    return {
        "zmx": f"{name}.zmx",
        "as_exported": as_exported,
        "index_wavelengths_um": INDEX_WAVELENGTHS_UM,
        "sampling": {
            "ray_rings": 10,
            "fft_pupil": "S_256x256",
            "wavefront_map": "S_64x64",
            **psf_grid,
            "huygens_integral": "ForcePlanar",
            "mtf_max_per_mm": 1200,
            "focus_range_mm": 0.03,
            "huygens_mtf": True,
            "huygens_mtf_pupil": "S_256x256",
            "huygens_mtf_image": "S_512x512",
            "huygens_mtf_image_delta_um": 0.25,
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
        "huygens_defocus": {
            "field": 1,
            "defocus_mm": [0, design.defocus_mm, -design.defocus_mm],
            "variants": {"auto": {}, "planar": {"huygens_integral": "ForcePlanar"}},
            **psf_grid,
            "reason": "The Strehl ratio at the image and either side of it says where Zemax has the "
            "focus, summed over the exit pupil's sphere and over a plane (raycrafter #605, #606).",
        },
    }


def main() -> None:
    """Write each design's project and Zemax settings."""
    for name in DESIGNS:
        folder = FROM_RAYCRAFTER / name
        folder.mkdir(exist_ok=True)
        bench = instrument_bench(name)
        bench.save_project(str(folder / f"{name}.raycrafter"))
        settings = json.dumps(zemax_settings(name), indent=1)
        (folder / "zemax_analyses.json").write_text(settings + "\n", encoding="utf-8")
        print(f"{name}: image {bench.image_z_mm - bench.elements[-1].back_z_mm:.5f} mm behind")


if __name__ == "__main__":
    main()
