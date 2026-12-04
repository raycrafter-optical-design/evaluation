"""Evaluation issue 13: Material(name) takes about 4 ms on every call

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_material_call_time.py
"""

import time

from optiland.materials import Material

Material("N-BK7")
start = time.perf_counter()
for _ in range(50):
    Material("N-BK7")
print((time.perf_counter() - start) / 50 * 1000, "ms per call")
