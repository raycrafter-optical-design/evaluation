"""The four light-guide throughput designs, built with RayCrafter's ``Bench`` so they can be rebuilt.

A light guide (a fibre end) on the source plane, one or more lenses, and a round detector 4 mm
across. RayCrafter's "Light delivered" gives the share of the guide's light that lands on the
detector (raycrafter #330). Zemax has no such number, so ``light_guide_throughput.py`` traces a
set of rays from the guide's definition through the exported file and counts.

Run from the repository root to write each design's ``.raycrafter``, its ray set and its Zemax
settings (then ``export_zmx`` writes the ``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.light_guide_designs
"""

from __future__ import annotations

import json
import warnings
from dataclasses import dataclass

from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_raycrafter.light_guide_rays import (
    RAY_COUNT,
    RAYS_FILE,
    write_rays,
)

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
DETECTOR_DIAMETER_MM = 4.0
WAVELENGTH_NM = 555.0  # the guide's default, and the one wavelength of the designs
FIRST_LENS_FRONT_Z_MM = 100.0
GAP_BETWEEN_CONDENSERS_MM = 5.0
TRACK_LENGTH_MM = 250.0  # the three-lens design: fibre face to detector


@dataclass(frozen=True)
class LensPlacement:
    """One lens of a design: its part, its front vertex's z, and whether it is turned round.

    ``front_z_mm`` None means "``GAP_BETWEEN_CONDENSERS_MM`` behind the lens before it".
    """

    part: str
    flipped: bool
    front_z_mm: float | None = None


@dataclass(frozen=True)
class LightGuideDesign:
    """A fibre end, its lenses and where the image goes."""

    name: str
    core_diameter_mm: float
    numerical_aperture: float
    lenses: tuple[LensPlacement, ...]
    detector_distance_mm: float | None = None  # from the guide's face; None: autofocus ("spot")


DESIGNS = (
    LightGuideDesign(
        name="light_guide_5mm_NA059_two_condensers",
        core_diameter_mm=5.0,
        numerical_aperture=0.59,
        lenses=(
            LensPlacement("ACL5040U", True, FIRST_LENS_FRONT_Z_MM),
            LensPlacement("ACL5040U", False),
        ),
    ),
    LightGuideDesign(
        name="light_guide_3mm_NA059_two_condensers",
        core_diameter_mm=3.0,
        numerical_aperture=0.59,
        lenses=(
            LensPlacement("ACL5040U", True, FIRST_LENS_FRONT_Z_MM),
            LensPlacement("ACL5040U", False),
        ),
    ),
    LightGuideDesign(
        name="light_guide_5mm_NA059_curved_side_first",
        core_diameter_mm=5.0,
        numerical_aperture=0.59,
        lenses=(
            LensPlacement("ACL5040U", False, FIRST_LENS_FRONT_Z_MM),
            LensPlacement("ACL5040U", False),
        ),
    ),
    LightGuideDesign(
        name="light_guide_5mm_NA059_three_lenses_250mm",
        core_diameter_mm=5.0,
        numerical_aperture=0.59,
        lenses=(
            LensPlacement("ACL7560U", True, FIRST_LENS_FRONT_Z_MM),
            LensPlacement("ACL7560U", False, 240.0),
            LensPlacement("ACL5040U", False, 285.0),
        ),
        detector_distance_mm=TRACK_LENGTH_MM,
    ),
)


def design_named(name: str) -> LightGuideDesign:
    """The design called ``name``."""
    for design in DESIGNS:
        if design.name == name:
            return design
    raise KeyError(f"no light-guide design {name!r}")


def build(design: LightGuideDesign) -> Bench:
    """The bench of a design: the guide, its lenses, a uniform profile and a round detector.

    The guide sits at the first lens's front focus (``put_source_on_focus``); the image plane is
    found by autofocus on the spot, or put ``detector_distance_mm`` behind the guide.
    """
    bench = Bench(empty=True)
    next_front_z_mm = FIRST_LENS_FRONT_Z_MM
    for lens in design.lenses:
        front_z_mm = next_front_z_mm if lens.front_z_mm is None else lens.front_z_mm
        info = bench.add_lens(lens.part, front_z_mm=front_z_mm)
        if lens.flipped:
            bench.flip_lens(info.index)
        element = bench.element(info.index)
        next_front_z_mm = element.front_z_mm + element.thickness_mm + GAP_BETWEEN_CONDENSERS_MM
    bench.set_light_guide(
        diameter_mm=design.core_diameter_mm, numerical_aperture=design.numerical_aperture
    )
    bench.set_beam_profile("uniform")  # even radiance within the NA
    bench.put_source_on_focus()
    bench.set_detector(shape="round", diameter_mm=DETECTOR_DIAMETER_MM)
    if design.detector_distance_mm is None:
        bench.autofocus("spot")
    else:
        bench.set_image_z(bench.source_z_mm + design.detector_distance_mm)
    return bench


def zemax_settings(design: LightGuideDesign, rays_sha256: str) -> dict:
    """The design's ``zemax_analyses.json``: what ``make_zemax_reference.py`` does for it.

    The system is the exported file as it is (``as_exported``), but a light guide has no field
    analyses to run, so the one step is the direct trace of the ray set (``light_guide_rays``).
    The rest of ``sampling`` is what the script's settings reader requires of every design.
    """
    return {
        "zmx": f"{design.name}.zmx",
        "as_exported": {
            "field_type": "ObjectHeight",
            "fields_y": [0.0, design.core_diameter_mm / 2.0],
            "afocal_image_space": False,
            "wavelengths_um": [WAVELENGTH_NM / 1000.0],
            "aperture_type": "ObjectSpaceNA",
            "aperture_value": design.numerical_aperture,
        },
        "sampling": {
            "ray_rings": 10,
            "fft_pupil": "S_256x256",
            "wavefront_map": "S_64x64",
            "huygens_pupil": "S_128x128",
            "huygens_image": "S_128x128",
            "huygens_image_delta_um": 0.0,
            "mtf_max_per_mm": 0.0,
            "focus_range_mm": 5.0,
        },
        "light_guide_rays": {
            "file": RAYS_FILE,
            "sha256": rays_sha256,
            "rays": RAY_COUNT,
            "detector_diameter_mm": DETECTOR_DIAMETER_MM,
        },
    }


def write_designs() -> None:
    """Write each design's ``.raycrafter``, ray set and ``zemax_analyses.json``, and say the
    throughput RayCrafter gives."""
    warnings.filterwarnings("ignore")
    for design in DESIGNS:
        folder = FROM_RAYCRAFTER / design.name
        folder.mkdir(parents=True, exist_ok=True)
        bench = build(design)
        bench.save_project(folder / f"{design.name}.raycrafter")
        sha256 = write_rays(folder / RAYS_FILE, design.core_diameter_mm, design.numerical_aperture)
        text = json.dumps(zemax_settings(design, sha256), indent=1) + "\n"
        (folder / "zemax_analyses.json").write_text(text, encoding="utf-8")
        result = bench.light_delivered()
        print(
            f"{design.name}: collected {result.collected_of_all:.4f}, delivered of collected "
            f"{result.geometric:.4f}, throughput {result.collected_of_all * result.geometric:.4f}"
        )


if __name__ == "__main__":
    write_designs()
