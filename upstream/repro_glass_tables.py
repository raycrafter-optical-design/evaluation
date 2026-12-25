"""Glasses and materials of Optiland's database that cannot be used (issue 58 in
``optiland_issues_found.md``). Needs only Optiland and NumPy::

    uv run python upstream/repro_glass_tables.py

Some tables of the database list a wavelength twice, or a row out of its place.
``interpolate_linear`` refuses a table whose wavelengths do not increase, so asking the material
for n or k raises ``ValueError``, and so does tracing a ray through a lens of it. A sound glass
should, and does, trace.

First a singlet in three such glasses and in N-BK7 (the control). Then every file of the database
with such a table, read with PyYAML, which Optiland installs.
"""

from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path

import numpy as np
import yaml
from optiland.materials import Material
from optiland.optic import Optic

WAVELENGTH_UM = 0.5876


def singlet(material: Material) -> Optic:
    """A biconvex singlet of the material."""
    optic = Optic()
    optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
    optic.surfaces.add(index=1, radius=50, thickness=5, material=material, is_stop=True)
    optic.surfaces.add(index=2, radius=-50, thickness=47)
    optic.surfaces.add(index=3)
    optic.set_aperture("EPD", 5.0)
    optic.fields.set_type("angle")
    optic.fields.add(y=0)
    optic.wavelengths.add(WAVELENGTH_UM, is_primary=True)
    return optic


def attempt(label: str, call) -> None:
    """Print what the call returns, or the error it raises."""
    try:
        print(f"  {label}: {float(np.ravel(call())[0]):.6g}")
    except ValueError as error:
        print(f"  {label}: ValueError: {error}")


def list_faulty_tables() -> None:
    """Print each database table whose wavelengths do not strictly increase."""
    database = Path(find_spec("optiland").origin).parent / "database"
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    faulty_files = set()
    for path in sorted(database.rglob("*.yml")):
        content = yaml.load(path.read_text(encoding="utf-8"), Loader=loader)
        for block in content.get("DATA", []) if isinstance(content, dict) else []:
            if block["type"] not in ("tabulated n", "tabulated k", "tabulated nk"):
                continue
            rows = [
                tuple(float(word) for word in line.split())
                for line in block["data"].splitlines()
                if line.strip()
            ]
            faults = []
            for previous, row in zip(rows, rows[1:]):
                if row[0] > previous[0]:
                    continue
                if row[0] < previous[0]:
                    kind = "out of order"
                elif row == previous:
                    kind = "twice, same values"
                else:
                    kind = "twice, different values"
                faults.append(f"{row[0]:g} {kind}")
            if faults:
                faulty_files.add(path)
                name = path.relative_to(database).as_posix()
                print(f"{name} [{block['type']}] " + "; ".join(faults))
    print(len(faulty_files), "files")


print("optiland", version("optiland"))
for glass in ("L-BAL35P", "NICF-A", "CTK8", "N-BK7"):
    material = Material(glass)
    print(glass + (" (control)" if glass == "N-BK7" else ""))
    attempt("n", lambda: material.n(WAVELENGTH_UM))
    attempt("k", lambda: material.k(WAVELENGTH_UM))
    attempt(
        "height of the top ray at the image, mm",
        lambda: singlet(material).trace(0, 0, WAVELENGTH_UM, 3, "hexapolar").y.max(),
    )

print("\nTables whose wavelengths (um) do not strictly increase:")
list_faulty_tables()
