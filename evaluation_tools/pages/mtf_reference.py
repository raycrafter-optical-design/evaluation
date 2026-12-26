"""Which MTF a field is scored against, and the note that says so.

Where the MTF of Zemax's own saved rays can be worked out and trusted
(``from_zemax/exact_mtf.py``, whose guards say when; evaluation #265, the operator's decision of
2026-12-25), it is the reference, and how far Zemax's Huygens and FFT MTFs are from it is shown
beside it. Everywhere else Zemax's own MTF stays the reference, by the rules of
``diffraction_rows.mtf_row_by_field``. The choice uses no RayCrafter number and does not depend
on the verdict it gives: it is made at every field where the guards hold.
"""

from __future__ import annotations

import math

from evaluation_tools.differences import largest
from evaluation_tools.from_zemax import exact_mtf
from evaluation_tools.pages.rows import with_detail
from evaluation_tools.pages.strehl_reference import fields_text

# The visible sentence. It cites no issue: the first one there is taken as the cause of a row that
# does not match (``failure_causes.cause_of``).
COUNTS_NOTE = "{exact} against the exact MTF of Zemax's rays (its {zemax} off)"
METHOD_NOTE = (
    "The exact MTF ({fields}): the overlap of the pupil with itself, integrated between its edges, "
    "from the ray directions, OPD and apertures Zemax saved, with the light conserved and nothing "
    "of RayCrafter's (evaluation #265). RayCrafter differs from it by {differences}; from Zemax's "
    "own MTF by {from_zemax}. Zemax's own differ from it: {zemax}. It is converged to "
    "{converged:.0e}, and counting every ray the same "
    "moves it by at most {even:.4f}. Used at every field where its guards hold: a flat image, no "
    "ray lost, no ideal lens off the axis, edges that agree with every ray, an OPD whose slope "
    f"gives the rays, a weight worth at most {exact_mtf.WEIGHT_DECIDES:g}, and not far from focus."
)
REFUSED_NOTE = "No exact MTF at {field}: {reason}."


def exact_numbers(exact: dict | None) -> dict:
    """The exact MTF's entries of one field's ``mtf_row_by_field`` input, from the ``exact`` entry
    of a comparison (``exact_mtf_comparison.against_exact``): ``exact_difference`` where it is the
    reference, else ``exact_refused`` (short, and in full); {} where none was tried."""
    if not exact:
        return {}
    if "not_computed" in exact:
        return {"exact_refused": (exact["refused_by"], exact["not_computed"])}
    return {
        "exact_difference": largest([exact["tangential"], exact["sagittal"]]),
        "exact": exact,
    }


def is_exact(entry: dict) -> bool:
    """Whether a field of ``mtf_row_by_field``'s input is scored against the exact MTF. A
    RayCrafter curve with a hole in it (NaN) still is: it fails there."""
    return "exact_difference" in entry


def _range(values: list[float]) -> str:
    """ "0.0063", or "0.0044 to 0.0076"."""
    low, high = f"{min(values):.4f}", f"{max(values):.4f}"
    return low if low == high else f"{low} to {high}"


def reference_note(per_field: list[dict]) -> str:
    """The note that says what each field of a row is scored against; "" where none was tried."""
    chosen = [entry for entry in per_field if is_exact(entry)]
    refused = [entry for entry in per_field if "exact_refused" in entry]
    summary, detail = "", []
    if chosen:
        methods = []
        for name, key in (("Huygens", "zemax_huygens"), ("FFT", "zemax_fft")):
            apart = [entry["exact"][key] for entry in chosen if key in entry["exact"]]
            if apart:
                methods.append(f"{name} MTF {_range(apart)}")
        summary = COUNTS_NOTE.format(exact=fields_text(len(chosen)), zemax=methods[0])
        if refused:
            reasons = ", ".join(dict.fromkeys(entry["exact_refused"][0] for entry in refused))
            summary += f"; {len(refused)} against Zemax's own ({reasons})"
        detail.append(
            METHOD_NOTE.format(
                fields=", ".join(entry["field"] for entry in chosen),
                differences=", ".join(f"{entry['exact_difference']:.4f}" for entry in chosen),
                from_zemax=", ".join(
                    f"{entry.get('huygens_difference', entry['difference']):.4f}"
                    for entry in chosen
                ),
                zemax=", ".join(methods),
                converged=max(entry["exact"]["converged_to"] for entry in chosen),
                even=max(entry["exact"]["every_ray_the_same"] for entry in chosen),
            )
        )
    detail += [
        REFUSED_NOTE.format(field=entry["field"], reason=entry["exact_refused"][1])
        for entry in refused
    ]
    return with_detail(summary, " ".join(detail)) if detail else ""


def unmatched(per_field: list[dict], limit: float) -> bool:
    """Whether a field scored against the exact MTF does not match: no approximation of Zemax's
    can explain that."""
    return any(
        is_exact(entry)
        and not (math.isfinite(entry["exact_difference"]) and entry["exact_difference"] <= limit)
        for entry in per_field
    )
