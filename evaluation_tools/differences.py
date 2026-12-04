"""The largest difference between a tool's numbers and Zemax's, with missing values made visible.

Every verdict in this repository is "the largest difference from Zemax, against a tolerance". The
functions here are the only places that work out such a largest difference, so that they all
treat a missing value the same way:

- Where **Zemax** has no number (NaN), there is nothing to compare against, and that point is
  left out.
- Where **the tool** has no number but Zemax has one, the result is NaN, and a NaN fails every
  tolerance. A tool that gives nothing at some fields must not score a match on the others.
- With nothing left to compare at all, the result is NaN as well.

A row that fails for that reason still shows the largest difference at the points where both
programs have a number (``rows.with_missing_points``), so that one missing point does not hide
the others.

A row may pass ``skip_missing=True`` only where the tool rightly gives no number, e.g. at a field
where no light gets through; its note on the page must then say that such fields are left out.

Python's own ``max`` is not used on these numbers: ``max([0.1, nan])`` is 0.1, so a NaN anywhere
but first would silently disappear.
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np

# Below this (in the quantity's own unit, mm for spots), both values count as zero and their
# ratio means nothing: a perfect spot in both tools is a match, not a division by zero.
NEGLIGIBLE = 1e-9


def largest(values: Iterable[float], skip_missing: bool = False) -> float:
    """The largest of ``values``; NaN if any is NaN or there are none.

    Parameters
    ----------
    values : iterable of float
        Differences already worked out, e.g. one per field.
    skip_missing : bool
        Leave NaNs out instead (see the module's docstring for when).
    """
    array = np.asarray(list(values), dtype=float)
    if skip_missing:
        array = array[~np.isnan(array)]
    if array.size == 0 or np.isnan(array).any():
        return float("nan")
    return float(np.max(array))


def largest_size(values: object) -> float:
    """The largest absolute value, e.g. the largest grid distortion; NaN if any is NaN."""
    return largest(np.abs(np.asarray(values, dtype=float)).ravel())


def _paired(
    ours: object, theirs: object, skip_missing: bool
) -> tuple[np.ndarray, np.ndarray, bool]:
    """Both as flat float arrays of one length, Zemax's NaNs left out (and the tool's too, if
    ``skip_missing``).

    The flag says whether the tool is still missing a value Zemax has.
    """
    ours_array = np.asarray(ours, dtype=float).ravel()
    theirs_array = np.asarray(theirs, dtype=float).ravel()
    if ours_array.shape != theirs_array.shape:
        raise ValueError(
            f"{ours_array.size} values to compare with Zemax's {theirs_array.size}; "
            "they must be paired one to one"
        )
    keep = np.isfinite(theirs_array)
    if skip_missing:
        keep &= np.isfinite(ours_array)
    ours_array, theirs_array = ours_array[keep], theirs_array[keep]
    tool_missing = bool((~np.isfinite(ours_array)).any())
    return ours_array, theirs_array, tool_missing


def paired_values(
    ours: object, theirs: object, skip_missing: bool = False
) -> tuple[np.ndarray, np.ndarray] | None:
    """The paired values that are compared, as two flat arrays; None where the result is NaN.

    The same points as ``worst_absolute`` and ``worst_relative_percent`` use: Zemax's NaNs are
    left out; a tool that lacks a number Zemax has, or nothing left to compare, gives None. For
    rows whose verdict depends on each point's own size, which one largest difference cannot
    show.
    """
    ours_array, theirs_array, tool_missing = _paired(ours, theirs, skip_missing)
    if tool_missing or ours_array.size == 0:
        return None
    return ours_array, theirs_array


def missing_in_tool(ours: object, theirs: object) -> tuple[int, int]:
    """How many of the points Zemax has a number for the tool has none for, and how many points
    Zemax has: ``(missing, compared)``."""
    ours_array, theirs_array, _ = _paired(ours, theirs, False)
    return int((~np.isfinite(ours_array)).sum()), int(ours_array.size)


def worst_absolute(ours: object, theirs: object, skip_missing: bool = False) -> float:
    """Largest absolute difference of paired values (``theirs`` is Zemax's).

    Parameters
    ----------
    ours, theirs : array-like of float
        The tool's values and Zemax's, in the same order and of the same length.
    skip_missing : bool
        Leave out the points where the tool has no number (see the module's docstring).
    """
    ours_array, theirs_array, tool_missing = _paired(ours, theirs, skip_missing)
    if tool_missing or ours_array.size == 0:
        return float("nan")
    return float(np.max(np.abs(ours_array - theirs_array)))


def worst_relative_percent(ours: object, theirs: object, skip_missing: bool = False) -> float:
    """Largest relative difference, in percent, of the sizes of paired values.

    Sizes are compared because several quantities change sign by convention after a mirror (a
    focal length, say), and their sign is not what is being tested. Where both sizes are below
    ``NEGLIGIBLE`` the pair agrees; where only Zemax's is, the difference is infinite.

    Parameters
    ----------
    ours, theirs : array-like of float
        The tool's values and Zemax's, in the same order and of the same length.
    skip_missing : bool
        Leave out the points where the tool has no number (see the module's docstring).
    """
    ours_array, theirs_array, tool_missing = _paired(ours, theirs, skip_missing)
    if tool_missing or ours_array.size == 0:
        return float("nan")
    ours_size, theirs_size = np.abs(ours_array), np.abs(theirs_array)
    worth_comparing = np.maximum(ours_size, theirs_size) > NEGLIGIBLE
    if not worth_comparing.any():
        return 0.0
    ours_size, theirs_size = ours_size[worth_comparing], theirs_size[worth_comparing]
    with np.errstate(divide="ignore"):
        ratios = np.where(theirs_size > NEGLIGIBLE, ours_size / theirs_size, np.inf)
    return float(100 * np.max(np.abs(ratios - 1)))
