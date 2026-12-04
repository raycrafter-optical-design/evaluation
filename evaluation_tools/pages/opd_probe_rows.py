"""Verdict rows of the ideal-lens probe: RayCrafter's per-ray phase against Zemax's OPD in its two
Paraxial OPD modes (``from_raycrafter/opd_probe.py``, raycrafter #217)."""

from __future__ import annotations

from evaluation_tools.differences import largest
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import not_given, row

ISSUE = "https://github.com/raycrafter-optical-design/raycrafter/issues/217"


def _by_field(entry_key: str, measure: str, fields: list[dict]) -> list[float]:
    """One measure of one Zemax mode, for every field."""
    return [field[entry_key][measure] for field in fields]


def _listed(values: list[float], decimals: int = 4) -> str:
    """The values of the fields, in order, as text."""
    return ", ".join(f"{value:.{decimals}g}" for value in values)


def opd_probe_rows(probe: dict) -> list[dict]:
    """The rows for the probe, from its ``per_ray_opd`` result.

    Against Zemax's mode 1 (what RayCrafter's export writes): the tangential fan, the sagittal fan
    and all rays are scored. Against mode 0 the differences are reported without a verdict (a row
    with no result), with how much of them is the difference between Zemax's own two modes: which
    mode RayCrafter's path is nearer.
    """
    fields = probe["fields"]
    check = probe["degree_check"]
    waves = _listed([field["zemax_opd_rms_waves"] for field in fields], 3)
    limit = probe["highest_polynomial_degree"]
    fit = "; ".join(
        f"with the polynomial limited to degree {degree} instead of {limit} (a diagnostic, not "
        f"what RayCrafter does), all rays {_listed(found['all_rays'])} and the tangential fan "
        f"{_listed(found['tangential_fan'])}"
        for degree, found in check.items()
    )
    base = (
        "RayCrafter's phase at Zemax's own pupil points (its phase is minus Zemax's opd, both "
        "about the chief ray), the root-mean-square difference over the rays that get through in "
        f"waves, at each field in turn. Zemax's OPD over all rays is {waves} waves rms. Here, "
        f"with the slope polynomial RayCrafter chooses (the lowest degree that follows the slopes, "
        f"up to {limit}): {{values}}. The fit's share: {fit}"
    )
    rows = []
    for measure, label, tolerance in (
        ("tangential_fan", "tangential fan (px = 0)", tolerances.OPD_PER_RAY_TANGENTIAL),
        ("sagittal_fan", "sagittal fan (py = 0)", tolerances.OPD_PER_RAY),
        ("all_rays", "all rays", tolerances.OPD_PER_RAY),
    ):
        values = _by_field("mode_1", measure, fields)
        rows.append(
            row(
                f"Per-ray OPD against Zemax's mode 1 (as exported), {label}, every field",
                largest(values),
                tolerance,
                base.format(values=_listed(values)),
            )
        )
    if "mode_0" in fields[0]:
        mode_0 = _by_field("mode_0", "all_rays", fields)
        between = [field["zemax_mode_1_minus_mode_0_rms_waves"] for field in fields]
        rows.append(
            not_given(
                "Per-ray OPD against Zemax's mode 0 (reported, no verdict)",
                f"All rays, rms difference in waves at each field: {_listed(mode_0, 3)}. Zemax's "
                f"own two modes differ from each other by {_listed(between, 3)} waves rms, so "
                "RayCrafter's path is that of mode 1 and not of mode 0, to the number the mode 1 "
                f"rows give. Reported on raycrafter #217 ({ISSUE}).",
            )
        )
    return rows
