"""Optiland entry 51: the Zemax reader misreads a legacy ``WAVL`` line

Standalone reproduction, needs only Optiland:

    uv run python upstream/repro_zemax_legacy_wavl.py

Old ``.zmx`` files list every wavelength on one ``WAVL`` line, with the weights on ``WWGT``.
Optiland 0.6.3 reads the line as if it were ``WAVM <slot> <wavelength> <weight>``. One wavelength
raises ``IndexError``; with three, the second is taken as the only wavelength and the third as its
weight. Fixed in 0.7.0. The lens is made up.
"""

import tempfile
from importlib.metadata import version
from pathlib import Path

from optiland.fileio import load_zemax_file

ZMX = """VERS 30106 179
MODE SEQ
UNIT MM
ENPD 10
GCAT SCHOTT
FTYP 2 0
XFLD 0
YFLD 0
{wavelengths}
PWAV 1
SURF 0
  CURV 0.0
  DISZ INFINITY
SURF 1
  STOP
  CURV 0.02
  DISZ 4
  GLAS N-BK7
SURF 2
  CURV 0.0
  DISZ 90
SURF 3
  CURV 0.0
  DISZ 0
"""

CASES = {
    "one wavelength": "WAVL 0.55\nWWGT 1",
    "three wavelengths": "WAVL 0.4861 0.5876 0.6563\nWWGT 1 2 3",
}

print("optiland", version("optiland"))
for case, wavelength_lines in CASES.items():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "legacy.zmx"
        path.write_text(ZMX.format(wavelengths=wavelength_lines), encoding="utf-8")
        try:
            wavelengths = load_zemax_file(str(path)).wavelengths.wavelengths
            result = [(float(item.value), float(item.weight)) for item in wavelengths]
        except Exception as error:  # noqa: BLE001
            result = f"{type(error).__name__}: {error}"
    print(f"{case}: (um, weight) = {result}")
