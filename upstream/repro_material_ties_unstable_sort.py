"""Evaluation issue 60:  a glass name in several catalogues gets a different glass on different machines
(unstable sort; easy PR)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_material_ties_unstable_sort.py
"""

import pandas as pd
from optiland.materials import Material

original = pd.DataFrame.sort_values


def reversed_ties(frame, by, *args, **kwargs):
    # Equal scores in the other order, as an unstable sort may give them.
    kwargs["kind"] = "stable"
    return original(frame.iloc[::-1], by, *args, **kwargs)


print(Material("F2").filename)  # glass/cdgm/F2.yml on macOS arm64
pd.DataFrame.sort_values = reversed_ties
print(Material("F2").filename)  # another F2
