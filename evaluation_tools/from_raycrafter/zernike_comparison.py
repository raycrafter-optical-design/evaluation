"""RayCrafter's Zernike terms (``Bench.zernike``) against Zemax's Zernike Standard Coefficients,
field by field (raycrafter #504).

Every Zemax run already writes each field's ``zernike_standard.txt`` (Z1 to Z37, Noll's order,
RMS-normalised, OPD referenced to the chief ray). RayCrafter gives Z1 to Z21 in the same
convention and with Zemax's sign (raycrafter #505), so the terms are compared as they are.

**What is scored.** Terms 2 to 21. Piston (Z1) is listed but not scored: it is a constant that
does not change the image, and against a plane wave (a collimated output) the two programs put
its zero in different places (up to 12 waves apart on ``keplerian_telescope_no_eye``, where every
other term agrees).

**Fields RayCrafter refuses.** RayCrafter gives Zernike terms only for a pupil that is a whole
disc (no ray lost to vignetting, an aperture or an obstruction), and none with a cylindrical lens
or a wavefront that jumps from ray to ray; a refused field is listed with its reason, and gets no
verdict (``pages/zernike_section.py``).

Nothing is reimplemented here: RayCrafter's numbers are ``Bench.zernike``'s.
"""

from __future__ import annotations

import re
from typing import Any

import numpy as np

from evaluation_tools.from_zemax.zemax_reference import zernike_coefficients

TERMS = 21  # RayCrafter's Z1 to Z21
SCORED_FROM = 2  # Noll index of the first scored term: piston is not scored
_CHIEF_RMS = re.compile(r"From integration of the rays:\s*RMS \(to chief\)\s*:\s*([\d.eE+-]+)")


def compare_zernike(comparison: Any) -> list[dict[str, Any]]:
    """Each field's Zernike terms beside Zemax's, for a design made in RayCrafter.

    Parameters
    ----------
    comparison : compare_zemax.Comparison
        The design's comparison: its bench, its fields and Zemax's folder of each.

    Returns
    -------
    list of dict
        One for each field that has a ``zernike_standard.txt``, in the fields' order:
        ``field`` (its value and unit, as Zemax's folder names it), ``source``, ``zemax_waves``
        (Z1 to Z21) and ``zemax_rms_waves`` (Zemax's RMS to the chief ray, from the rays); then
        either ``declined`` (RayCrafter's reason) or ``raycrafter_waves``,
        ``raycrafter_rms_waves`` (about the mean), ``worst_difference_waves`` (over terms 2 to
        21) and ``worst_term`` (its Noll index). Empty if Zemax wrote none.
    """
    results = []
    for index, value in enumerate(comparison.field_values):
        path = comparison.details(index) / "zernike_standard.txt"
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        found = _CHIEF_RMS.search(text)
        entry: dict[str, Any] = {
            "field": f"{value:g} {comparison.unit}",
            "source": f"{path.parent.parent.name}/{path.parent.name}/{path.name}",
            "zemax_waves": zernike_coefficients(path)[:TERMS].tolist(),
            "zemax_rms_waves": float(found.group(1)) if found else None,
        }
        ours = comparison.bench.zernike(index)
        if ours.unavailable_reason:
            entry["declined"] = ours.unavailable_reason
        else:
            mine = np.asarray(ours.coefficients_waves, dtype=float)
            theirs = np.asarray(entry["zemax_waves"], dtype=float)
            differences = np.abs(mine - theirs)[SCORED_FROM - 1 :]
            entry["raycrafter_waves"] = mine.tolist()
            entry["raycrafter_rms_waves"] = float(ours.rms_waves)
            entry["worst_difference_waves"] = float(differences.max())
            entry["worst_term"] = int(np.argmax(differences)) + SCORED_FROM
        results.append(entry)
    return results
