"""Evaluation issue 14: No public way to ask what data a glass has, and missing k prints to stdout (to file)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_material_data_queries.py
"""

from optiland.materials import Material

Material("CaF2").k(0.555)  # prints to stdout
print(Material("N-BK7").min_wavelength, Material("N-BK7").max_wavelength)
