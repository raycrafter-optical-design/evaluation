"""Evaluation issue 17: A floating stop is read at half and written at twice its size

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_zemax_floating_stop_size.py
"""

import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import load_zemax_file, save_zemax_file
from optiland.optic import Optic


def read_zmx(path):
    """The text of a .zmx: UTF-16 with a byte order mark from Optiland 0.7.0, UTF-8 before."""
    is_utf16 = path.read_bytes().startswith(b"\xff\xfe")
    return path.read_text(encoding="utf-16" if is_utf16 else "utf-8")


def singlet(**kwargs):
    optic = Optic(**kwargs)
    optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
    optic.surfaces.add(index=1, radius=102.4, thickness=3.58, material="N-BK7", is_stop=True)
    optic.surfaces.add(index=2, radius=-102.4, thickness=98.806)
    optic.surfaces.add(index=3)
    optic.set_aperture("EPD", 5.0)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    optic.wavelengths.add(0.6328, is_primary=True)
    return optic


optic = singlet()
optic.set_aperture("float_by_stop_size", 6.0)  # a stop 6 mm across (semi-diameter 3 mm)
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "stop.zmx"
    save_zemax_file(optic, str(path))
    print(
        "written:",
        [line.strip() for line in read_zmx(path).splitlines() if "DIAM" in line][:1],
        "(Zemax's DIAM is a semi-diameter: a 6 mm stop is DIAM 3)",
    )
    back = load_zemax_file(str(path))
    # What OpticStudio writes for a 6 mm stop: the same file with DIAM 3 (semi-diameter).
    text = read_zmx(path).replace("DIAM 6.0000000000000000E+00", "DIAM 3.0000000000000000E+00")
    path.write_text(text)
    zemax_like = load_zemax_file(str(path))
for name, system in (
    ("original", optic),
    ("saved, loaded", back),
    ("DIAM 3 loaded", zemax_like),
):
    print(f"{name:14s} entrance pupil diameter: {float(np.ravel(system.paraxial.EPD())[0]):.4f} mm")
print("expected: 6, 6, 6 (a stop with DIAM 3 is 6 mm across).")
