"""Give Optiland the fields that Zemax is given where a design's settings set them.

Where a design's ``zemax_analyses.json`` has ``own_fields.set_fields``, the Zemax run gives the
file the fields of ``own_fields.fields_y`` (``make_zemax_reference.set_own_fields``; with
``add_missing_fields`` it adds those the file lacks). Optiland loads the file as authored, so it
must be given the same fields, or it traces other ones: Thorlabs' OAP files have one field, at 0
deg, so a normalised field of 1 would still be 0 deg (evaluation #196).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SETTINGS_FILE = "zemax_analyses.json"


def fields_set_for_zemax(settings: dict[str, Any]) -> list[float] | None:
    """The field angles (degrees) that the design's settings give Zemax; None if the file's own
    fields are used.

    Raises
    ------
    ValueError
        If the fields set are not angles (only angles are handled here).
    """
    own = settings.get("own_fields", {})
    if not own.get("set_fields"):
        return None
    if own["field_type"] != "Angle":
        raise ValueError(f"set_fields with field type {own['field_type']}: only Angle is handled")
    return [float(y) for y in own["fields_y"]]


def give_fields_set_for_zemax(op: Any, settings: dict[str, Any]) -> bool:
    """Replace the fields of Optiland's system ``op`` by those the settings give Zemax, if any.

    Parameters
    ----------
    op : optiland.optic.Optic
        The system, loaded from the file as authored.
    settings : dict
        The design's ``zemax_analyses.json`` (or the settings recorded in a run's ``run.json``).

    Returns
    -------
    bool
        Whether the fields were replaced.

    Raises
    ------
    ValueError
        If the file's fields are not angles, or have vignetting factors (they belong to the
        file's own fields, as in ``set_own_fields``).
    """
    wanted = fields_set_for_zemax(settings)
    if wanted is None:
        return False
    if "Angle" not in type(op.fields.field_definition).__name__:
        raise ValueError("set_fields: the file's fields are not angles")
    for number, field in enumerate(op.fields.fields, start=1):
        if field.vx or field.vy:
            raise ValueError(f"set_fields: field {number} has vignetting factors")
    for number in reversed(range(len(op.fields.fields))):
        op.fields.remove(number)
    for angle_deg in wanted:
        op.fields.add(y=angle_deg)
    return True


def settings_of(design_dir: Path) -> dict[str, Any]:
    """The design's ``zemax_analyses.json``; empty if it has none."""
    path = design_dir / SETTINGS_FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
