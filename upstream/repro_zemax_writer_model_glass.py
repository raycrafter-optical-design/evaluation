"""The Zemax writer saves a model glass with the wrong numbers (issue 31 in
``optiland_issues_found.md``, evaluation #47). Needs only Optiland::

    uv run python upstream/repro_zemax_writer_model_glass.py

A ``GLAS`` line holds a model glass's index at the d line (nd), its Abbe number (Vd) and its
partial dispersion offset (dPgF). Optiland writes the index at the primary wavelength as nd,
a recomputed Vd and no dPgF, under the name ``MODEL`` where OpticStudio writes ``___BLANK``.
Each case is saved, read back and compared at the primary wavelength.
"""

import tempfile
import warnings
from importlib.metadata import version
from pathlib import Path

import numpy as np
import optiland.backend as be
from optiland.fileio import load_zemax_file, save_zemax_file
from optiland.materials import AbbeMaterial, IdealMaterial, ModelMaterial
from optiland.optic import Optic

warnings.filterwarnings("ignore")


def singlet(material, primary_um: float) -> Optic:
    """A biconvex singlet of ``material``, stop on its front face."""
    optic = Optic()
    optic.surfaces.add(index=0, thickness=np.inf)
    optic.surfaces.add(index=1, radius=50.0, thickness=5.0, material=material, is_stop=True)
    optic.surfaces.add(index=2, radius=-50.0, thickness=45.0)
    optic.surfaces.add(index=3)
    optic.set_aperture("EPD", 5.0)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    optic.wavelengths.add(primary_um, is_primary=True)
    return optic


def index_and_focal_length(optic: Optic, primary_um: float) -> tuple[float, float]:
    """The glass's index and the lens's focal length (mm) at the primary wavelength."""
    index = optic.surfaces[1].material_post.n(primary_um)
    focal_length_mm = optic.paraxial.f2()
    return tuple(float(np.ravel(be.to_numpy(value))[0]) for value in (index, focal_length_mm))


def round_trip(label: str, material, primary_um: float, folder: Path) -> None:
    """Save the singlet as .zmx, read it back and print what changed."""
    original = singlet(material, primary_um)
    path = folder / "model.zmx"
    save_zemax_file(original, str(path))
    # UTF-16 with a byte order mark from Optiland 0.7.0.
    words = next(line.split() for line in path.read_text("utf-16").splitlines() if "GLAS" in line)
    nd, vd, dpgf = (float(word) for word in words[4:7])
    index, focal_length = index_and_focal_length(original, primary_um)
    index_back, focal_length_back = index_and_focal_length(
        load_zemax_file(str(path)), primary_um
    )
    print(f"{label}, primary {primary_um} um")
    print(f"  written: {' '.join(words[:4])} nd={nd:.6g} Vd={vd:.6g} dPgF={dpgf:.6g}")
    print(f"  index        {index:.6f} -> read back {index_back:.6f}")
    print(f"  focal length {focal_length:.4f} -> read back {focal_length_back:.4f} mm")


print("optiland", version("optiland"))
with tempfile.TemporaryDirectory() as folder:
    for label, material, primary_um in (
        ("AbbeMaterial(1.56, 64.17, 'buchdahl')", AbbeMaterial(1.56, 64.17, "buchdahl"), 1.064),
        ("AbbeMaterial(1.56, 64.17, 'polynomial')", AbbeMaterial(1.56, 64.17, "polynomial"), 0.55),
        ("ModelMaterial(1.56, 64.17, dPgF=-0.0009)", ModelMaterial(1.56, 64.17, -0.0009), 0.55),
        ("IdealMaterial(1.6)", IdealMaterial(1.6), 0.486),
    ):
        round_trip(label, material, primary_um, Path(folder))
