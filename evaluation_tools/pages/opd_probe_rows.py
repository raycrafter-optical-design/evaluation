"""Verdict rows of the ideal-lens probe: RayCrafter's per-ray phase against Zemax's OPD in its two
Paraxial OPD modes (``from_raycrafter/opd_probe.py``, raycrafter #217)."""

from __future__ import annotations

from evaluation_tools.differences import largest
from evaluation_tools.pages import tolerances
from evaluation_tools.pages.rows import DETAIL_MARK, not_given, row, status_by_value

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
        f"limited to degree {degree} instead of {limit} (a diagnostic, not what RayCrafter "
        f"does), all rays {_listed(found['all_rays'])} and the tangential fan "
        f"{_listed(found['tangential_fan'])}"
        for degree, found in check.items()
    )
    base = (
        "RayCrafter's phase at Zemax's own pupil points, rms difference from Zemax's OPD over "
        f"the rays that get through, at each field (waves): {{values}}. Zemax's own OPD is "
        f"{waves} waves rms (raycrafter #217)"
        f"{DETAIL_MARK}RayCrafter's phase is minus Zemax's opd, both about the chief ray, with "
        "the slope polynomial RayCrafter chooses (the lowest degree that follows the slopes, up "
        f"to {limit}). The fit's share: {fit}"
    )
    rows = []
    for measure, label, tolerance in (
        ("tangential_fan", "tangential fan (px = 0)", tolerances.OPD_PER_RAY_TANGENTIAL),
        ("sagittal_fan", "sagittal fan (py = 0)", tolerances.OPD_PER_RAY),
        ("all_rays", "all rays", tolerances.OPD_PER_RAY),
    ):
        values = _by_field("mode_1", measure, fields)
        verdict = row(
            f"Per-ray OPD against Zemax's mode 1 (as exported), {label}, every field",
            largest(values),
            tolerance,
            base.format(values=_listed(values)),
        )
        # S is 0.02 waves or 1 % of Zemax's own RMS OPD at the field, where larger (the probe's
        # OPD is tens of waves, which gives no diffraction image: as the RMS wavefront rows)
        verdict["result"] = status_by_value(
            values, [field["zemax_opd_rms_waves"] for field in fields], tolerance
        )
        rows.append(verdict)
    if "mode_0" in fields[0]:
        mode_0 = _by_field("mode_0", "all_rays", fields)
        between = [field["zemax_mode_1_minus_mode_0_rms_waves"] for field in fields]
        rows.append(
            not_given(
                "Per-ray OPD against Zemax's mode 0 (reported, no verdict)",
                f"All rays, rms difference in waves at each field: {_listed(mode_0, 3)}. Zemax's "
                f"own two modes differ by {_listed(between, 3)} waves rms, so RayCrafter's path "
                f"is that of mode 1, not mode 0 (raycrafter #217, {ISSUE}).",
            )
        )
    return rows
