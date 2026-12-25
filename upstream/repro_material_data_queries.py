"""Evaluation issue 14: a missing k is printed to stdout, and nothing public says whether a
glass's index follows a formula.

Asking a material without extinction data for k, as every trace does, prints a warning to
standard output instead of raising a Python warning. The wavelengths of a material's data are
public (``spectral_range``); whether n is a formula or a table between samples is not.

Standalone; needs only Optiland:

    uv run python upstream/repro_material_data_queries.py
"""

import contextlib
import io
import warnings
from importlib.metadata import version

from optiland.materials import Material

with warnings.catch_warnings():
    warnings.simplefilter("ignore")  # CaF2 is in several catalogues
    glass = Material("CaF2")

printed = io.StringIO()
with contextlib.redirect_stdout(printed), warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    glass.k(0.555)

print("optiland", version("optiland"))
print("printed to stdout: ", repr(printed.getvalue()))
print("Python warnings:   ", [f"{w.category.__name__}: {w.message}" for w in caught])
print("spectral_range('n'):", glass.spectral_range("n"))
print("spectral_range('k'):", glass.spectral_range("k"))
print("dispersion_formula:", getattr(glass, "dispersion_formula", "no such attribute"))
