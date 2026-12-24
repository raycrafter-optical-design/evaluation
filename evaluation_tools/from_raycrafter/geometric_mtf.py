"""RayCrafter's geometric MTF against Zemax's Geometric MTF, and against nothing else (raycrafter
#551; evaluation #225, WP8).

Since raycrafter #551, ``Bench.mtf`` gives the geometric MTF (from where the rays land, times the
diffraction limit of the pupil) where the aberrations are too large for a diffraction MTF, and
says so in the result's own fields: ``MtfResult.geometric`` (and ``instead_of_diffraction``). It
also gives it on request (``Bench.mtf(geometric=True)``). A geometric MTF is not the MTF Zemax's
FFT or Huygens MTF works out, so:

* where RayCrafter gives its geometric MTF in place of the diffraction one, the diffraction MTF
  comparison records ``geometric_instead`` (RayCrafter's own note), not a difference from
  Zemax's FFT or Huygens MTF (``instead_of_diffraction``);
* RayCrafter's geometric MTF is compared with Zemax's Geometric MTF where the run has one made
  with "Multiply by diffraction limit", as RayCrafter's is (``geometric_mtf_entry``), at Zemax's
  own frequencies (``at_zemax_frequencies``, evaluation #256);
* where RayCrafter gives its geometric MTF and the run has no such Zemax Geometric MTF, the entry
  says why it is not compared (``not_compared``), and the page shows a row with no verdict.

Nothing is worked out here: both programs' numbers are their own. Both comparison scripts
(``from_zemax/compare_raycrafter.py`` and ``from_raycrafter/compare_zemax.py``) call it.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from evaluation_tools.differences import worst_absolute
from evaluation_tools.from_zemax import zemax_reference as zemax

if TYPE_CHECKING:  # the pages read this module's names without RayCrafter
    from raycrafter import Bench

# The key a diffraction MTF comparison has where RayCrafter gave its geometric MTF instead.
GEOMETRIC_INSTEAD = "geometric_instead"
# The key of a geometric MTF entry that is not compared, with the reason.
NOT_COMPARED = "not_compared"
NOT_YET_RUN = "Zemax's Geometric MTF not yet run"
NOT_MULTIPLIED = (
    "Zemax's Geometric MTF was made without “Multiply by diffraction limit”, which RayCrafter's "
    "geometric MTF applies"
)
ZEMAX_FILE = "geometric_mtf_curves.csv"
# Zemax's Geometric MTF as it printed it, at its own frequencies: what is scored (#256).
ZEMAX_TEXT_FILE = "geometric_mtf.txt"
# Zemax's MTFs with diffraction, whose comparison a geometric MTF of RayCrafter's stands in for
ZEMAX_MTF_FILES = ("fft_mtf_curves.csv", "huygens_mtf_curves.csv", ZEMAX_FILE)
INSTEAD_TEXT = "RayCrafter's geometric MTF, too aberrated for a diffraction MTF"


def is_geometric(result: Any) -> bool:
    """Whether an MTF RayCrafter gave is its geometric MTF (``MtfResult.geometric``)."""
    return bool(getattr(result, "geometric", False))


def instead_of_diffraction(result: Any) -> dict[str, str]:
    """What a diffraction MTF comparison records where RayCrafter gave its geometric MTF: its own
    note, and no difference from Zemax's FFT or Huygens MTF."""
    notes = [note for note in getattr(result, "notes", []) or [] if "geometric" in note.lower()]
    return {GEOMETRIC_INSTEAD: notes[0] if notes else INSTEAD_TEXT}


def as_far_as_given(result: Any) -> Any:
    """A geometric MTF up to where RayCrafter gives it: its curve stops short (NaN, with a note)
    where its rays are too few for so fine a pattern (raycrafter #551). Those frequencies are
    RayCrafter saying it gives no number, not a difference; a copy without them is returned."""
    frequency = np.asarray(result.frequency, dtype=float)
    if not frequency.size:
        return result
    given = np.isfinite(np.asarray(result.tangential, dtype=float)) & np.isfinite(
        np.asarray(result.sagittal, dtype=float)
    )
    if given.all():
        return result
    trimmed = copy.copy(result)
    for name in ("frequency", "tangential", "sagittal", "limit_tangential", "limit_sagittal"):
        values = getattr(result, name, None)
        if values is not None and len(values) == frequency.size:
            setattr(trimmed, name, np.asarray(values)[given])
    return trimmed


def multiplied_by_diffraction_limit(settings: dict) -> bool:
    """Whether a run's Zemax Geometric MTF was made with "Multiply by diffraction limit"
    (``sampling.geometric_mtf.multiply_by_diffraction_limit`` in the settings the run used)."""
    plan = settings.get("sampling", {}).get("geometric_mtf")
    return isinstance(plan, dict) and bool(plan.get("multiply_by_diffraction_limit"))


def at_zemax_frequencies(result: Any, zemax_table: dict) -> dict[str, Any]:
    """Worst difference of RayCrafter's geometric MTF from Zemax's at Zemax's own frequencies.

    The pass rule in each ``zemax_analyses.md`` asks for agreement "at every one of its
    frequencies": the frequencies of Zemax's text output (``geometric_mtf.txt``), not its plot
    series, which is drawn between them (evaluation #256). RayCrafter's curve is read at each of
    them by straight lines between its own points. Those points are not always closer together
    than Zemax's: on the axes RayCrafter's step is about 8 c/mm and Zemax's 0.5 c/mm, so the
    line between two of RayCrafter's points can miss a feature Zemax resolves. The modulus is
    read straight across a sign change, so a null is not drawn down to zero, which can move
    RayCrafter towards Zemax (+0.023 at the off-axis parabola's null). Only Zemax's frequencies
    up to RayCrafter's last are compared: past it RayCrafter gives no number
    (``as_far_as_given``), which is not a difference.

    Parameters
    ----------
    result : MtfResult
        RayCrafter's geometric MTF, as far as it gives it.
    zemax_table : dict
        Zemax's table (``zemax_reference.mtf_text``). Zemax prints a signed number; its size is
        the MTF, as RayCrafter's is.

    Returns
    -------
    dict
        ``tangential`` and ``sagittal`` (worst absolute difference), ``frequencies_compared``
        (Zemax's frequencies compared, not counting 0), or ``none`` with RayCrafter's reason
        where it gives no curve.
    """
    frequency = np.asarray(result.frequency, dtype=float)
    if not frequency.size:
        return {"none": result.unavailable_reason or "empty, with no reason given"}
    differences: dict[str, Any] = {}
    for name in ("tangential", "sagittal"):
        zemax_frequency, zemax_values = zemax_table[name.capitalize()]
        inside = zemax_frequency <= frequency[-1]
        ours = np.interp(zemax_frequency[inside], frequency, getattr(result, name))
        differences[name] = worst_absolute(ours, np.abs(zemax_values[inside]))
        differences["frequencies_compared"] = int(np.count_nonzero(zemax_frequency[inside] > 0))
    return differences


def geometric_mtf_entry(
    bench: Bench,
    index: int,
    details: Path,
    settings: dict,
    gave_geometric: bool,
) -> dict[str, Any]:
    """RayCrafter's geometric MTF of one field against Zemax's Geometric MTF.

    Parameters
    ----------
    bench : Bench
        RayCrafter with the design loaded.
    index : int
        The field, in RayCrafter's order.
    details : pathlib.Path
        The folder of that field's Zemax analyses.
    settings : dict
        The settings the Zemax run used (``run.json``'s ``settings``).
    gave_geometric : bool
        Whether RayCrafter gave its geometric MTF at this field when asked for its MTF.

    Returns
    -------
    dict
        The comparison at Zemax's own frequencies (``at_zemax_frequencies``) where Zemax has a
        Geometric MTF made with "Multiply by diffraction limit"; else, where RayCrafter gave its
        geometric MTF, ``not_compared`` and the reason; else empty (no row), as also where Zemax
        made no MTF at the field.
    """
    path = details / ZEMAX_TEXT_FILE
    if path.exists() and multiplied_by_diffraction_limit(settings):
        ours = as_far_as_given(bench.mtf(index, geometric=True))
        return at_zemax_frequencies(ours, zemax.mtf_text(path))
    # Only where Zemax was asked for an MTF at the field: where it made none (an authored file's
    # field no MTF is compared at), there is no MTF row to say anything in.
    zemax_has_mtf = any((details / name).exists() for name in ZEMAX_MTF_FILES)
    if not gave_geometric or not zemax_has_mtf:
        return {}
    return {NOT_COMPARED: NOT_MULTIPLIED if path.exists() else NOT_YET_RUN}
