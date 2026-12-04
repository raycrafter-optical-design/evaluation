"""Evaluation issue 60: a glass name in several catalogues gets a different glass on different
machines (unstable sort; easy PR).

Standalone reproduction; needs only Optiland. Run it against the pinned Optiland (0.6.3)::

    uv run python upstream/repro_material_ties_unstable_sort.py

``Material("F2")`` matches F2 in several catalogues with the same score, and the candidates are
ordered by ``sort_values("similarity_score")``: pandas' default sort, quicksort, which is not
stable, so which tie comes first depends on the sort's implementation on that machine. The
script prints the file loaded as Optiland comes, then with the sort forced to quicksort and to
a stable sort (the database's order). On macOS arm64 the first two are CDGM's F2 (n_d 1.6129)
and the stable sort gives Schott's (n_d 1.6200); on Linux x86-64 RayCrafter's CI got Schott's
as it comes. With ``kind="stable"`` in Optiland the first line is the stable one everywhere.
"""

import warnings

import pandas as pd
from optiland.materials import Material

warnings.simplefilter("ignore")  # the "matches exactly in multiple catalogs" warning

original_sort = pd.DataFrame.sort_values


def forced_sort(kind: str):
    """A ``DataFrame.sort_values`` that always uses the given algorithm."""

    def sort(frame, by, *args, **kwargs):
        kwargs["kind"] = kind
        return original_sort(frame, by, *args, **kwargs)

    return sort


def f2_file() -> str:
    """The database file ``Material("F2")`` loads, from ``glass/`` on."""
    try:  # main caches the scoring (optiland#1256); 0.6.3 has no cache
        from optiland.materials.registry import MaterialRegistry

        MaterialRegistry.instance().clear_cache()
    except (ImportError, AttributeError):
        pass
    filename = Material("F2").filename
    return "glass/" + filename.replace("\\", "/").split("/glass/")[-1]


print("as it comes:     ", f2_file())
for kind in ("quicksort", "stable"):
    pd.DataFrame.sort_values = forced_sort(kind)
    print(f"{kind + ':':17s}", f2_file())
pd.DataFrame.sort_values = original_sort
