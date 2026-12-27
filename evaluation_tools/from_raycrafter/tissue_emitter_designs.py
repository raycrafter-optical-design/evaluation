"""Two benches that image the unscattered light of a tissue phantom's emitter, so they can be rebuilt.

RayCrafter's tissue phantom stands for scattering tissue; the light that crosses it without being
scattered is two object points inside it, on the axis and at the emitter's edge. Save ZMX writes
them as Zemax can trace them: the object at the emitter's depth, in a model glass of the tissue's
index (1.36), with cones about the axis (a telecentric object space).

- ``tissue_emitter_bare``: the emitter 0.3 mm deep, the tissue's top in air: the file has a
  surface there, at which Zemax refracts the light.
- ``tissue_emitter_under_coverslip``: the same under a 0.17 mm N-BK7 coverslip, which touches the
  tissue: the light goes from the tissue into the glass.

Behind it, in both, the emitter at the front focus of a Thorlabs AC254-050-A, an iris of 10 mm at
its back focus (the marked back aperture, which sets the cones' NA, 0.1), and an AC254-100-A that
images the emitter at 2x. 520 nm. The image is at RayCrafter's best focus.

Run from the repository root to write the ``.raycrafter`` files (then ``export_zmx`` writes the
``.zmx``)::

    uv run python -m evaluation_tools.from_raycrafter.tissue_emitter_designs
"""

from __future__ import annotations

from raycrafter import Bench

from evaluation_tools.designs import REPO_ROOT

FROM_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
BARE, UNDER_COVERSLIP = "tissue_emitter_bare", "tissue_emitter_under_coverslip"
TISSUE_INDEX = 1.36
PHANTOM = "ZINTER_2011_LS100"  # its light is 520 nm; the scattering plays no part here
DEPTH_UM, THICKNESS_UM = 300.0, 5.0  # the depth of the emitter's middle
EMITTER_RADIUS_UM = 500.0
TISSUE_TOP_Z_MM = 20.0  # moved, with the coverslip, to put the emitter on focus
COVERSLIP_MM = 0.17
TOUCHING_MM = 0.005  # a coverslip's front this near the source plane is on the tissue
LENS_Z_MM = 66.0
LENS_THICKNESS_MM = 11.5
BACK_FOCUS_MM = 50.01  # behind the AC254-050-A, turned round, at 520 nm
IRIS_MM = 10.0
IRIS_TO_TUBE_LENS_MM = 50.0


def emitter_bench(coverslip: bool) -> Bench:
    """One of the two benches (module docstring)."""
    bench = Bench(empty=True)
    bench.set_finite_object()
    bench.lock_source_gap(False)
    bench.set_source_z(TISSUE_TOP_Z_MM)
    if coverslip:
        front_z_mm = TISSUE_TOP_Z_MM + TOUCHING_MM
        bench.add_window(front_z_mm, diameter_mm=25.0, thickness_mm=COVERSLIP_MM, material="N-BK7")
    lens = bench.add_lens("AC254-050-A", front_z_mm=LENS_Z_MM, vendor="Thorlabs")
    bench.flip_lens(lens.index)  # its flatter face to the emitter
    iris_z_mm = LENS_Z_MM + LENS_THICKNESS_MM + BACK_FOCUS_MM
    iris = bench.add_aperture(front_z_mm=iris_z_mm, diameter_mm=IRIS_MM)
    bench.add_lens("AC254-100-A", front_z_mm=iris_z_mm + IRIS_TO_TUBE_LENS_MM, vendor="Thorlabs")
    bench.set_back_aperture(iris.index)
    bench.set_tissue_phantom(PHANTOM, refractive_index=TISSUE_INDEX)
    bench.set_emitter(
        "disc",
        radius_um=EMITTER_RADIUS_UM,
        thickness_um=THICKNESS_UM,
        depth_um=DEPTH_UM - THICKNESS_UM / 2,
    )
    bench.put_source_on_focus()
    bench.autofocus()
    return bench


def main() -> None:
    """Write the designs' projects."""
    for name, coverslip in ((BARE, False), (UNDER_COVERSLIP, True)):
        folder = FROM_RAYCRAFTER / name
        folder.mkdir(exist_ok=True)
        emitter_bench(coverslip).save_project(folder / f"{name}.raycrafter")
        print(f"{name}: written")


if __name__ == "__main__":
    main()
