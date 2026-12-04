"""Evaluation issue 20: Zemax writer saves UTF-8, which Zemax garbles for non-ASCII text (easy PR)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_zemax_writer_utf16.py
"""

import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import save_zemax_file
from optiland.optic import Optic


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


with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "singlet.zmx"
    save_zemax_file(singlet(name="\u00d825.4 lens"), str(path))
    data = path.read_bytes()
    print(data[:2], "\u00d8".encode("utf-8") in data)  # no byte order mark, UTF-8 name
