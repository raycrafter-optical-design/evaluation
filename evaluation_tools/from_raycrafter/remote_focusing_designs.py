"""Remote focusing at three positions of its mirror (raycrafter #603), so it can be rebuilt.

A 6 mm beam at 920 nm goes straight through a polarising
cube and a quarter-wave plate, a 354240-B asphere focuses it on a small mirror, and it comes back
through all of them, out of the cube's side, through a 1:1 relay of two AC254-100-B and a second
354240-B that stands still. When the mirror moves, the focus of the second lens moves twice as far,
and one lens undoes the spherical aberration the other has away from its focus.

One design for each position of the mirror, named by the gap between the first lens's window and the
mirror:

- ``remote_focusing``: the mirror at the lens's focus (0.697 mm);
- ``remote_focusing_mirror_0p60mm``, ``remote_focusing_mirror_0p80mm``: the mirror nearer and
  farther.

The bench was RayCrafter's example "Remote focusing" until RayCrafter 99a1ac17 removed it; it is built
here since, element by element as it was. The beam is evenly bright, as when Zemax was run.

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
from raycrafter.core import (
    assemblies,
    beam_splitter_cube,
    focusing,
    fold_mirrors,
    key_planes,
    media,
    placement,
    polarisation,
    polarisation_plates,
    return_pass,
)
from raycrafter.core.model import OpticalModel
from raycrafter.core.state import AnyElement, BeamField, BeamProfile, OpticalState
from raycrafter.lenscatalog import vendors

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
ASPHERE = "354240-B"  # f 8 mm, NA 0.5: the lens at the mirror and the one over the sample
RELAY_LENS = "AC254-100-B"
CUBE_Z_MM = 30.0
CUBE_MM = 12.7  # also the diameter of the wave plate and the mirror
COATING = "Thorlabs B"
GAP_MM = 5.0  # between the cube, the wave plate and the first lens
WINDOW_BEFORE_MIRROR = 3  # its place among the elements
# By design: the gap between the first lens's window and the mirror (mm); None leaves it at the focus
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
WAVELENGTH_NM = 920.0
HUYGENS_PIXEL_UM = 0.05  # the first dark ring is 1.5 um from the peak


def mirror_at_focus() -> OpticalState:
    """The bench with the mirror at the first lens's focus, and the image at the smallest spot.

    Linear light goes straight through the cube, comes back through the plate at right angles to how it
    went in, and leaves by the side. The relay images the front focal plane of the first lens on that
    of the second: there each ray keeps its height as the mirror moves.
    """
    state = OpticalState(
        fields=[BeamField(diameter_mm=BEAM_DIAMETER_MM, wavelength_nm=WAVELENGTH_NM)],
        beam_profile=BeamProfile.GAUSSIAN,  # until the mirror is set: ``remote_focusing``
        source_z=CUBE_Z_MM,
    )
    polarisation.set_source(state, "linear", 90.0)  # straight through a cube that turns to +y
    cube = beam_splitter_cube.make_cube(
        CUBE_MM,
        coating=COATING,
        kind="polarising",
        p_transmitted=1.0,
        s_turned=1.0,
        z=CUBE_Z_MM,
    )
    plate = polarisation_plates.make_plate(
        "quarter_wave_plate",
        45.0,
        WAVELENGTH_NM,
        diameter_mm=CUBE_MM,
        coating=COATING,
        z=cube.back_z + GAP_MM,
    )
    placement.insert_elements(state, [cube, plate])
    catalogue = vendors.load_catalog()
    first_lens, name = placement.make_catalogue_elements(catalogue.find(ASPHERE))
    placement.place_run(state, first_lens, plate.back_z + GAP_MM, name)
    front_focus, back_focus = key_planes.own_focal_planes(
        state, state.elements.index(first_lens[0])
    )
    mirror = fold_mirrors.make_mirror(back_focus.z_mm, incidence_deg=0.0, diameter_mm=CUBE_MM)
    placement.insert_elements(state, [mirror])
    return_pass.send_light_back(state, state.elements.index(mirror), 0)

    # The first lens's front focal plane as the light coming back sees it from behind the glass of
    # the plate and the cube, which brings it nearer.
    pupil_z = 2.0 * mirror.z - front_focus.z_mm
    for glass in (plate, cube):
        index = media.medium_index(glass.surfaces[0].material_after, WAVELENGTH_NM)
        pupil_z += (glass.back_z - glass.z) * (1.0 - 1.0 / index)
    # The first lens of the relay focuses parallel light, as catalogued; the second is turned round.
    for turned_round in (False, True):
        lens = placement.make_lens(catalogue.find(RELAY_LENS, "Thorlabs"), CUBE_Z_MM)
        if turned_round:
            assemblies.flip_lens(OpticalState(elements=[lens]), 0)
        pupil_z = _place_front_focus_at(state, [lens], None, pupil_z)
    second_lens, name = placement.make_catalogue_elements(catalogue.find(ASPHERE))
    state.image_z = _place_front_focus_at(state, second_lens, name, pupil_z)
    focusing.autofocus(state)
    return state


def _place_front_focus_at(
    state: OpticalState, new_elements: list[AnyElement], assembly_name: str | None, focus_z: float
) -> float:
    """Put a lens (with its window, if it has one) behind everything else, its front focal point at
    ``focus_z``. Returns the z of its back focal point."""
    placement.place_run(state, new_elements, None, assembly_name)
    index = state.elements.index(new_elements[0])
    front_focus, back_focus = key_planes.own_focal_planes(state, index)
    shift_mm = focus_z - front_focus.z_mm
    for element in new_elements:
        element.z += shift_mm
    return back_focus.z_mm + shift_mm


def remote_focusing(mirror_gap_mm: float | None) -> Bench:
    """The bench, evenly lit, with the mirror this far behind the first lens's window (None: at the
    lens's focus), the image at the smallest spot."""
    model = OpticalModel()
    model.state = mirror_at_focus()
    with tempfile.TemporaryDirectory() as folder:
        path = str(Path(folder) / "bench.raycrafter")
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
