"""A check on a bench with vendors' black boxes spliced in, for ``make_zemax_reference.py``.

The exported file of such a bench has a placeholder for each box, and ``zemax_archive.py`` puts
the vendor's own surfaces in its place before Zemax loads it (``black_box_splice.py``). Nothing
is then set through Zemax, but a mistake (a box Zemax could not find in its ``BlackBoxes``
folder, a box the wrong way round, a gap that puts a plane behind a mirror's cut-off) would
leave a system that traces nothing, and the missing rays would look like a failure of RayCrafter.
So, as every step that changes a system does (``zemax_variants.require_okay``), the loaded file
is read for Zemax's own verdict before anything is analysed:

- Zemax holds one black-box surface for every box the settings name (``black_box_files``): a
  warning in ``run.json`` if not, which is the first row of the page;
- Zemax's status is empty or "Okay", and the chief ray and four rays at half the pupil, in the
  configuration the file is saved in (the scanners at rest), reach the image. If not, this step
  fails with Zemax's message and the analyses still run (a failed step is listed at the end of
  the run).

NOT YET RUN IN ZEMAX: written on 2026-12-24 without OpticStudio at hand, from what
``zemax_variants.py`` already does and what ``system.json`` of the Cousa benches records
(``"type": "Black Box Lens"``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from evaluation_tools.from_zemax import zemax_variants
from evaluation_tools.from_zemax.zemax_archive import BOX_FILES_KEY

if TYPE_CHECKING:
    from evaluation_tools.from_zemax.make_zemax_reference import Run

BLACK_BOX_SURFACE_TYPE = "Black Box Lens"  # what Zemax calls a black box's surface


def black_box_surfaces(system: dict[str, Any]) -> list[dict[str, Any]]:
    """The surfaces of ``system.json`` that are black boxes, in order."""
    return [row for row in system["surfaces"] if row["type"] == BLACK_BOX_SURFACE_TYPE]


def check_boxes_read(run: Run, system: dict[str, Any], name: str) -> None:
    """Warn if Zemax read other than one black-box surface for each box of the bench, then ask
    Zemax whether the loaded system is valid and traces its check rays (the step is recorded
    as failed, not raised, so that the analyses still run).

    Parameters
    ----------
    run : Run
        The run; its settings name the boxes (``black_box_files``).
    system : dict
        ``system.json`` of the loaded file (``open_design``).
    name : str
        The system's name, as ``as_exported``.
    """
    wanted = list(run.settings[BOX_FILES_KEY])
    found = black_box_surfaces(system)
    if len(found) != len(wanted):
        run.warn(
            f"{name}: Zemax has {len(found)} black-box surfaces "
            f"({[row['comment'] for row in found]}); the bench has {len(wanted)} boxes: {wanted}"
        )
    run.attempt(
        f"{name} black boxes: status and check rays",
        lambda: zemax_variants.require_okay(run, f"{name} with its black boxes"),
    )
